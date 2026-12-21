package im.platform.core.im;

import com.fasterxml.jackson.databind.JsonNode;
import im.platform.core.registry.Registry;
import org.springframework.jdbc.core.JdbcTemplate;

import java.util.*;

record Poll(UUID group, UUID message, String plugin, String version, JsonNode creation,
            Presentation.Access access, long revision, boolean voting) {
    private static final String CREATION = """
            FROM messages m JOIN conversations c USING(conversation_id)
            JOIN wasm_action_receipts r ON r.message_id=m.server_message_id AND r.conversation_id=m.conversation_id
              AND r.plugin_id=m.plugin_id AND r.version=m.plugin_version AND r.action='send_plugin_message'
            JOIN wasm_event_sources origin ON origin.conversation_id=r.conversation_id AND origin.event_id=r.event_id
              AND origin.actor_id=m.sender_id
            WHERE c.kind='GROUP' AND m.kind='PLUGIN' AND m.fallback_text=r.arguments->>'fallbackText'
            """;

    // Recheck the committed source on claim and each Action. A TEXT reply from an
    // older plugin cannot become a new member command.
    static boolean validSource(JdbcTemplate db, WasmDispatch.Source s) {
        if (s.kind().equals("message.created"))
            return db.queryForObject("""
                    SELECT EXISTS (SELECT FROM outbox_events o JOIN messages m USING(conversation_id)
                    JOIN conversations c USING(conversation_id)
                    WHERE o.message_id=m.server_message_id AND o.event_id=? AND m.conversation_id=? AND m.sender_id=?
                      AND m.kind='TEXT' AND o.event_type='message.created' AND c.kind='GROUP'
                      AND NOT EXISTS (SELECT FROM wasm_action_receipts r WHERE r.message_id=o.message_id))
                    """, Boolean.class, s.event(), s.instance().conversation(), s.actor());
        return s.kind().equals("poll.vote") && db.queryForObject("""
                SELECT EXISTS (SELECT FROM poll_votes v JOIN outbox_events e USING(event_id,conversation_id)
                WHERE v.event_id=? AND v.conversation_id=? AND v.actor_id=? AND v.plugin_id=? AND v.version=?
                  AND e.aggregate_id=v.message_id AND e.event_type='poll.vote' AND e.payload='{}'
                  AND EXISTS (SELECT 1
                """ + CREATION + """
                AND m.server_message_id=v.message_id AND m.conversation_id=v.conversation_id
                AND m.plugin_id=v.plugin_id AND m.plugin_version=v.version))
                """, Boolean.class, s.event(), s.instance().conversation(), s.actor(), s.instance().plugin(), s.version());
    }

    // Serialize vote identities across messages in the group. Keep the group,
    // enabled instance, grants and current lifecycle revision locked through commit.
    static Poll current(JdbcTemplate db, Registry registry, UUID actor, UUID group, UUID message, boolean write) {
        var rows = db.queryForList("SELECT m.plugin_id,m.plugin_version,r.arguments::text " + CREATION
                + " AND m.conversation_id=? AND m.server_message_id=?"
                + (write ? " FOR UPDATE OF c FOR SHARE OF m" : " FOR SHARE OF c,m"), group, message);
        if (rows.isEmpty()) throw Registry.denied();
        var row = rows.getFirst();
        String plugin = (String) row.get("plugin_id"), version = (String) row.get("plugin_version");
        var access = Presentation.resolve(db, registry, actor, group, plugin, version, null, "message_renderer");
        if (access == null) throw Registry.denied();
        var creation = Lifecycle.stored((String) row.get("arguments"));
        if (!WasmBridge.validCreation(creation)) throw new IllegalStateException("Invalid stored poll creation");
        var state = db.queryForMap("""
                SELECT revision, NOT pending AND EXISTS (SELECT FROM plugin_subscriptions
                  WHERE conversation_id=l.conversation_id AND plugin_id=l.plugin_id AND event_type='poll.vote') AS subscribed
                FROM plugin_lifecycle l WHERE conversation_id=? AND plugin_id=? FOR SHARE
                """, group, plugin);
        boolean voting = (boolean) state.get("subscribed")
                && access.permissions().containsAll(Set.of("event.poll.vote", "action.record_vote"));
        if (write && !voting) throw Registry.denied();
        return new Poll(group, message, plugin, version, creation, access, (long) state.get("revision"), voting);
    }

    record Projection(UUID requestId, UUID conversationId, UUID messageId, String pluginId, String version,
                      String purpose, long revision, String packageHash, String rendererHash, JsonNode question,
                      JsonNode options, List<Long> counts, String ownVote, boolean canVote) {}

    Projection projection(JdbcTemplate db, UUID actor, UUID request) {
        // Only a matching receipt counts. Pending work, including an outstanding
        // claim whose outcome is unknown, remains ACCEPTED until reconciled.
        var row = db.queryForMap("""
                SELECT count(*) FILTER(WHERE r.event_id IS NOT NULL AND v.choice=0) AS first_count,
                  count(*) FILTER(WHERE r.event_id IS NOT NULL AND v.choice=1) AS second_count,
                  coalesce(max(CASE WHEN v.actor_id=? THEN
                    CASE WHEN r.event_id IS NOT NULL THEN 'COUNTED'
                    WHEN x.event_id IS NOT NULL OR (l.claim_event IS DISTINCT FROM v.event_id AND
                      (sub.after_order IS NULL OR s.source_order<=sub.after_order)) THEN 'FAILED'
                    ELSE 'ACCEPTED' END END),'NONE') AS own
                FROM poll_votes v JOIN wasm_event_sources s USING(event_id,conversation_id)
                JOIN plugin_lifecycle l USING(conversation_id,plugin_id)
                LEFT JOIN plugin_subscriptions sub ON sub.conversation_id=v.conversation_id
                  AND sub.plugin_id=v.plugin_id AND sub.event_type='poll.vote'
                LEFT JOIN wasm_action_receipts r ON r.conversation_id=v.conversation_id AND r.plugin_id=v.plugin_id
                  AND r.version=v.version AND r.request_id=v.event_id AND r.event_id=v.event_id AND r.action='record_vote'
                LEFT JOIN wasm_execution_results x ON x.event_id=v.event_id AND x.conversation_id=v.conversation_id
                  AND x.plugin_id=v.plugin_id AND x.version=v.version
                WHERE v.conversation_id=? AND v.message_id=? AND v.plugin_id=? AND v.version=?
                """, actor, group, message, plugin, version);
        var own = (String) row.get("own");
        return new Projection(request, group, message, plugin, version, access.purpose(), revision, access.hash(),
                (String) access.artifact().get("renderer_hash"), creation.required("question"), creation.required("options"),
                List.of((long) row.get("first_count"), (long) row.get("second_count")), own, voting && own.equals("NONE"));
    }

    String accept(JdbcTemplate db, UUID actor, UUID request, int choice) {
        var prior = db.queryForList("""
                SELECT message_id=? AND choice=? FROM poll_votes
                WHERE actor_id=? AND conversation_id=? AND request_id=?
                """, Boolean.class, message, choice, actor, group, request);
        if (!prior.isEmpty()) return prior.getFirst() ? "replayed" : "conflict";
        if (db.queryForObject("SELECT EXISTS(SELECT FROM poll_votes WHERE actor_id=? AND message_id=?)",
                Boolean.class, actor, message)) return "conflict";
        UUID event = UUID.randomUUID();
        db.update("""
                INSERT INTO outbox_events(event_id,aggregate_type,aggregate_id,event_type,conversation_id,payload)
                VALUES(?,'message',?,'poll.vote',?,'{}')
                """, event, message, group);
        WasmDispatch.bindSource(db, event, group, actor);
        db.update("""
                INSERT INTO poll_votes(conversation_id,message_id,plugin_id,version,actor_id,request_id,choice,event_id)
                VALUES(?,?,?,?,?,?,?,?)
                """, group, message, plugin, version, actor, request, choice, event);
        return "accepted";
    }
}
