package im.platform.core.im;

import org.springframework.jdbc.core.JdbcTemplate;

import java.nio.charset.StandardCharsets;
import java.util.*;

final class WasmResult {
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
                        SELECT source.actor_id, r.action, r.arguments=?::jsonb AS same_args, r.message_id,m.seq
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
                    || !Boolean.TRUE.equals(prior.get("same_args")))
                return refuse(db, s, request, action, "conflict");
            if (action.equals("send_message"))
                result.put("messageId", prior.get("message_id").toString())
                        .put("seq", ((Number) prior.get("seq")).longValue());
            audit(db, s, request, action, "replayed");
            return new WasmBridge.Reply(result, false);
        }
        UUID message = null;
        switch (action) {
            case "send_message" -> {
                var payload =
                        WasmBridge.JSON.createObjectNode().put("conversationId", conv.toString());
                payload.set(
                        "content",
                        WasmBridge.JSON
                                .createObjectNode()
                                .put("kind", "TEXT")
                                .put("text", args.get("text").textValue()));
                var envelope =
                        WasmBridge.JSON.valueToTree(
                                Messages.frame(
                                        "message.send", UUID.randomUUID().toString(), payload));
                // Core already checked the event actor; Messages.send also locks and verifies
                // current membership.
                var ack =
                        WasmBridge.JSON
                                .valueToTree(Messages.send(db, s.actor(), envelope, () -> {}))
                                .required("payload");
                message = UUID.fromString(ack.required("messageId").textValue());
                result.put("messageId", message.toString())
                        .put("seq", ack.required("seq").longValue());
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
                    var usage =
                            db.queryForMap(
                                    """
                                    SELECT COALESCE(sum(size),0) AS total,COALESCE(sum(size) FILTER(WHERE key=?),0) AS previous,
                                           octet_length(convert_to(?,'UTF8'))::bigint+octet_length(convert_to((?::jsonb)::text,'UTF8')) AS proposed
                                    FROM (SELECT key,octet_length(convert_to(key,'UTF8'))::bigint+octet_length(convert_to(value::text,'UTF8')) AS size
                                          FROM plugin_kv WHERE conversation_id=? AND plugin_id=?) AS current
                                    """,
                                    key,
                                    key,
                                    value,
                                    conv,
                                    plugin);
                    long total = ((Number) usage.get("total")).longValue(),
                            previous = ((Number) usage.get("previous")).longValue();
                    long proposed = ((Number) usage.get("proposed")).longValue();
                    if (proposed > previous && Math.addExact(total - previous, proposed) > 4194304)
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

    static void finish(JdbcTemplate db, WasmDispatch.Source s, String outcome) {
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
        if (n == 3) {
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
