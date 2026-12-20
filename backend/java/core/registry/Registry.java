package im.platform.core.registry;

import static im.platform.core.registry.RegistryPackage.*;

import com.fasterxml.jackson.databind.JsonNode;

import im.platform.shared.authsupport.ApiFailure;

import jakarta.servlet.http.HttpServletRequest;

import org.springframework.http.*;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.support.TransactionTemplate;

import java.io.*;
import java.net.URLDecoder;
import java.nio.charset.StandardCharsets;
import java.util.*;
import java.util.function.Supplier;

public final class Registry {
    private final JdbcTemplate db;
    private final TransactionTemplate tx;
    private final RegistryPackage validator;

    public Registry(JdbcTemplate db, TransactionTemplate tx) throws IOException {
        this.db = db;
        this.tx = tx;
        this.validator = new RegistryPackage();
    }

    private Registry(JdbcTemplate db, TransactionTemplate tx, RegistryPackage validator) {
        this.db = db;
        this.tx = tx;
        this.validator = validator;
    }

    public Registry withDatabase(JdbcTemplate db, TransactionTemplate tx) {
        return new Registry(db, tx, validator);
    }

    public record Caller(UUID actor, Runnable check) {}

    private Map<String, Object> one(String sql, Object... args) {
        var rows = db.queryForList(sql, args);
        if (rows.size() > 1) throw new IllegalStateException("Expected unique Registry result");
        return rows.isEmpty() ? null : rows.getFirst();
    }

    private static ApiFailure denied() {
        return new ApiFailure(403, "AUTHORIZATION_DENIED", "Access denied");
    }

    private static ApiFailure conflict() {
        return new ApiFailure(409, "REGISTRY_CONFLICT", "Registry version or request conflicts.");
    }

    private static boolean writesEnabled(String format) {
        String name = switch (format) {
            case "2.0" -> "IM_REGISTRY_WRITES";
            case "2.1" -> "IM_REGISTRY_21_WRITES";
            default -> throw new IllegalStateException("Unknown Registry write format: " + format);
        };
        return switch (System.getenv().getOrDefault(name, "false")) {
            case "true" -> true;
            case "false" -> false;
            default -> throw new IllegalStateException("Invalid Registry write configuration");
        };
    }

    private static String decode(String raw, boolean query) {
        try {
            return URLDecoder.decode(query ? raw : raw.replace("+", "%2B"), StandardCharsets.UTF_8);
        } catch (IllegalArgumentException malformed) {
            throw invalid();
        }
    }

    private static void correlate(HttpServletRequest r, String id) {
        if (id != null && ID.matcher(id).matches()) r.setAttribute("im.correlation", id);
    }

    private static void credentials(HttpServletRequest r) {
        require(
                !r.getHeaders("Cookie").hasMoreElements()
                        && Collections.list(r.getHeaders("Authorization")).size() <= 1);
    }

    public ResponseEntity<?> handle(HttpServletRequest r, Supplier<Caller> authenticate)
            throws IOException {
        Object body;
        boolean post = r.getMethod().equals("POST");
        if (post) {
            byte[] bytes = r.getInputStream().readNBytes(BODY_LIMIT + 1);
            require(bytes.length <= BODY_LIMIT);
            JsonNode req = parse(bytes);
            correlate(r, req.path("requestId").textValue());
            require(r.getContentType() != null && r.getQueryString() == null);
            try {
                MediaType media = MediaType.parseMediaType(r.getContentType());
                require(
                        media.getType().equalsIgnoreCase("application")
                                && media.getSubtype().equalsIgnoreCase("json"));
            } catch (InvalidMediaTypeException e) {
                throw invalid();
            }
            require(validator.matchesRegistration(req));
            credentials(r);
            Caller who = authenticate.get();
            body =
                    tx.execute(
                            status -> {
                                try {
                                    return register(who, req);
                                } catch (IOException io) {
                                    throw new UncheckedIOException(io);
                                }
                            });
        } else {
            Map<String, String> q = new HashMap<>();
            boolean validQuery = true;
            int requestIds = 0;
            for (String field : Objects.requireNonNullElse(r.getQueryString(), "").split("&", -1)) {
                String[] kv = field.split("=", 2);
                String k = decode(kv[0], true), v = kv.length == 2 ? decode(kv[1], true) : "";
                if (k.equals("requestId")) requestIds++;
                if (q.putIfAbsent(k, v) != null || v.isEmpty()
                        || !Set.of("requestId", "purpose", "expectedHash").contains(k)) {
                    validQuery = false;
                }
            }
            if (requestIds == 1) correlate(r, q.get("requestId"));
            require(validQuery);
            String[] parts = r.getRequestURI().split("/", -1);
            require(parts.length == 7 && r.getInputStream().read() == -1);
            String conv = decode(parts[3], false),
                    plugin = decode(parts[5], false),
                    version = decode(parts[6], false);
            require(
                    ID.matcher(conv).matches()
                            && ID.matcher(plugin).matches()
                            && !version.isEmpty()
                            && ID.matcher(q.getOrDefault("requestId", "")).matches()
                            && Set.of("PREVIEW", "TEST", "PUBLIC")
                                    .contains(q.getOrDefault("purpose", "")));
            credentials(r);
            Caller who = authenticate.get();
            body =
                    tx.execute(
                            status -> {
                                try {
                                    return fetch(who, UUID.fromString(conv), plugin, version, q);
                                } catch (IOException io) {
                                    throw new UncheckedIOException(io);
                                }
                            });
        }
        return ResponseEntity.status(post ? 201 : 200)
                .cacheControl(CacheControl.noStore())
                .body(body);
    }

    private Object register(Caller who, JsonNode req) throws IOException {
        who.check.run();
        var manifest = req.get("package").get("manifest");
        byte[] key = base64(manifest.get("signerKey").textValue());
        if (one(
                        """
                        SELECT true FROM registry_publishers p JOIN registry_keys k USING(public_key)
                        WHERE p.publisher_id=? AND p.plugin_id=? AND p.public_key=? AND p.active AND NOT k.revoked FOR SHARE OF p,k
                        """,
                        who.actor,
                        manifest.get("pluginId").textValue(),
                        key)
                == null) throw denied();
        var p = validator.verify(req);
        db.queryForList(
                "SELECT pg_advisory_xact_lock(30401,hashtext(?))", who.actor + "/" + p.id());
        db.queryForList(
                "SELECT pg_advisory_xact_lock(30402,hashtext(?))", p.plugin() + "/" + p.version());
        UUID request = UUID.fromString(p.id());
        var replay =
                one(
                        "SELECT plugin_id,version FROM registry_receipts WHERE actor_id=? AND"
                            + " request_id=?",
                        who.actor,
                        request);
        if (replay != null
                && (!p.plugin().equals(replay.get("plugin_id"))
                        || !p.version().equals(replay.get("version")))) throw conflict();
        var artifact =
                one(
                        "SELECT package_hash,publisher_id FROM plugin_artifacts WHERE plugin_id=?"
                            + " AND version=? FOR SHARE",
                        p.plugin(),
                        p.version());
        if (replay != null && artifact == null)
            throw new IllegalStateException("Registry receipt missing its version");
        if (replay == null && !writesEnabled(p.format()))
            throw new ApiFailure(
                    503, "REGISTRY_WRITES_DISABLED", "New registrations are disabled.");
        if (artifact != null) {
            if (!p.hash().equals(artifact.get("package_hash"))
                    || !who.actor.equals(artifact.get("publisher_id"))) throw conflict();
            RegistryVolume.read(p.hash());
        } else {
            RegistryVolume.publish(p.hash(), p.bytes());
            db.update(
                    """
                    INSERT INTO plugin_artifacts(plugin_id,version,package_hash,backend_hash,renderer_hash,manifest,status,
                        registry_format,execution_type,publisher_id,signer_key,validator_version)
                    VALUES(?,?,?,?,?,?::jsonb,'VERIFIED',?,?,?,?,?)
                    """,
                    p.plugin(),
                    p.version(),
                    p.hash(),
                    p.backend(),
                    p.renderer(),
                    p.manifest().toString(),
                    p.format(),
                    p.kind(),
                    who.actor,
                    key,
                    p.validatorVersion());
        }
        if (replay == null)
            db.update(
                    "INSERT INTO registry_receipts(actor_id,request_id,plugin_id,version)"
                        + " VALUES(?,?,?,?)",
                    who.actor,
                    request,
                    p.plugin(),
                    p.version());
        who.check.run();
        return p.receipt();
    }

    public Map<String, Object> eligible(
            UUID actor, UUID conv, String plugin, String version, String purpose) {
        return one(
                """
                SELECT a.registry_format,a.package_hash,a.backend_hash,a.renderer_hash,a.manifest::text,a.execution_type,a.signer_key,a.validator_version
                FROM plugin_artifacts a JOIN conversation_members m ON m.conversation_id=? AND m.user_id=? AND m.left_at IS NULL
                JOIN registry_grants g ON g.actor_id=m.user_id AND g.conversation_id=m.conversation_id
                    AND (g.plugin_id,g.version)=(a.plugin_id,a.version) AND g.purpose=? AND g.granted
                LEFT JOIN LATERAL (SELECT * FROM registry_version_access va WHERE (va.plugin_id,va.version)=(a.plugin_id,a.version) FOR SHARE) v ON true
                WHERE a.plugin_id=? AND a.version=? AND a.status='VERIFIED'
                AND ((a.registry_format='1.0' AND v.publisher_id IS NOT NULL) OR (a.registry_format IN ('2.0','2.1') AND EXISTS
                    (SELECT 1 FROM registry_publishers p JOIN registry_keys k USING(public_key) WHERE p.plugin_id=a.plugin_id
                    AND p.publisher_id=a.publisher_id AND p.public_key=a.signer_key AND p.active AND NOT k.revoked FOR SHARE OF p,k)))
                AND ((g.purpose='TEST' AND g.invited AND g.consented) OR (g.purpose='PREVIEW'
                    AND COALESCE(a.publisher_id,v.publisher_id)=m.user_id AND EXISTS (SELECT 1 FROM registry_preview_spaces s
                    WHERE s.conversation_id=m.conversation_id AND s.owner_id=m.user_id FOR SHARE OF s)) OR (g.purpose='PUBLIC'
                    AND v.publisher_id=COALESCE(a.publisher_id,v.publisher_id) AND v.approved_by<>v.publisher_id))
                FOR SHARE OF a,m,g
                """,
                conv,
                actor,
                purpose,
                plugin,
                version);
    }

    public JsonNode verifiedSurface(Map<String, Object> row, JsonNode manifest, String requestId) {
        String hash = (String) row.get("package_hash");
        try {
            // The read reports proven absent/digest-mismatched content separately from I/O failure.
            byte[] bytes = RegistryVolume.read(hash);
            try {
                var pkg = parse(bytes);
                var request = JSON.createObjectNode().put("requestId", requestId).put("packageHash", hash);
                request.set("package", pkg);
                if (!validator.matchesRegistration(request))
                    throw new IllegalStateException("Stored surface lost its verified shape");
                var verified = validator.verify(request);
                if (!"2.1".equals(verified.format()) || !"CUSTOM_UI".equals(verified.kind())
                        || !verified.renderer().equals(row.get("renderer_hash"))
                        || !manifest.equals(verified.manifest()))
                    throw new IllegalStateException("Stored surface differs from verified Registry metadata");
                return pkg;
            } catch (ApiFailure malformed) {
                // The validator examines a previously registered package, never caller input.
                throw new IllegalStateException("Stored surface failed verification", malformed);
            }
        } catch (IOException failure) {
            throw new UncheckedIOException(failure);
        }
    }

    // Reapply registration checks to the exact stored bytes and metadata.
    // Pure UI has no module. Never infer a backend from a renderer.
    public byte[] verifyContent(Map<String, Object> row, UUID requestId, String plugin, String version) {
        var hash = row.get("package_hash").toString();
        try {
            byte[] bytes = RegistryVolume.read(hash);
            var pkg = parse(bytes);
            var request = JSON.createObjectNode().put("requestId", requestId.toString()).put("packageHash", hash);
            request.set("package", pkg);
            require(validator.matchesRegistration(request));
            var verified = validator.verify(request);
            require(plugin.equals(verified.plugin()) && version.equals(verified.version())
                    && verified.kind().equals(row.get("execution_type"))
                    && verified.format().equals(row.get("registry_format"))
                    && verified.validatorVersion().equals(row.get("validator_version"))
                    && Arrays.equals(verified.key(), (byte[]) row.get("signer_key"))
                    && Objects.equals(verified.backend(), row.get("backend_hash"))
                    && verified.renderer().equals(row.get("renderer_hash"))
                    && verified.manifest().equals(JSON.readTree(row.get("manifest").toString())));
            if (!"BUSINESS".equals(verified.kind())) return null;
            for (var file : pkg.required("payloads"))
                if (file.required("path").equals(verified.manifest().required("backendEntry")))
                    return base64(file.required("base64").textValue());
            throw new IllegalStateException("Verified backend missing");
        } catch (ApiFailure failure) {
            // The validator sees previously verified content, not a caller's package.
            if (!"VALIDATION_FAILED".equals(failure.code)) throw failure;
            var damaged = new ApiFailure(500, "REGISTRY_CONTENT_DAMAGED", "Registry content is damaged.");
            damaged.initCause(failure);
            throw damaged;
        } catch (IOException failure) {
            throw new UncheckedIOException(failure);
        }
    }

    private Object fetch(
            Caller who, UUID conv, String plugin, String version, Map<String, String> q)
            throws IOException {
        who.check.run();
        String purpose = q.get("purpose");
        var row = eligible(who.actor, conv, plugin, version, purpose);
        if (row == null) throw denied();
        String hash = (String) row.get("package_hash");
        if (q.containsKey("expectedHash") && !hash.equals(q.get("expectedHash"))) throw conflict();
        byte[] bytes = RegistryVolume.read(hash);
        if (Set.of("2.0", "2.1").contains(row.get("registry_format")))
            return Map.of(
                    "requestId",
                    q.get("requestId"),
                    "packageHash",
                    hash,
                    "package",
                    JSON.readTree(bytes));
        var result =
                JSON.createObjectNode()
                        .put("requestId", q.get("requestId"))
                        .put("apiVersion", "1.0")
                        .put("pluginId", plugin)
                        .put("version", version)
                        .put("packageHash", hash)
                        .put("backendHash", (String) row.get("backend_hash"))
                        .put("rendererHash", (String) row.get("renderer_hash"))
                        .put("packageBase64", Base64.getEncoder().encodeToString(bytes));
        result.set("manifest", JSON.readTree((String) row.get("manifest")));
        if (!validator.matches("GetLegacy", result))
            throw new IllegalStateException("Invalid stored legacy metadata");
        return result;
    }
}
