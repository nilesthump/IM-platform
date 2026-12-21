package im.platform.core.im;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.support.TransactionTemplate;

import java.nio.charset.StandardCharsets;
import java.util.*;

final class WasmResult {
    private static final String STATE_BYTES = """
            CASE WHEN getdatabaseencoding()='UTF8'
              THEN octet_length(key)::bigint + octet_length(value::text)
              ELSE octet_length(convert_to(key,'UTF8'))::bigint + octet_length(convert_to(value::text,'UTF8')) END
            """;

    // Only growing writes need to measure the remainder of the instance.
    private static final String EXCEEDS_QUOTA = """
            WITH input(conversation_id,plugin_id,key,value) AS (VALUES (?::uuid,?::text,?::text,?::jsonb)),
            proposed AS (SELECT input.*, %s AS bytes FROM input)
            SELECT CASE WHEN p.bytes <= (SELECT %s FROM plugin_kv k
                     WHERE (k.conversation_id,k.plugin_id,k.key)=(p.conversation_id,p.plugin_id,p.key))
              THEN false
              ELSE p.bytes + (SELECT COALESCE(sum(%s),0) FROM plugin_kv k
                     WHERE (k.conversation_id,k.plugin_id)=(p.conversation_id,p.plugin_id) AND k.key<>p.key) > 4194304
              END FROM proposed p
            """.formatted(STATE_BYTES, STATE_BYTES, STATE_BYTES);

    private static void audit(
            JdbcTemplate db, WasmDispatch.Source s, UUID request, String action, String outcome) {
        db.update(
                """
                INSERT INTO wasm_action_attempts(conversation_id,plugin_id,version,event_id,request_id,action,outcome)
                VALUES(?,?,?,?,?,?,?)
                """,
                s.instance().conversation(),
                s.instance().plugin(),
                s.version(),
                s.event(),
                request,
                action,
                outcome);
    }

    private static WasmBridge.Reply refuse(
            JdbcTemplate db, WasmDispatch.Source s, UUID request, String action, String reason) {
        audit(db, s, request, action, reason);
        var reject = WasmBridge.reject(reason);
        return new WasmBridge.Reply(reject.value(), reason.equals("limit"));
    }

    static WasmBridge.Reply apply(
            JdbcTemplate db, WasmDispatch.Source s, WasmBridge.Request req, boolean allowed) {
        String action = req.call().get("action").textValue();
        var request = UUID.fromString(req.call().get("requestId").textValue());
        var conv = s.instance().conversation();
        var plugin = s.instance().plugin();
        if (!allowed) return refuse(db, s, request, action, "denied");
        if (!req.storable()) return refuse(db, s, request, action, "invalid");
        var args = req.args();
        String json = new String(WasmBridge.bytes(args), StandardCharsets.UTF_8);
        var receipts =
                db.queryForList(
                        """
                        SELECT source.actor_id, r.action, r.event_id, r.version, r.arguments=?::jsonb AS same_args, r.message_id,m.seq
                        FROM wasm_action_receipts r JOIN wasm_event_sources source ON source.event_id=r.event_id
                        LEFT JOIN messages m ON m.server_message_id=r.message_id AND m.conversation_id=r.conversation_id
                        WHERE r.conversation_id=? AND r.plugin_id=? AND r.request_id=?
                        """,
                        json,
                        conv,
                        plugin,
                        request);
        var result =
                WasmBridge.JSON
                        .createObjectNode()
                        .put("type", "action.committed")
                        .put("requestId", req.call().get("requestId").textValue());
        if (!receipts.isEmpty()) {
            var prior = receipts.getFirst();
            if (!s.actor().equals(prior.get("actor_id"))
                    || !action.equals(prior.get("action"))
                    || s.poll() && (!s.event().equals(prior.get("event_id")) || !s.version().equals(prior.get("version")))
                    || !Boolean.TRUE.equals(prior.get("same_args")))
                return refuse(db, s, request, action, "conflict");
            if (action.equals("send_message") || action.equals("send_plugin_message"))
                result.put("messageId", prior.get("message_id").toString())
                        .put("seq", ((Number) prior.get("seq")).longValue());
            audit(db, s, request, action, "replayed");
            return new WasmBridge.Reply(result, false);
        }
        UUID message = null;
        switch (action) {
            case "send_message", "send_plugin_message" -> {
                var stored = Messages.action(db, s, args.required(s.poll() ? "fallbackText" : "text").textValue());
                message = stored.message();
                result.put("messageId", message.toString()).put("seq", stored.seq());
            }
            case "record_vote" -> {
                String key = "poll/" + args.required("messageId").textValue() + "/" + s.actor();
                boolean matches = db.queryForObject("""
                        SELECT jsonb_build_object('messageId',message_id,'choice',choice)=?::jsonb
                        AND NOT EXISTS(SELECT FROM plugin_kv WHERE conversation_id=? AND plugin_id=? AND key=?)
                        FROM poll_votes WHERE conversation_id=? AND plugin_id=? AND event_id=? AND actor_id=? AND version=?
                        """, Boolean.class, json, conv, plugin, key, conv, plugin, s.event(), s.actor(), s.version());
                if (!matches) return refuse(db, s, request, action, "conflict");
                String value = Integer.toString(args.required("choice").intValue());
                if (db.queryForObject(EXCEEDS_QUOTA, Boolean.class, conv, plugin, key, value))
                    return refuse(db, s, request, action, "limit");
                db.update("""
                        INSERT INTO plugin_kv(conversation_id,plugin_id,key,value,schema_version) VALUES(?,?,?,?::jsonb,1)
                        """, conv, plugin, key, value);
            }
            case "ui" -> {
                return refuse(db, s, request, action, "unavailable_slot");
            }
            case "plugin_state" -> {
                String key = args.get("key").textValue();
                if ("delete".equals(args.get("op").textValue()))
                    db.update(
                            "DELETE FROM plugin_kv WHERE conversation_id=? AND plugin_id=? AND"
                                    + " key=?",
                            conv,
                            plugin,
                            key);
                else {
                    String value =
                            new String(WasmBridge.bytes(args.get("value")), StandardCharsets.UTF_8);
                    if (db.queryForObject(EXCEEDS_QUOTA, Boolean.class, conv, plugin, key, value))
                        return refuse(db, s, request, action, "limit");
                    db.update(
                            """
                            INSERT INTO plugin_kv(conversation_id,plugin_id,key,value,schema_version) VALUES(?,?,?,?::jsonb,1)
                            ON CONFLICT(conversation_id,plugin_id,key) DO UPDATE SET value=EXCLUDED.value
                            """,
                            conv,
                            plugin,
                            key,
                            value);
                }
            }
            default -> throw new IllegalStateException("Unexpected authorized Action");
        }
        db.update(
                """
                INSERT INTO wasm_action_receipts(conversation_id,plugin_id,request_id,version,event_id,action,arguments,message_id)
                VALUES(?,?,?,?,?,?,?::jsonb,?)
                """,
                conv,
                plugin,
                request,
                s.version(),
                s.event(),
                action,
                json,
                message);
        audit(db, s, request, action, "committed");
        return new WasmBridge.Reply(result, false);
    }

    static void release(JdbcTemplate db, WasmDispatch.Source s) {
        db.queryForObject("SELECT 1 FROM plugin_instances WHERE conversation_id=? AND plugin_id=? FOR UPDATE",
                Integer.class, s.instance().conversation(), s.instance().plugin());
        clearClaim(db, s.instance().conversation(), s.instance().plugin(), s.event(), s.version());
    }

    // The caller holds the instance lock. Only an unmanaged row lacks a claim.
    static boolean clearClaim(JdbcTemplate db, UUID group, String plugin, UUID event, String version) {
        if (db.update("""
                UPDATE plugin_lifecycle SET claim_event=NULL,claim_version=NULL,claim_revision=NULL
                WHERE conversation_id=? AND plugin_id=? AND claim_event=? AND claim_version=?
                """, group, plugin, event, version) == 1) return true;
        if (!db.queryForList("SELECT 1 FROM plugin_lifecycle WHERE conversation_id=? AND plugin_id=?",
                group, plugin).isEmpty()) throw new IllegalStateException("Result does not match outstanding claim");
        return false;
    }

    static void finish(JdbcTemplate db, TransactionTemplate tx, WasmDispatch.Source s, String outcome) {
        var group = s.instance().conversation();
        for (;;) {
            boolean finished = tx.execute(status -> {
                List<UUID> members = List.of();
                if (!outcome.equals("success")) {
                    var users = Presentation.lockUsers(db, s.actor(), group);
                    db.queryForObject("SELECT 1 FROM conversations WHERE conversation_id=? FOR UPDATE", Integer.class, group);
                    members = Presentation.recipients(db, group);
                    if (!users.containsAll(members)) {
                        status.setRollbackOnly(); // Concurrent group expansion, no result written yet.
                        return false;
                    }
                }
                recordOutcome(db, s, outcome, members);
                return true;
            });
            if (finished) return;
        }
    }

    private static void recordOutcome(JdbcTemplate db, WasmDispatch.Source s, String outcome, List<UUID> members) {
        var conv = s.instance().conversation();
        var plugin = s.instance().plugin();
        var row =
                db.queryForMap(
                        """
                        SELECT active_version,status,consecutive_violations FROM plugin_instances
                        WHERE conversation_id=? AND plugin_id=? FOR UPDATE
                        """,
                        conv,
                        plugin);
        var history =
                db.queryForList(
                        """
                        SELECT version,outcome FROM wasm_execution_results WHERE conversation_id=? AND plugin_id=? AND event_id=?
                        """,
                        conv,
                        plugin,
                        s.event());
        if (!history.isEmpty()) {
            var existing = history.getFirst();
            if (!s.version().equals(existing.get("version"))
                    || !outcome.equals(existing.get("outcome")))
                throw new IllegalStateException("Conflicting durable Wasm result");
            return;
        }
        if (!s.version().equals(row.get("active_version")) || !"ENABLED".equals(row.get("status")))
            throw new IllegalStateException("Wasm result no longer matches enabled version");
        boolean managed = clearClaim(db, conv, plugin, s.event(), s.version());
        int n =
                outcome.equals("success")
                        ? 0
                        : ((Number) row.get("consecutive_violations")).intValue() + 1;
        if (n > 3) throw new IllegalStateException("Invalid enabled instance counter");
        db.update(
                """
                INSERT INTO wasm_execution_results(conversation_id,plugin_id,version,event_id,outcome) VALUES(?,?,?,?,?)
                """,
                conv,
                plugin,
                s.version(),
                s.event(),
                outcome);
        db.update(
                "UPDATE plugin_instances SET consecutive_violations=?,status=?,updated_at=now()"
                        + " WHERE conversation_id=? AND plugin_id=?",
                n,
                n == 3 ? "AUTO_DISABLED" : "ENABLED",
                conv,
                plugin);
        if (n == 3 && managed) {
            db.update("UPDATE plugin_lifecycle SET revision=revision+1 WHERE conversation_id=? AND plugin_id=?",
                    conv, plugin);
            db.update("DELETE FROM plugin_subscriptions WHERE conversation_id=? AND plugin_id=?", conv, plugin);
            for (var member : members) Social.event(db, member, "plugin.changed", conv, true);
        } else if (n == 3) {
            var owner =
                    db.queryForObject(
                            """
                            SELECT u.user_id FROM users u JOIN conversation_members m USING(user_id)
                            WHERE m.conversation_id=? AND m.left_at IS NULL AND m.role='OWNER' FOR NO KEY UPDATE OF u FOR SHARE OF m
                            """,
                            UUID.class,
                            conv);
            Social.event(db, Objects.requireNonNull(owner), "plugin.changed", conv, true);
        }
    }
}
