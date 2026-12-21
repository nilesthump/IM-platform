package im.platform.core.im;

import com.fasterxml.jackson.core.*;
import com.fasterxml.jackson.databind.*;
import com.fasterxml.jackson.databind.node.*;

import im.platform.core.registry.Registry;

import org.springframework.jdbc.core.JdbcTemplate;

import java.io.*;
import java.math.*;
import java.nio.ByteBuffer;
import java.nio.charset.*;
import java.util.*;

final class WasmBridge {
    final JdbcTemplate db;
    final Registry registry;
    static final int MAILBOX = 65536;
    private static final JsonFactory FACTORY =
            JsonFactory.builder()
                    .enable(StreamReadFeature.STRICT_DUPLICATE_DETECTION)
                    .streamReadConstraints(
                            StreamReadConstraints.builder()
                                    .maxNestingDepth(MAILBOX)
                                    .maxNumberLength(MAILBOX)
                                    .maxNameLength(MAILBOX)
                                    .build())
                    .streamWriteConstraints(
                            StreamWriteConstraints.builder().maxNestingDepth(MAILBOX).build())
                    .build();
    static final ObjectMapper JSON = new ObjectMapper(FACTORY);
    private static final Set<String> QUERIES =
            Set.of("members", "messages", "friendship", "conversation");
    private static final Set<String> SLOTS =
            Set.of("page", "modal", "panel", "menu", "form", "toolbar", "message_renderer");

    WasmBridge(JdbcTemplate db, Registry registry) {
        this.db = db;
        this.registry = registry;
    }

    record Request(JsonNode call, JsonNode args, boolean storable) {
        boolean action() {
            return args != null;
        }
    }

    record Reply(JsonNode value, boolean violation) {}

    static Reply reject(String reason) {
        return new Reply(
                JSON.createObjectNode().put("type", "rejected").put("reason", reason), false);
    }

    static boolean fields(JsonNode n, String... keys) {
        if (n == null || !n.isObject() || n.size() != keys.length) return false;
        for (String k : keys) if (!n.has(k)) return false;
        return true;
    }

    static boolean uuid(String value) {
        return value != null && Groups.validId(value.toLowerCase(Locale.ROOT));
    }

    static boolean id(JsonNode value, String key) {
        return uuid(value.path(key).textValue());
    }

    private static boolean validScalars(String s) {
        return s.codePoints().noneMatch(c -> c >= 0xd800 && c <= 0xdfff);
    }

    private static boolean text(JsonNode n, String k, String expected) {
        return expected.equals(n.path(k).textValue());
    }

    // Build the tree iteratively. Do not convert arbitrary guest numbers through binary floating
    // point.
    static Request parse(byte[] data, boolean poll) throws IOException {
        if (data.length < 1 || data.length > MAILBOX) return null;
        String document;
        try {
            document = StandardCharsets.UTF_8.newDecoder().decode(ByteBuffer.wrap(data)).toString();
        } catch (CharacterCodingException invalid) {
            return null;
        }
        boolean storable = true;
        var stack = new ArrayDeque<JsonNode>();
        JsonNode root = null;
        try (var parser = FACTORY.createParser(document)) {
            JsonToken token;
            while ((token = parser.nextToken()) != null) {
                if (token == JsonToken.END_OBJECT || token == JsonToken.END_ARRAY) {
                    stack.pop();
                    continue;
                }
                if (token == JsonToken.FIELD_NAME) {
                    String name = parser.currentName();
                    if (!validScalars(name)) return null;
                    if (name.indexOf(0) >= 0) storable = false;
                    continue;
                }
                JsonNode node;
                switch (token) {
                    case START_OBJECT -> node = JSON.createObjectNode();
                    case START_ARRAY -> node = JSON.createArrayNode();
                    case VALUE_TRUE -> node = BooleanNode.TRUE;
                    case VALUE_FALSE -> node = BooleanNode.FALSE;
                    case VALUE_NULL -> node = NullNode.instance;
                    case VALUE_STRING -> {
                        var value = parser.getText();
                        if (!validScalars(value)) return null;
                        if (value.indexOf(0) >= 0) storable = false;
                        node = TextNode.valueOf(value);
                    }
                    case VALUE_NUMBER_INT, VALUE_NUMBER_FLOAT -> {
                        String raw = parser.getText();
                        int exponent = raw.toLowerCase(Locale.ROOT).indexOf('e');
                        boolean zero =
                                raw.substring(0, exponent < 0 ? raw.length() : exponent)
                                        .chars()
                                        .noneMatch(c -> c >= '1' && c <= '9');
                        BigDecimal value = BigDecimal.ZERO;
                        boolean representable = true;
                        if (!zero) {
                            try {
                                value = new BigDecimal(raw).stripTrailingZeros();
                            } catch (NumberFormatException | ArithmeticException outOfRange) {
                                representable = false;
                            }
                            if ((long) value.precision() - value.scale() > 131072
                                    || value.scale() > 16383) representable = false;
                        }
                        if (!representable) {
                            // This numeric marker is never persisted or compared; its Action is
                            // audited as invalid after authorization.
                            storable = false;
                            node = DecimalNode.valueOf(BigDecimal.valueOf(-1));
                        } else node = DecimalNode.valueOf(value);
                    }
                    default -> {
                        return null;
                    }
                }
                if (stack.isEmpty()) {
                    if (root != null || !node.isObject()) return null;
                    root = node;
                } else if (stack.peek() instanceof ArrayNode a) a.add(node);
                else ((ObjectNode) stack.peek()).set(parser.currentName(), node);
                if (node.isContainerNode()) stack.push(node);
            }
        } catch (JsonProcessingException invalid) {
            return null;
        }
        if (root == null || !stack.isEmpty()) return null;
        if (poll) return pollRequest(root, storable);
        boolean action = root.has("call");
        JsonNode c = action ? root.get("call") : root;
        JsonNode args = action ? root.get("args") : null;
        if (c == null
                || !text(c, "apiVersion", "1.0")
                || !id(c, "conversationId")
                || !id(c, "pluginId")
                || !c.path("version").isTextual()
                || c.get("version").textValue().isEmpty()) return null;
        if (action) {
            if (!fields(root, "call", "args")
                    || !fields(
                            c,
                            "apiVersion",
                            "type",
                            "version",
                            "pluginId",
                            "conversationId",
                            "action",
                            "requestId")
                    || !text(c, "type", "action")
                    || !id(c, "requestId")) return null;
            boolean valid =
                    switch (c.path("action").asText("")) {
                        case "send_message" ->
                                fields(args, "text")
                                        && args.path("text").isTextual()
                                        && args.get("text")
                                                        .textValue()
                                                        .codePointCount(
                                                                0,
                                                                args.get("text")
                                                                        .textValue()
                                                                        .length())
                                                >= 1
                                        && args.get("text")
                                                        .textValue()
                                                        .codePointCount(
                                                                0,
                                                                args.get("text")
                                                                        .textValue()
                                                                        .length())
                                                <= 4096;
                        case "plugin_state" ->
                                ((fields(args, "op", "key", "value") && text(args, "op", "put"))
                                                || (fields(args, "op", "key")
                                                        && text(args, "op", "delete")))
                                        && args.path("key").isTextual()
                                        && !args.get("key").textValue().isEmpty();
                        case "ui" ->
                                fields(args, "slot")
                                        && SLOTS.contains(args.path("slot").asText(""));
                        default -> false;
                    };
            if (!valid) return null;
        } else {
            if (!fields(
                            c,
                            "apiVersion",
                            "type",
                            "version",
                            "pluginId",
                            "conversationId",
                            "query",
                            "pageSize",
                            "pageToken")
                    || !text(c, "type", "query")
                    || !QUERIES.contains(c.path("query").asText(""))
                    || !c.path("pageToken").isTextual()) return null;
            var n = c.get("pageSize");
            if (!n.isNumber()
                    || n.decimalValue().scale() > 0
                    || n.decimalValue().compareTo(BigDecimal.ONE) < 0
                    || n.decimalValue().compareTo(BigDecimal.valueOf(100)) > 0) return null;
        }
        return new Request(c, args, storable);
    }

    private static boolean bounded(JsonNode node, int max) {
        if (!node.isTextual()) return false;
        var value = node.textValue();
        return !value.isEmpty() && value.codePointCount(0, value.length()) <= max;
    }

    static boolean validCreation(JsonNode args) {
        if (!fields(args, "question", "options", "fallbackText")
                || !bounded(args.get("question"), 256) || !bounded(args.get("fallbackText"), 4096)) return false;
        var options = args.get("options");
        return options.isArray() && options.size() == 2 && bounded(options.get(0), 128)
                && bounded(options.get(1), 128) && !options.get(0).equals(options.get(1));
    }

    static boolean validChoice(JsonNode n) {
        return n.isNumber() && (n.decimalValue().signum() == 0 || n.decimalValue().compareTo(BigDecimal.ONE) == 0);
    }

    // Only the trusted, signed source selects this document set.
    private static Request pollRequest(JsonNode root, boolean storable) {
        if (!fields(root, "call", "args")) return null;
        var call = root.get("call");
        var args = root.get("args");
        if (!fields(call, "apiVersion", "type", "version", "pluginId", "conversationId", "action", "requestId")
                || !text(call, "apiVersion", "1.1") || !text(call, "type", "action")
                || !Presentation.validVersion(call.get("version").textValue())
                || !Groups.validId(call.get("pluginId").textValue())
                || !Groups.validId(call.get("conversationId").textValue())
                || !Groups.validId(call.get("requestId").textValue())) return null;
        boolean valid = switch (call.get("action").asText("")) {
            case "send_plugin_message" -> validCreation(args);
            case "record_vote" -> fields(args, "messageId", "choice")
                    && Groups.validId(args.get("messageId").textValue()) && validChoice(args.get("choice"));
            default -> false;
        };
        return valid ? new Request(call, args, storable) : null;
    }

    static boolean validPermissions(JsonNode grant, JsonNode manifest) {
        Set<String> actual = new HashSet<>();
        for (var permission : grant.get("permissions")) {
            String name = permission.textValue();
            if (name == null || !actual.add(name) || !WasmDispatch.contains(manifest.get("permissions"), name))
                return false;
        }
        return true;
    }

    WasmDispatch.Grant currentGrant(WasmDispatch.Source s) {
        return currentGrant(s, "events");
    }

    private WasmDispatch.Grant currentGrant(WasmDispatch.Source s, String capability) {
        var row =
                db.queryForList(
                        """
                        SELECT status,active_version,grants::text FROM plugin_instances WHERE conversation_id=? AND plugin_id=? FOR UPDATE
                        """,
                        s.instance().conversation(),
                        s.instance().plugin());
        if (row.isEmpty()
                || !"ENABLED".equals(row.getFirst().get("status"))
                || !s.version().equals(row.getFirst().get("active_version"))) return null;
        try {
            var stored = JSON.readTree(row.getFirst().get("grants").toString());
            if (!fields(stored, "grantFormat", "pluginVersion", "purpose", "permissions")
                    || !text(stored, "pluginVersion", s.version())
                    || !Set.of("PREVIEW", "TEST", "PUBLIC")
                            .contains(stored.path("purpose").asText(""))
                    || !stored.get("permissions").isArray()) return null;
            // Read the gate after acquiring the instance lock. Admitted queries
            // may finish during a pause, but new calls and effects may not.
            var gate = db.queryForList("""
                    SELECT EXISTS (
                       SELECT FROM plugin_subscriptions p JOIN wasm_event_sources s USING(conversation_id)
                       JOIN outbox_events e USING(event_id) WHERE p.conversation_id=? AND p.plugin_id=?
                         AND s.event_id=? AND s.actor_id=? AND p.event_type=? AND e.event_type=p.event_type
                         AND s.source_order>p.after_order
                    ) AND (CASE WHEN ?='events' THEN NOT pending AND claim_event IS NULL
                       ELSE claim_event=? AND claim_version=? AND (?='queries' OR NOT pending) END) IS TRUE
                    FROM plugin_lifecycle WHERE conversation_id=? AND plugin_id=?
                    """, Boolean.class, s.instance().conversation(), s.instance().plugin(), s.event(), s.actor(),
                    s.kind(), capability, s.event(), s.version(), capability, s.instance().conversation(), s.instance().plugin());
            boolean managed = !gate.isEmpty();
            if (managed && !gate.getFirst()) return null;
            String format;
            if (text(stored, "grantFormat", "1")) format = "2.0";
            else if (managed && text(stored, "grantFormat", "2")) format = "2.1";
            else if (managed && text(stored, "grantFormat", "3")) format = "2.2";
            else return null;
            var artifact =
                    registry.eligible(
                            s.actor(),
                            s.instance().conversation(),
                            s.instance().plugin(),
                            s.version(),
                            stored.get("purpose").textValue());
            if (artifact == null
                    || !"BUSINESS".equals(artifact.get("execution_type"))
                    || !format.equals(artifact.get("registry_format")) || !format.equals(s.format())
                    || !s.hash().equals(artifact.get("package_hash"))) return null;
            var manifest = JSON.readTree(artifact.get("manifest").toString());
            if (!validPermissions(stored, manifest)) return null;
            var grant = new WasmDispatch.Grant(stored, manifest, artifact);
            if (!grant.permits("events", "event." + s.kind())) return null;
            if (s.poll()) {
                boolean permitted = switch (s.kind()) {
                    case "message.created" -> grant.permits("actions", "action.send_plugin_message");
                    case "poll.vote" -> grant.permits("actions", "action.record_vote")
                            && grant.permits("ui", "ui.message_renderer")
                            && WasmDispatch.contains(manifest.get("slots"), "message_renderer");
                    default -> false;
                };
                if (!permitted || capability.equals("queries") || !Poll.validSource(db, s)) return null;
            }
            if (managed && !capability.equals("events"))
                registry.verifyContent(artifact, s.event(), s.instance().plugin(), s.version());
            return grant;
        } catch (IOException bad) {
            throw new UncheckedIOException("Invalid stored JSON", bad);
        }
    }

    Reply call(WasmDispatch.Source s, Request req) {
        var c = req.call;
        boolean action = req.action();
        String kind = c.get(action ? "action" : "query").textValue();
        if (action && (kind.equals("send_message") || kind.equals("send_plugin_message"))) {
            // Take the sender FK lock before the conversation so a replacement
            // login cannot hold the user while a poll reader waits on this send.
            db.queryForObject("SELECT 1 FROM users WHERE user_id=? FOR KEY SHARE",
                    Integer.class, s.actor());
            // As in lifecycle, lock the conversation before the instance.
            db.queryForObject("SELECT 1 FROM conversations WHERE conversation_id=? FOR UPDATE",
                    Integer.class, s.instance().conversation());
        }
        var grant = currentGrant(s, action ? "actions" : "queries");
        boolean allowed =
                grant != null
                        && c.get("pluginId").textValue().equals(s.instance().plugin())
                        && c.get("conversationId")
                                .textValue()
                                .equals(s.instance().conversation().toString())
                        && c.get("version").textValue().equals(s.version())
                        && grant.permits(
                                action ? "actions" : "queries",
                                (action ? "action." : "query.") + kind);
        if (allowed && s.poll())
            allowed = s.event().toString().equals(c.required("requestId").textValue())
                    && (s.kind().equals("message.created") && kind.equals("send_plugin_message")
                        || s.kind().equals("poll.vote") && kind.equals("record_vote"));
        if (allowed && action && kind.equals("ui")) {
            String slot = req.args.get("slot").textValue();
            allowed =
                    grant.permits("ui", "ui." + slot)
                            && WasmDispatch.contains(grant.manifest().get("slots"), slot);
        }
        if (action) return WasmResult.apply(db, s, req, allowed);
        if (!allowed) return reject("denied");
        return query(s, c, kind);
    }

    private Reply query(WasmDispatch.Source s, JsonNode c, String kind) {
        String token = c.get("pageToken").textValue();
        var conv = s.instance().conversation();
        int limit = c.get("pageSize").intValue();
        List<Map<String, Object>> rows;
        switch (kind) {
            case "conversation" -> {
                if (!token.isEmpty()) return reject("invalid");
                rows =
                        db.queryForList(
                                "SELECT conversation_id AS \"conversationId\",kind FROM"
                                        + " conversations WHERE conversation_id=?",
                                conv);
            }
            case "friendship" -> {
                if (!token.isEmpty()) return reject("invalid");
                rows =
                        db.queryForList(
                                """
                                SELECT CASE WHEN user_low_id=? THEN user_high_id ELSE user_low_id END AS "peerUserId"
                                FROM friendships WHERE direct_conversation_id=? AND ? IN (user_low_id,user_high_id)
                                """,
                                s.actor(),
                                conv,
                                s.actor());
            }
            case "members" -> {
                if (!token.isEmpty() && !uuid(token)) return reject("invalid");
                var after = token.isEmpty() ? null : UUID.fromString(token);
                rows =
                        db.queryForList(
                                """
                                SELECT user_id AS "userId" FROM conversation_members WHERE conversation_id=? AND left_at IS NULL
                                AND (?::uuid IS NULL OR user_id>?::uuid) ORDER BY user_id LIMIT ?
                                """,
                                conv,
                                after,
                                after,
                                limit + 1);
            }
            case "messages" -> {
                long after = 0;
                if (!token.isEmpty()) {
                    if (!token.matches("[1-9][0-9]{0,18}")) return reject("invalid");
                    try {
                        after = Long.parseLong(token);
                    } catch (NumberFormatException overflow) {
                        return reject("invalid");
                    }
                }
                rows =
                        db.queryForList(
                                """
                                SELECT server_message_id AS "messageId",seq,sender_id AS "senderId",text_body AS text
                                FROM messages WHERE conversation_id=? AND kind='TEXT' AND seq>? ORDER BY seq LIMIT ?
                                """,
                                conv,
                                after,
                                limit + 1);
            }
            default -> throw new IllegalStateException("Unexpected authorized query");
        }
        var page =
                JSON.createObjectNode()
                        .put("apiVersion", "1.0")
                        .put("type", "query.page")
                        .put("version", s.version())
                        .put("conversationId", conv.toString())
                        .put("pluginId", s.instance().plugin())
                        .put("query", kind)
                        .put("requestPageToken", token)
                        .put("sideEffects", 0);
        int count = Math.min(rows.size(), limit);
        while (true) {
            boolean more = count < rows.size();
            if (more && count == 0) return new Reply(reject("limit").value(), true);
            String next =
                    more
                            ? rows.get(count - 1)
                                    .get(kind.equals("members") ? "userId" : "seq")
                                    .toString()
                            : "";
            page.put("hasMore", more).put("nextPageToken", next);
            page.set("items", JSON.valueToTree(rows.subList(0, count)));
            if (bytes(page).length <= MAILBOX) return new Reply(page, false);
            if (count == 0) return new Reply(reject("limit").value(), true);
            count--;
        }
    }

    static byte[] bytes(JsonNode node) {
        try {
            return JSON.writeValueAsBytes(node);
        } catch (IOException io) {
            throw new UncheckedIOException(io);
        }
    }
}
