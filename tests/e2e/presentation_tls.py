"""Member projections and owner changes through each profile's verified HTTPS listener."""

from concurrent.futures import ThreadPoolExecutor
import json
import time
import uuid

from registry_tls import SURFACE, check, error, public_read, read_path

PERMISSION = "ui.conversation_surface"


def request_id():
    return str(uuid.uuid4())


def update(expected, selection):
    return {"requestId": request_id(), "expectedRevision": expected, "selection": selection}


def create_group(call, owner, member_id):
    status, created = call("POST", "/v1/groups", owner, {
        "requestId": request_id(), "memberUserIds": [member_id],
    })
    check(status == 201, "presentation group creation")
    return str(uuid.UUID(created["conversationId"]))


def grants(version, **changes):
    return json.dumps({"grantFormat": "2", "pluginVersion": version, "purpose": "PUBLIC",
                       "permissions": [PERMISSION], **changes})


def install_surfaces(sql, group, owner_id):
    # Use the actual signed artifacts registered in the preceding HTTPS suite.
    vectors = [v for v in SURFACE["positive"] if v["name"] in ("declarative", "custom")]
    check(len(vectors) == 2 and {v["receipt"]["executionType"] for v in vectors}
          == {"DECLARATIVE_UI", "CUSTOM_UI"}, "signed UI fixtures")
    for vector in vectors:
        artifact = vector["receipt"]
        plugin, version = artifact["pluginId"], artifact["version"]
        sql(f"""INSERT INTO plugin_instances(conversation_id,plugin_id,active_version,status,grants)
                VALUES ('{group}','{plugin}','{version}','ENABLED','{grants(version)}');
                INSERT INTO registry_grants VALUES
                ('{owner_id}','{group}','{plugin}','{version}','PUBLIC',true,false,false)""")
    return vectors


def snapshot(call, group, token, revision, presentation):
    rid = request_id()
    reply = call("GET", f"/v1/groups/{group}/presentation?requestId={rid}", token)
    expected = {"requestId": rid, "conversationId": group, "revision": revision,
                "presentation": presentation}
    check(reply == (200, expected), f"member projection for {group} at revision {revision}")
    return reply[1]["presentation"]


def exercise(profile, call, sql, users, tokens, direct):
    owner, member, outsider = tokens
    group = create_group(call, owner, users[1])
    path = f"/v1/groups/{group}/presentation"
    scope = f"conversation_id='{group}'"

    def get(token, revision, presentation):
        snapshot(call, group, token, revision, presentation)

    def receipt(body, revision):
        return 200, {"requestId": body["requestId"], "conversationId": group, "revision": revision}

    def rejected(reply, expected, code, rid=None):
        status, body = reply
        check(status == expected and body["error"]["code"] == code,
              f"expected {expected} {code}, received {status}")
        actual = body["requestId"]
        check(actual == (rid or str(uuid.UUID(actual))), "error correlation")
        return body["error"]

    get(owner, 0, None)
    rid = request_id()
    query = "?requestId=" + rid
    denied = rejected(call("GET", path + query, outsider), 403, "AUTHORIZATION_DENIED", rid)
    for conversation in (direct, request_id()):
        result = call("GET", f"/v1/groups/{conversation}/presentation" + query, owner)
        check(rejected(result, 403, "AUTHORIZATION_DENIED", rid) == denied, "group existence disclosure")

    def deny_put(token, body):
        response = call("PUT", path, token, body)
        check(rejected(response, 403, "AUTHORIZATION_DENIED", body["requestId"]) == denied,
              "owner or target eligibility disclosure")

    invalid = dict(update(0, None), actorId=users[0])
    rejected(call("PUT", path, None, invalid), 401, "AUTH_REQUIRED", invalid["requestId"])
    rejected(call("PUT", path, owner, invalid), 400, "VALIDATION_FAILED", invalid["requestId"])
    rejected(call("GET", path + query + "&requestId=" + rid, owner), 400, "VALIDATION_FAILED")
    rejected(call("GET", path + query, member, b"{}"), 400, "VALIDATION_FAILED")
    for raw in (b"\xff", b" " * 16385, b'{"selection":{"version":"1","version":"2"}}'):
        rejected(call("PUT", path, None, raw), 400, "VALIDATION_FAILED")
    for number in ("-0", "1e0", "0.0", "true", "9007199254740992"):
        raw = ('{"requestId":"%s","expectedRevision":%s,"selection":null}' % (rid, number)).encode()
        rejected(call("PUT", path, owner, raw), 400, "VALIDATION_FAILED", rid)

    surfaces = [v["receipt"] for v in install_surfaces(sql, group, users[0])]
    choices = [update(0, {"pluginId": a["pluginId"], "version": a["version"]}) for a in surfaces]

    first = update(0, None)
    check(call("PUT", path, owner, first) == receipt(first, 0), "default no-op")
    deny_put(member, choices[0])
    get(member, 0, None)
    with ThreadPoolExecutor(max_workers=2) as pool:
        replies = list(pool.map(lambda req: call("PUT", path, owner, req), choices))
    check(sorted(status for status, _ in replies) == [200, 409], "one winner at revision zero")
    winner = next(i for i, reply in enumerate(replies) if reply[0] == 200)
    selected, losing = choices[winner], choices[1 - winner]
    check(replies[winner] == receipt(selected, 1), "first writer revision")
    error(replies[1 - winner], 409, "PRESENTATION_CONFLICT", losing["requestId"])
    target = selected["selection"]
    plugin, version = target["pluginId"], target["version"]
    view = {**target, "purpose": "PUBLIC", "packageHash": surfaces[winner]["packageHash"],
            "permissions": [PERMISSION]}
    instance = f"{scope} AND plugin_id='{plugin}'"
    get(owner, 1, view)
    get(member, 1, None)
    deny_put(member, selected)
    check(call("PUT", path, owner, selected) == receipt(selected, 1), "repeat original receipt")
    error(call("PUT", path, owner, dict(selected, expectedRevision=1)),
          409, "PRESENTATION_CONFLICT", selected["requestId"])
    equivalent = update(1, target)
    check(call("PUT", path, owner, equivalent) == receipt(equivalent, 1), "equivalent selection")

    # A member's authority may change without advancing the group revision.
    sql(f"""INSERT INTO registry_grants VALUES
            ('{users[1]}','{group}','{plugin}','{version}','PUBLIC',true,false,false),
            ('{users[0]}','{group}','{plugin}','{version}','TEST',true,true,true),
            ('{users[1]}','{group}','{plugin}','{version}','TEST',true,true,false)""")
    get(member, 1, view)
    sql(f"UPDATE registry_grants SET granted=false WHERE {instance} AND purpose='PUBLIC'")
    get(member, 1, None)
    deny_put(owner, update(1, target))
    check(call("PUT", path, owner, selected) == receipt(selected, 1), "receipt after eligibility loss")
    sql(f"UPDATE registry_grants SET granted=true WHERE {instance} AND purpose='PUBLIC'")

    def install(**changes):
        sql(f"UPDATE plugin_instances SET grants='{grants(version, **changes)}' WHERE {instance}")

    for changes in ({"grantFormat": "1"}, {"pluginVersion": "1.0.0"}, {"permissions": []},
                    {"permissions": [PERMISSION, PERMISSION]}, {"permissions": [PERMISSION, "ui.unknown"]}):
        install(**changes)
        get(owner, 1, None)
        deny_put(owner, update(1, target))
    install()
    sql(f"UPDATE plugin_instances SET active_version='1.0.0' WHERE {instance}")
    get(member, 1, None)
    deny_put(owner, update(1, target))
    sql(f"UPDATE plugin_instances SET active_version='{version}' WHERE {instance}")
    binding = f"""FROM plugin_artifacts a WHERE a.plugin_id='{plugin}' AND a.version='{version}'
                  AND (p.plugin_id,p.publisher_id,p.public_key)=(a.plugin_id,a.publisher_id,a.signer_key)"""
    sql(f"UPDATE registry_publishers p SET active=false {binding}")
    get(member, 1, None)
    deny_put(owner, update(1, target))
    sql(f"UPDATE registry_publishers p SET active=true {binding}")
    get(member, 1, view)
    install(purpose="TEST")
    get(owner, 1, None)
    switch = update(1, target)
    check(call("PUT", path, owner, switch) == receipt(switch, 2), "re-pin purpose")
    get(owner, 2, dict(view, purpose="TEST"))
    get(member, 2, None)
    sql(f"UPDATE registry_grants SET consented=true WHERE {instance} AND actor_id='{users[1]}' AND purpose='TEST'")
    get(member, 2, dict(view, purpose="TEST"))
    sql(f"UPDATE conversation_members SET role='MEMBER' WHERE {scope} AND user_id='{users[0]}'")
    deny_put(owner, switch)
    sql(f"UPDATE conversation_members SET role='OWNER' WHERE {scope} AND user_id='{users[0]}'")
    sql(f"UPDATE plugin_instances SET status='DISABLED' WHERE {instance}")
    get(owner, 2, None)

    # Force a failure at COMMIT, after all writes, in this profile's disposable database.
    clear = update(2, None)
    clear_id = clear["requestId"]
    sql(f"""CREATE FUNCTION fail_presentation_commit() RETURNS trigger LANGUAGE plpgsql AS $$
            BEGIN RAISE EXCEPTION 'deferred presentation commit'; END $$;
            CREATE CONSTRAINT TRIGGER fail_presentation_commit AFTER INSERT ON group_presentation_receipts
            DEFERRABLE INITIALLY DEFERRED FOR EACH ROW WHEN (NEW.request_id='{clear_id}'::uuid)
            EXECUTE FUNCTION fail_presentation_commit()""")
    try:
        check(call("PUT", path, owner, clear) == (500, b"Internal Server Error"), "commit error")
        get(owner, 2, None)
        check(sql(f"SELECT count(*) FROM group_presentation_receipts WHERE request_id='{clear_id}'") == "0",
              "failed commit persisted receipt")
    finally:
        sql("DROP TRIGGER fail_presentation_commit ON group_presentation_receipts; "
            "DROP FUNCTION fail_presentation_commit()")

    def observe_commit():
        for _ in range(50):
            if sql(f"SELECT revision FROM group_presentation_receipts WHERE request_id='{clear_id}'") == "3":
                return
            time.sleep(0.1)
        raise AssertionError("unconfirmed presentation update did not commit")

    call("PUT", path, owner, clear, abandon=observe_commit)
    check(call("PUT", path, owner, clear) == receipt(clear, 3), "lost response replay")
    check(call("PUT", path, owner, equivalent) == receipt(equivalent, 1), "old no-op receipt")
    get(member, 3, None)
    check(sql(f"SELECT count(*) FROM group_presentation_receipts WHERE {scope}") == "5",
          "unexpected presentation receipt count")
    check(sql(f"SELECT revision FROM group_presentations WHERE {scope} AND plugin_id IS NULL "
              "AND version IS NULL AND purpose IS NULL") == "3", "clear erased revision or retained target")

    # An ineligible member still needs the invalidation. Only Sync metadata is public.
    rows = sql(f"""SELECT s.user_id,s.payload FROM user_sync_events s
                   JOIN outbox_events o ON o.event_id=(s.payload->>'eventId')::uuid
                   WHERE s.event_type='plugin.changed' AND s.payload->>'subjectId'='{group}'
                     AND o.event_type=s.event_type AND o.aggregate_id=s.user_id
                     AND o.payload->'event'=s.payload AND o.payload->>'userId'=s.user_id::text
                     AND s.payload->>'cursor'=s.cursor_id::text
                   ORDER BY s.cursor_id""").splitlines()
    check(len(rows) == 6, "atomic Sync and Outbox fanout")
    for user, token in zip(users[:2], tokens[:2], strict=True):
        notices = [json.loads(row.split("|", 1)[1]) for row in rows if row.startswith(user + "|")]
        check(len(notices) == 3, "one notice per change per member")
        for event in notices:
            check(set(event) == {"eventId", "cursor", "kind", "subjectId", "revision"}
                  and event["kind"] == "plugin.changed" and event["revision"] == int(event["cursor"]),
                  "invalid presentation notice")
        request = {"syncVersion": "1.0", "type": "sync.user.request", "requestId": request_id(),
                   "cursor": "0", "limit": 100}
        status, page = call("POST", "/v1/sync/user", token, request)
        check(status == 200 and not page["hasMore"], "member Sync page")
        received = [e for e in page["events"] if e["subjectId"] == group and e["kind"] == "plugin.changed"]
        check(len(received) == len(notices), "member Sync notice count")
        for event, stored in zip(received, notices, strict=True):
            # The public cursor is opaque and bound to this user. Resume with it below.
            check(isinstance(event["cursor"], str) and event["cursor"]
                  and event == dict(stored, cursor=event["cursor"]), "member Sync metadata")
        request.update(requestId=request_id(), cursor=received[0]["cursor"])
        status, resumed = call("POST", "/v1/sync/user", token, request)
        check(status == 200 and resumed["events"] == received[1:]
              and resumed["nextCursor"] == received[-1]["cursor"] and not resumed["hasMore"],
              "member Sync recovery from first presentation notification")
    print(f"PASS Presentation {profile} TLS: owner CAS, scoped projection, reauthorization, "
          "purpose binding, commit rollback, replay, Sync and Outbox", flush=True)
    return path, clear


def exercise_artifact_reads(profile, call, sql, users, tokens):
    # A separate group makes both presentations deterministic regardless of the CAS winner.
    owner, member, _ = tokens
    group = create_group(call, owner, users[1])
    vectors = install_surfaces(sql, group, users[0])
    for revision, vector in enumerate(vectors, start=1):
        artifact = vector["receipt"]
        plugin, version = artifact["pluginId"], artifact["version"]
        instance = f"conversation_id='{group}' AND plugin_id='{plugin}'"
        sql(f"""INSERT INTO registry_grants VALUES
                ('{users[1]}','{group}','{plugin}','{version}','PUBLIC',true,false,false)""")
        target = {"pluginId": plugin, "version": version}
        body = update(revision - 1, target)
        check(call("PUT", f"/v1/groups/{group}/presentation", owner, body) == (200, {
            "requestId": body["requestId"], "conversationId": group, "revision": revision,
        }), "select " + vector["name"])
        expected = {**target, "purpose": "PUBLIC", "packageHash": artifact["packageHash"],
                    "permissions": [PERMISSION]}
        view = snapshot(call, group, member, revision, expected)
        rid = request_id()
        path = read_path(group, view["pluginId"], view["version"], rid, view["purpose"], view["packageHash"])
        check(call("GET", path, member) == (200, dict(vector["request"], requestId=rid)),
              "snapshot did not resolve the signed " + vector["name"] + " package")

        # The same URL and snapshot must not bypass revocation for just this member.
        grant = f"{instance} AND version='{version}' AND purpose='PUBLIC' AND actor_id='{users[1]}'"
        sql(f"UPDATE registry_grants SET granted=false WHERE {grant}")
        error(call("GET", path, member), 403, "AUTHORIZATION_DENIED", rid)
        snapshot(call, group, member, revision, None)
        snapshot(call, group, owner, revision, expected)
        public_read(call, group, owner, vector["request"])

        # A current Registry grant alone cannot confer the instance's surface permission.
        sql(f"UPDATE registry_grants SET granted=true WHERE {grant}")
        snapshot(call, group, member, revision, expected)
        sql(f"UPDATE plugin_instances SET grants='{grants(version, permissions=[])}' WHERE {instance}")
        snapshot(call, group, member, revision, None)
        public_read(call, group, member, vector["request"])
        print(f"PASS Presentation {profile} {vector['name']} revision {revision}: "
              "exact signed fetch, member revocation, independent instance permission", flush=True)
