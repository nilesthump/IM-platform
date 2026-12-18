"""Original plugin references and continuous Sync v1 pages through verified HTTPS."""
import json
from pathlib import Path
import uuid

from registry_tls import SURFACE, check, public_read


HISTORY = json.loads((Path(__file__).resolve().parents[2] /
                      "contracts/fixtures/sync-plugin/history.json").read_text(encoding="utf-8"))


def exercise(profile, exchange, call, sql, users, tokens, registration, login_input, compose):
    # Use a separate account so logout and both message streams leave the WSS pair intact.
    signup = dict(registration["request"]["body"], username="history" + uuid.uuid4().hex)
    status, registered = call("POST", "/v1/auth/register", signup)
    check(status == registration["expected"]["status"], "history registration")
    member = registered["user"]["userId"]
    status, login = call("POST", "/v1/auth/login", dict(login_input, username=signup["username"],
                                                       password=signup["password"]))
    check(status == 200 and login["session"]["userId"] == member, "history login")
    token = login["tokens"]["accessToken"]
    sender, departed = users[:2]
    direct, group = (c["conversationId"] for c in HISTORY["conversations"])
    joined = HISTORY["conversations"][1]["actorJoinedAt"]
    low, high = sorted((member, sender))
    rows = HISTORY["messages"]
    extra = dict(rows[2], conversationId=group, seq=2, messageId=str(uuid.uuid4()), fallback_text="ignore")
    messages = json.dumps(rows + [extra]).replace("'", "''")
    legacy, upgraded, signed = HISTORY["artifacts"]
    business = next(v["request"] for v in SURFACE["positive"] if v["receipt"]["executionType"] == "BUSINESS")
    # No PLUGIN send or event is introduced. Seed committed history after the Registry backup.
    sql(f"""INSERT INTO conversations(conversation_id,kind,created_by,next_seq,direct_user_low_id,direct_user_high_id)
            VALUES ('{direct}','DIRECT','{sender}',4,'{low}','{high}');
            INSERT INTO conversations(conversation_id,kind,created_by,next_seq,group_create_request_id)
            VALUES ('{group}','GROUP','{sender}',3,'{uuid.uuid4()}');
            INSERT INTO conversation_members(conversation_id,user_id,role,joined_at,left_at) VALUES
            ('{direct}','{sender}','MEMBER','2026-09-01',NULL),('{direct}','{member}','MEMBER','2026-09-01',NULL),
            ('{group}','{sender}','OWNER','2026-09-01',NULL),('{group}','{member}','MEMBER','{joined}',NULL),
            ('{group}','{departed}','MEMBER','2026-09-01','2026-10-03');
            INSERT INTO plugin_artifacts(plugin_id,version,package_hash,backend_hash,renderer_hash,manifest,status)
            VALUES ('legacy','1','p1','b1','{legacy["rendererHash"]}','{{}}','VERIFIED'),
                   ('legacy','2','p2','b2','{upgraded["rendererHash"]}','{{}}','VERIFIED');
            INSERT INTO plugin_instances(conversation_id,plugin_id,active_version,status)
            VALUES ('{direct}','legacy','2','DISABLED');
            INSERT INTO messages(server_message_id,conversation_id,sender_id,request_id,seq,kind,text_body,
                                 plugin_id,plugin_version,fallback_text,created_at)
            SELECT "messageId","conversationId",'{sender}',"requestId",seq,kind,text_body,
                   plugin_id,plugin_version,fallback_text,"createdAt"
            FROM jsonb_to_recordset('{messages}') AS m("messageId" uuid,"conversationId" uuid,"requestId" uuid,
                  seq bigint,kind text,text_body text,plugin_id text,plugin_version text,fallback_text text,
                  "createdAt" timestamptz);
            INSERT INTO registry_grants VALUES
            ('{member}','{group}','{signed["pluginId"]}','{signed["version"]}','PUBLIC',true,false,false)""")
    public_read(exchange, group, token, business)
    sql(f"UPDATE registry_grants SET granted=false WHERE conversation_id='{group}' AND actor_id='{member}'")

    rid = HISTORY["requestId"]
    query = "?requestId=" + rid

    def path(row):
        return f"/v1/conversations/{row['conversationId']}/messages/{row['messageId']}/plugin-history"

    def reject(reply, status, code, expected=rid):
        actual, result = reply
        check(actual == status and result["error"]["code"] == code, f"history rejection {status}/{code}")
        correlation = result["requestId"]
        check(correlation == (expected or str(uuid.UUID(correlation))), "history request correlation")
        if expected is None:
            check(correlation != rid, "ambiguous request ID echoed")
        return result

    denied = None
    for case in HISTORY["reads"]:
        if case.get("sessionRevoked"):
            continue
        actor = {"not-a-member": tokens[2], "departed-member": tokens[1]}.get(case["case"], token)
        reply = exchange("GET", path(case) + query, actor)
        if "response" in case:
            check(reply == (200, case["response"]), "history " + case["case"])
        elif case["error"] == "AUTHORIZATION_DENIED":
            rejection = reject(reply, 403, case["error"])
            check(set(rejection) == {"requestId", "error"} and set(rejection["error"]) == {"code", "message"},
                  "history disclosure")
            if denied is None:
                denied = rejection
            check(rejection == denied, "missing and unauthorized history differ")
        else:
            reject(reply, 400, case["error"])
    public_read(exchange, group, token, business, allowed=False)

    endpoint = path(rows[1])
    invalid = "ABCDEFAB-0000-4000-8000-000000000001"
    for target, body in ((endpoint + query + "&extra=1", None), (endpoint + query, b"{}"),
                         (endpoint.replace(direct, invalid) + query, None),
                         (endpoint.replace(rows[1]["messageId"], invalid) + query, None)):
        reject(exchange("GET", target, None, body), 400, "VALIDATION_FAILED")
    for suffix in ("", "?requestId=" + invalid, query + "&requestId=" + rid):
        reject(exchange("GET", endpoint + suffix), 400, "VALIDATION_FAILED", None)
    marker = "invalid-history-" + uuid.uuid4().hex
    for suffix, expected in (("?", None), ("?requestId=%", None), (query + "&bad=%", rid),
                             (query + "&requestId=%", rid), (query + "&requestId=;", rid),
                             ("?requestId=invalid&requestId=" + rid, rid),
                             ("?" + marker + "=%&requestId=" + rid, rid)):
        result = reject(exchange("GET", endpoint + suffix), 400, "VALIDATION_FAILED", expected)
        check(marker not in json.dumps(result), "history query reflected")
    logs = compose("logs", "--no-color", "tls-" + profile, "gateway-" + profile, "core-" + profile)
    check(marker.encode() not in logs, "history query in logs")
    reject(exchange("GET", endpoint + query), 401, "AUTH_REQUIRED")

    def page(request):
        return exchange("POST", "/v1/sync/conversation", token, request)

    for pair in HISTORY["sync"]:
        expected = pair["page"]
        messages = [dict(m, senderId=sender) for m in expected["messages"]]
        check(page(pair["request"]) == (200, dict(expected, messages=messages)), "mixed DIRECT Sync page")
    request = dict(HISTORY["sync"][0]["request"], conversationId=group)
    group_messages = []
    for row, key in ((rows[3], "fallback_text"), (extra, "text_body")):
        identity = {k: row[k] for k in ("conversationId", "requestId", "seq", "messageId", "createdAt")}
        group_messages.append(dict(identity, senderId=sender, content={"kind": "TEXT", "text": row[key]}))
    check(page(request) == (200, dict(requestId=request["requestId"], conversationId=group,
                                      type="sync.conversation.page", syncVersion="1.0",
                                      messages=group_messages, hasMore=False)), "mixed GROUP Sync page")

    # One supplementary character counts as one code point. Never replace an
    # invalid fallback with the unrelated text_body, or return a partial page.
    sql(f"UPDATE messages SET fallback_text=repeat(chr(128512),4096) WHERE server_message_id='{rows[3]['messageId']}'")
    status, result = page(request)
    check(status == 200 and result["messages"][0]["content"]["text"] == chr(128512) * 4096, "text boundary")
    for row, column, value in ((rows[3], "fallback_text", "repeat(chr(128512),4097)"),
                               (extra, "text_body", "''")):
        sql(f"UPDATE messages SET {column}={value} WHERE server_message_id='{row['messageId']}'")
        failure = (500, b"Internal Server Error")
        check(exchange("GET", path(row) + query, token) == failure and page(request) == failure,
              "invalid history text returned a detail or page")
        original = row[column].replace("'", "''")
        sql(f"UPDATE messages SET {column}='{original}' WHERE server_message_id='{row['messageId']}'")
    check(page(request)[1]["messages"] == group_messages, "failed page did not recover after repair")
    sql(f"UPDATE conversation_members SET left_at=now() WHERE conversation_id='{direct}' AND user_id='{member}'")
    check(exchange("GET", endpoint + query, token) == (403, denied), "membership not rechecked")
    reject(page(HISTORY["sync"][0]["request"]), 403, "AUTHORIZATION_DENIED", HISTORY["sync"][0]["request"]["requestId"])
    check(call("POST", "/v1/auth/logout", token=token)[0] == 204, "history logout")
    revoked = next(c for c in HISTORY["reads"] if c.get("sessionRevoked"))
    reject(exchange("GET", path(revoked) + query, token), 401, revoked["error"])
    print(f"PASS {profile} TLS mixed DIRECT/GROUP Sync, historical renderer, malformed and unauthorized reads, "
          "package, member and session revocation, invalid stored text", flush=True)
