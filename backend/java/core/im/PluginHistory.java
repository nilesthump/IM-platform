package im.platform.core.im;

import org.springframework.jdbc.core.JdbcTemplate;

import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.UUID;

public final class PluginHistory {
    // A missing original artifact must fail the read, not filter out a message.
    static final String SELECT = """
        SELECT m.seq,m.server_message_id,m.sender_id,m.request_id,m.created_at,m.kind,
               CASE m.kind WHEN 'TEXT' THEN m.text_body WHEN 'PLUGIN' THEN m.fallback_text END AS projection,
               m.plugin_id,m.plugin_version,a.renderer_hash
        FROM messages m LEFT JOIN plugin_artifacts a ON (a.plugin_id,a.version)=(m.plugin_id,m.plugin_version)
        WHERE m.conversation_id=?
        """;

    static void requireMember(JdbcTemplate db, UUID actor, UUID conversation, Runnable checkSession) {
        var membership = db.queryForList("""
            SELECT user_id FROM conversation_members
            WHERE conversation_id=? AND user_id=? AND left_at IS NULL FOR SHARE
            """, conversation, actor);
        checkSession.run();
        if (membership.isEmpty()) throw Groups.denied();
    }

    private record Reference(String pluginId, String pluginVersion, String rendererRef, String fallbackText) {}
    private record Detail(String requestId, UUID conversationId, UUID messageId, long seq, Reference plugin) {}

    static String text(ResultSet row) throws SQLException {
        String text = row.getString("projection");
        if (text == null || text.isEmpty() || text.codePointCount(0, text.length()) > 4096)
            throw new IllegalStateException("Invalid committed message text");
        if ("PLUGIN".equals(row.getString("kind"))) {
            for (String field : new String[]{"plugin_id", "plugin_version", "renderer_hash"}) {
                String value = row.getString(field);
                if (value == null || value.isEmpty())
                    throw new IllegalStateException("Invalid committed plugin reference");
            }
        }
        return text;
    }

    public static Object read(JdbcTemplate db, UUID actor, String id, UUID conversation, UUID message, Runnable checkSession) {
        checkSession.run();
        requireMember(db, actor, conversation, checkSession);
        var records = db.query(SELECT + " AND m.server_message_id=?", (row, index) -> {
            String text = text(row);
            var plugin = "TEXT".equals(row.getString("kind")) ? null :
                new Reference(row.getString("plugin_id"), row.getString("plugin_version"), row.getString("renderer_hash"), text);
            return new Detail(id, conversation, message, row.getLong("seq"), plugin);
        }, conversation, message);
        checkSession.run();
        if (records.isEmpty()) throw Groups.denied();
        return records.getFirst();
    }
}
