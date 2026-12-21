package im.platform.core.im;

import com.fasterxml.jackson.core.JsonFactory;
import com.fasterxml.jackson.core.JsonParser;
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.core.JsonToken;
import com.fasterxml.jackson.core.StreamReadConstraints;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import im.platform.core.registry.Registry;
import im.platform.shared.authsupport.ApiFailure;
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.http.InvalidMediaTypeException;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.support.TransactionTemplate;

import java.io.IOException;
import java.io.UncheckedIOException;
import java.net.URLDecoder;
import java.nio.ByteBuffer;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.StandardCharsets;
import java.util.*;
import java.util.function.Supplier;

public final class Presentation {
    private static final ObjectMapper JSON = new ObjectMapper().enable(JsonParser.Feature.STRICT_DUPLICATE_DETECTION);
    // A LIFE revision may occupy the whole body budget in decimal or exponent
    // form. Preserve the token until SyncInput normalizes its exact value.
    private static final JsonFactory LIFE = JSON.getFactory().copy().setStreamReadConstraints(
            StreamReadConstraints.builder().maxNumberLength(16384).build());
    static final String PERMISSION = "ui.conversation_surface";
    static final long MAX_REVISION = 9007199254740991L;
    private final JdbcTemplate db;
    private final TransactionTemplate tx;
    private final Registry registry;

    public Presentation(JdbcTemplate db, TransactionTemplate tx, Registry registry) {
        this.db = db;
        this.tx = tx;
        this.registry = registry;
    }

    private static ApiFailure conflict() {
        return new ApiFailure(409, "PRESENTATION_CONFLICT", "Presentation revision or request conflicts.");
    }

    private static String decode(String field) {
        try {
            return URLDecoder.decode(field, StandardCharsets.UTF_8);
        } catch (IllegalArgumentException malformed) {
            throw Groups.invalid();
        }
    }

    static String query(HttpServletRequest request) throws IOException {
        var fields = Objects.requireNonNullElse(request.getQueryString(), "").split("&", -1);
        String id = null;
        int ids = 0;
        for (String field : fields) {
            var pair = field.split("=", 2);
            if (decode(pair[0]).equals("requestId")) {
                ids++;
                id = pair.length == 2 ? decode(pair[1]) : null;
            }
        }
        if (ids == 1 && Groups.validId(id)) request.setAttribute("im.correlation", id);
        if (fields.length != 1 || !Groups.validId(id) || request.getInputStream().read() != -1)
            throw Groups.invalid();
        return id;
    }

    record Update(JsonNode body, String revision) {
        long checkedRevision() {
            if (revision == null || !revision.matches("[0-9]{1,16}")) throw Groups.invalid();
            long value = Long.parseLong(revision);
            if (value > MAX_REVISION) throw Groups.invalid();
            return value;
        }
    }

    static Update read(HttpServletRequest request, String revisionField) throws IOException {
        return read(request, revisionField, 16384);
    }

    static Update read(HttpServletRequest request, String revisionField, int limit) throws IOException {
        byte[] bytes = request.getInputStream().readNBytes(limit + 1);
        var body = JSON.createObjectNode();
        String revision = null;
        var factory = revisionField == null ? LIFE : JSON.getFactory();
        try (var parser = factory.createParser(StandardCharsets.UTF_8.newDecoder().decode(ByteBuffer.wrap(bytes)).toString())) {
            var first = parser.nextToken();
            if (first == null) throw Groups.invalid();
            if (first == JsonToken.START_OBJECT) {
                while (parser.nextToken() != JsonToken.END_OBJECT) {
                    String key = parser.currentName();
                    JsonToken token = parser.nextToken();
                    if (revisionField == null && token != null && token.isNumeric()) {
                        // Lifecycle compares JSON integers by value. Normalize only
                        // complete number tokens after checking the JSON syntax.
                        var raw = parser.getText().getBytes(StandardCharsets.US_ASCII);
                        body.set(key, JSON.readTree(new SyncInput(new java.io.ByteArrayInputStream(raw)).normalized()));
                    } else {
                        // Presentation requires the unsigned decimal spelling, even for zero.
                        if (token == JsonToken.VALUE_NUMBER_INT && key.equals(revisionField)) revision = parser.getText();
                        body.set(key, JSON.readTree(parser));
                    }
                }
            } else {
                parser.skipChildren(); // A valid non-object fails shape validation after authentication.
            }
            if (parser.nextToken() != null) throw Groups.invalid();
        } catch (CharacterCodingException | JsonProcessingException malformed) {
            throw Groups.invalid();
        }
        String id = body.path("requestId").textValue();
        if (Groups.validId(id)) request.setAttribute("im.correlation", id);
        if (bytes.length > limit || request.getQueryString() != null
                || Collections.list(request.getHeaders("Content-Type")).size() != 1)
            throw Groups.invalid();
        try {
            var media = MediaType.parseMediaType(request.getContentType());
            if (!media.getType().equalsIgnoreCase("application") || !media.getSubtype().equalsIgnoreCase("json"))
                throw Groups.invalid();
        } catch (InvalidMediaTypeException malformed) {
            throw Groups.invalid();
        }
        return new Update(body, revision);
    }

    private record Selection(String plugin, String version) {}

    private static Selection selection(JsonNode node) {
        if (node.isNull()) return new Selection(null, null);
        String plugin = node.path("pluginId").textValue(), version = node.path("version").textValue();
        if (node.size() != 2 || !Groups.validId(plugin) || !validVersion(version)) throw Groups.invalid();
        return new Selection(plugin, version);
    }

    static boolean validVersion(String version) {
        return version != null && version.length() <= 64 && version.matches("[0-9]+[.][0-9]+[.][0-9]+(?:-[a-z0-9-]+)?");
    }

    public ResponseEntity<?> handle(HttpServletRequest request, Supplier<Registry.Caller> authenticate) throws IOException {
        var update = request.getMethod().equals("PUT") ? read(request, "expectedRevision") : null;
        String id = update == null ? query(request) : update.body.path("requestId").textValue();
        if (request.getHeaders("Cookie").hasMoreElements() || Collections.list(request.getHeaders("Authorization")).size() > 1)
            throw Groups.invalid();
        var who = authenticate.get();
        String group = decode(request.getRequestURI().split("/")[3]);
        if (!Groups.validId(group) || !Groups.validId(id)) throw Groups.invalid();
        UUID conversation = UUID.fromString(group), requestId = UUID.fromString(id);
        Object result;
        if (update == null) {
            result = tx.execute(status -> snapshot(who, conversation, requestId));
        } else {
            if (update.body.size() != 3 || !update.body.has("selection")) throw Groups.invalid();
            result = change(who, conversation, requestId, update.checkedRevision(), selection(update.body.get("selection")));
        }
        return ResponseEntity.ok().header("Cache-Control", "no-store").body(result);
    }

    record Access(String purpose, String hash, Map<String, Object> artifact, JsonNode manifest,
                  Set<String> permissions) {}

    private static JsonNode stored(String json) {
        try {
            return JSON.readTree(json);
        } catch (JsonProcessingException bad) {
            throw new UncheckedIOException("Invalid stored presentation metadata", bad);
        }
    }

    private static boolean contains(JsonNode array, String value) {
        if (!array.isArray()) return false;
        for (var entry : array) if (value.equals(entry.textValue())) return true;
        return false;
    }

    private Access resolve(UUID actor, UUID group, Selection target, String pinnedPurpose) {
        return resolve(db, registry, actor, group, target.plugin, target.version, pinnedPurpose, "conversation_surface");
    }

    static Access resolve(JdbcTemplate db, Registry registry, UUID actor, UUID group, String plugin,
                          String version, String pinnedPurpose, String slot) {
        if (plugin == null) return null;
        var rows = db.queryForList("""
            SELECT grants::text FROM plugin_instances
            WHERE conversation_id=? AND plugin_id=? AND active_version=? AND status='ENABLED' FOR SHARE
            """, String.class, group, plugin, version);
        if (rows.isEmpty()) return null;
        var grant = stored(rows.getFirst());
        String purpose = grant.path("purpose").asText("");
        if (grant.size() != 4 || !version.equals(grant.path("pluginVersion").textValue())
                || !Set.of("PUBLIC", "PREVIEW", "TEST").contains(purpose)
                || (pinnedPurpose != null && !pinnedPurpose.equals(purpose))
                || !contains(grant.path("permissions"), "ui." + slot)) return null;

        var artifact = registry.eligible(actor, group, plugin, version, purpose);
        if (artifact == null) return null;
        var format = (String) artifact.get("registry_format");
        String grantFormat = grant.path("grantFormat").textValue();
        if ("2.2".equals(format)) {
            if (!"3".equals(grantFormat) || !"BUSINESS".equals(artifact.get("execution_type"))
                    || db.queryForList("SELECT 1 FROM plugin_lifecycle WHERE conversation_id=? AND plugin_id=?",
                            group, plugin).isEmpty()) return null;
        } else if (!"2.1".equals(format) || !"2".equals(grantFormat) || !slot.equals("conversation_surface"))
            return null;
        var manifest = stored((String) artifact.get("manifest"));
        String hash = (String) artifact.get("package_hash");
        if (!format.equals(manifest.path("apiVersion").textValue())
                || !plugin.equals(manifest.path("pluginId").textValue())
                || !version.equals(manifest.path("version").textValue()) || !hash.matches("[0-9a-f]{64}"))
            throw new IllegalStateException("Invalid verified Registry identity");
        if (!contains(manifest.path("slots"), slot)
                || !contains(manifest.path("capabilities"), "ui")) return null;
        var actual = new HashSet<String>();
        for (var permission : grant.get("permissions")) {
            String name = permission.textValue();
            if (name == null || !actual.add(name) || !contains(manifest.path("permissions"), name)) return null;
        }
        return new Access(purpose, hash, artifact, manifest, actual);
    }

    private record Configuration(long revision, Selection selection, String purpose) {}

    private Configuration current(UUID group) {
        var rows = db.query("""
            SELECT revision, plugin_id, version, purpose FROM group_presentations WHERE conversation_id=? FOR SHARE
            """, (r, i) -> new Configuration(r.getLong(1), new Selection(r.getString(2), r.getString(3)), r.getString(4)), group);
        return rows.isEmpty() ? new Configuration(0, new Selection(null, null), null) : rows.getFirst();
    }

    private static Map<String, Object> receipt(UUID group, UUID request, long revision) {
        return Map.of("conversationId", group, "requestId", request, "revision", revision);
    }

    private void requireMember(UUID actor, UUID group) {
        if (db.queryForList("""
            SELECT c.kind FROM conversations c JOIN conversation_members m USING(conversation_id)
            WHERE c.conversation_id=? AND c.kind='GROUP' AND m.user_id=? AND m.left_at IS NULL FOR SHARE OF c,m
            """, group, actor).isEmpty()) throw Groups.denied();
    }

    // Called under the Session lock on both bind and consumption. Never probe the volume first.
    JsonNode webPackage(UUID actor, UUID group, UUID message, String requestId, long revision,
                        JsonNode selection, String renderer) {
        var plugin = selection.get("pluginId").textValue();
        var version = selection.get("version").textValue();
        var purpose = selection.get("purpose").textValue();
        Access access;
        if (message != null) {
            var poll = Poll.current(db, registry, actor, group, message, false);
            if (poll.revision() != revision || !poll.plugin().equals(plugin) || !poll.version().equals(version)
                    || !poll.access().purpose().equals(purpose)) throw Groups.denied();
            access = poll.access();
        } else {
            requireMember(actor, group);
            var state = current(group);
            if (state.revision != revision || !plugin.equals(state.selection.plugin)
                    || !version.equals(state.selection.version) || !purpose.equals(state.purpose)) throw Groups.denied();
            access = resolve(actor, group, state.selection, state.purpose);
        }
        if (access == null || !access.hash.equals(selection.get("packageHash").textValue())
                || !renderer.equals(access.artifact.get("renderer_hash"))
                || !Set.of("CUSTOM_UI", "BUSINESS").contains(access.artifact.get("execution_type"))
                || !contains(access.manifest.path("platforms"), "WEB")) throw Groups.denied();
        return registry.verifiedPackage(access.artifact, UUID.fromString(requestId), plugin, version);
    }

    private Map<String, Object> snapshot(Registry.Caller who, UUID group, UUID request) {
        who.check().run();
        requireMember(who.actor(), group);
        var state = current(group);
        var access = resolve(who.actor(), group, state.selection, state.purpose);
        var result = new HashMap<>(receipt(group, request, state.revision));
        result.put("presentation", access == null ? null : Map.of(
                "pluginId", state.selection.plugin, "version", state.selection.version, "purpose", access.purpose,
                "packageHash", access.hash, "permissions", List.of(PERMISSION)));
        who.check().run();
        return result;
    }

    // All three producers (presentation, lifecycle and automatic disablement)
    // use Groups lock order before allocating per-user Sync cursors.
    static Set<UUID> lockUsers(JdbcTemplate db, UUID actor, UUID group) {
        return new HashSet<>(db.queryForList("""
            SELECT user_id FROM users WHERE user_id=? OR user_id IN
              (SELECT user_id FROM conversation_members WHERE conversation_id=? AND left_at IS NULL)
            ORDER BY user_id FOR NO KEY UPDATE
            """, UUID.class, actor, group));
    }

    static boolean lockOwner(JdbcTemplate db, UUID actor, UUID group) {
        return !db.queryForList("""
            SELECT c.kind FROM conversations c JOIN conversation_members m USING(conversation_id)
            WHERE c.conversation_id=? AND c.kind='GROUP' AND m.user_id=? AND m.left_at IS NULL AND m.role='OWNER'
            FOR UPDATE OF c FOR SHARE OF m
            """, group, actor).isEmpty();
    }

    static List<UUID> recipients(JdbcTemplate db, UUID group) {
        // The group lock blocks inserts. Lock departed memberships too to prevent reactivation.
        return db.queryForList("""
            SELECT CASE WHEN left_at IS NULL THEN user_id END FROM conversation_members
            WHERE conversation_id=? ORDER BY user_id FOR SHARE
            """, UUID.class, group).stream().filter(Objects::nonNull).toList();
    }

    private Map<String, Object> change(Registry.Caller who, UUID group, UUID request, long expected, Selection target) {
        while (true) {
            var result = tx.execute(status -> {
                var users = lockUsers(db, who.actor(), group);
                who.check().run();
                if (!lockOwner(db, who.actor(), group)) throw Groups.denied();
                var members = recipients(db, group);
                if (!users.containsAll(members)) {
                    // A concurrent member addition won the group lock. Retry without writing.
                    status.setRollbackOnly();
                    return null;
                }
                long revision = apply(who.actor(), group, request, expected, target, members);
                who.check().run();
                return receipt(group, request, revision);
            });
            if (result != null) return result;
        }
    }

    private long apply(UUID actor, UUID group, UUID request, long expected, Selection target, List<UUID> members) {
        var prior = db.queryForList("""
            SELECT expected_revision, plugin_id, version, revision FROM group_presentation_receipts
            WHERE actor_id=? AND conversation_id=? AND request_id=?
            """, actor, group, request);
        if (!prior.isEmpty()) {
            var row = prior.getFirst();
            if (expected != (Long) row.get("expected_revision") || !Objects.equals(target.plugin, row.get("plugin_id"))
                    || !Objects.equals(target.version, row.get("version"))) throw conflict();
            return (Long) row.get("revision");
        }

        var state = current(group);
        if (expected != state.revision) throw conflict();
        var access = resolve(actor, group, target, null);
        if (target.plugin != null && access == null) throw Groups.denied();
        String purpose = access == null ? null : access.purpose;
        long revision = state.revision;
        if (!target.equals(state.selection) || !Objects.equals(purpose, state.purpose)) {
            if (revision == MAX_REVISION) throw new IllegalStateException("Presentation revision exhausted");
            revision++;
            if (db.update("""
                INSERT INTO group_presentations(conversation_id,revision,plugin_id,version,purpose) VALUES(?,?,?,?,?)
                ON CONFLICT(conversation_id) DO UPDATE SET revision=excluded.revision,plugin_id=excluded.plugin_id,
                    version=excluded.version,purpose=excluded.purpose
                """, group, revision, target.plugin, target.version, purpose) != 1)
                throw new IllegalStateException("Presentation update failed");
            for (var member : members) Social.event(db, member, "plugin.changed", group, true);
        }
        if (db.update("""
            INSERT INTO group_presentation_receipts(actor_id,conversation_id,request_id,expected_revision,plugin_id,version,revision)
            VALUES(?,?,?,?,?,?,?)
            """, actor, group, request, expected, target.plugin, target.version, revision) != 1)
            throw new IllegalStateException("Presentation receipt missing");
        return revision;
    }
}
