package im.platform.core.registry;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.*;
import com.fasterxml.jackson.databind.node.*;

import im.platform.shared.authsupport.ApiFailure;

import java.io.IOException;
import java.nio.*;
import java.nio.charset.*;
import java.nio.file.*;
import java.security.*;
import java.security.spec.X509EncodedKeySpec;
import java.util.*;
import java.util.regex.*;

public final class RegistryPackage {
    static final ObjectMapper JSON =
            new ObjectMapper()
                    .enable(
                            DeserializationFeature.FAIL_ON_TRAILING_TOKENS,
                            DeserializationFeature.FAIL_ON_READING_DUP_TREE_KEY);
    static final int BODY_LIMIT = 8 << 20;
    static final Pattern ID = Pattern.compile("[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}");
    private final JsonNode schema, surfaceSchema, pollSchema, legacy;

    public RegistryPackage() throws IOException {
        Path dir =
                Path.of(
                        System.getenv()
                                .getOrDefault("IM_REGISTRY_SCHEMAS", "/run/im-registry-schema"));
        schema = JSON.readTree(Files.readAllBytes(dir.resolve("registry-v2.schema.json")));
        surfaceSchema = JSON.readTree(Files.readAllBytes(dir.resolve("registry-v2.1.schema.json")));
        pollSchema = JSON.readTree(Files.readAllBytes(dir.resolve("registry-v2.2.schema.json")));
        legacy = JSON.readTree(Files.readAllBytes(dir.resolve("v1.schema.json")));
    }

    static ApiFailure invalid() {
        return new ApiFailure(400, "VALIDATION_FAILED", "Registry request is invalid.");
    }

    static void require(boolean ok) {
        if (!ok) throw invalid();
    }

    static String text(byte[] data) {
        try {
            return StandardCharsets.UTF_8.newDecoder().decode(ByteBuffer.wrap(data)).toString();
        } catch (CharacterCodingException e) {
            throw invalid();
        }
    }

    static JsonNode parse(byte[] data) throws IOException {
        try {
            JsonNode root = JSON.readTree(text(data));
            require(root != null && !root.isMissingNode());
            checkUnicode(root, 0);
            return root;
        } catch (JsonProcessingException malformed) {
            throw invalid();
        }
    }

    static void checkUnicode(JsonNode node, int depth) {
        require(depth <= 32); // accepted Register and View trees are shallower
        if (node.isTextual())
            require(node.textValue().codePoints().noneMatch(c -> c >= 0xd800 && c <= 0xdfff));
        if (node.isContainerNode()) node.forEach(item -> checkUnicode(item, depth + 1));
        if (node.isObject())
            node.fieldNames()
                    .forEachRemaining(
                            s ->
                                    require(
                                            s.codePoints()
                                                    .noneMatch(c -> c >= 0xd800 && c <= 0xdfff)));
    }

    public boolean matches(String name, JsonNode value) {
        return matches(schema.required("$defs").required(name), value, schema);
    }

    private JsonNode registrationSchema(JsonNode req) {
        return switch (req.path("package").path("manifest").path("apiVersion").asText("")) {
            case "2.1" -> surfaceSchema;
            case "2.2" -> pollSchema;
            default -> schema;
        };
    }

    boolean matchesRegistration(JsonNode req) {
        var document = registrationSchema(req);
        return matches(document.requiredAt("/$defs/Register"), req, document);
    }

    private boolean matches(JsonNode shape, JsonNode value, JsonNode document) {
        if (shape.has("$ref")) {
            String ref = shape.get("$ref").textValue();
            int fragment = ref.indexOf('#');
            JsonNode target = switch (ref.substring(0, fragment)) {
                case "" -> document;
                case "registry-v2.schema.json" -> schema;
                case "./v1.schema.json" -> legacy;
                default -> throw new IllegalStateException("Unsupported Registry schema reference: " + ref);
            };
            return matches(target.requiredAt(ref.substring(fragment + 1)), value, target);
        }
        if (shape.has("oneOf")) {
            int found = 0;
            for (var opt : shape.get("oneOf")) if (matches(opt, value, document)) found++;
            return found == 1;
        }
        if (shape.has("const")) return shape.get("const").equals(value);
        if (shape.has("enum")) {
            for (var v : shape.get("enum")) if (v.equals(value)) return true;
            return false;
        }
        switch (shape.required("type").textValue()) {
            case "object" -> {
                if (!value.isObject()) return false;
                for (var key : shape.path("required"))
                    if (!value.has(key.textValue())) return false;
                var fields = value.fields();
                while (fields.hasNext()) {
                    var f = fields.next();
                    var sub = shape.path("properties").get(f.getKey());
                    if (sub == null) {
                        if (!shape.path("additionalProperties").asBoolean(true)) return false;
                    } else if (!matches(sub, f.getValue(), document)) return false;
                }
            }
            case "array" -> {
                if (!value.isArray()
                        || value.size() < shape.path("minItems").asInt(0)
                        || value.size() > shape.path("maxItems").asInt(Integer.MAX_VALUE))
                    return false;
                Set<JsonNode> seen = new HashSet<>();
                for (var v : value)
                    if (!matches(shape.required("items"), v, document)
                            || shape.path("uniqueItems").asBoolean() && !seen.add(v)) return false;
            }
            case "string" -> {
                if (!value.isTextual()) return false;
                String s = value.textValue();
                int n = s.codePointCount(0, s.length());
                return n >= shape.path("minLength").asInt(0)
                        && n <= shape.path("maxLength").asInt(Integer.MAX_VALUE)
                        && (!shape.has("pattern") || s.matches(shape.get("pattern").textValue()))
                        && (!"uuid".equals(shape.path("format").textValue())
                                || ID.matcher(s.toLowerCase(Locale.ROOT)).matches());
            }
            default -> throw new IllegalStateException("Unsupported Registry schema " + shape);
        }
        return true;
    }

    // All validated signed property names and string values are ASCII. Jackson
    // string escaping agrees with JCS for this subset; arrays retain their order.
    static JsonNode sorted(JsonNode node) {
        if (node.isArray()) {
            var a = JSON.createArrayNode();
            for (var item : node) a.add(sorted(item));
            return a;
        }
        if (!node.isObject()) return node;
        TreeMap<String, JsonNode> fields = new TreeMap<>();
        node.fields().forEachRemaining(e -> fields.put(e.getKey(), sorted(e.getValue())));
        return JSON.createObjectNode().setAll(fields);
    }

    static byte[] canonical(JsonNode node) throws JsonProcessingException {
        return JSON.writeValueAsBytes(sorted(node));
    }

    static byte[] base64(String s) {
        byte[] b;
        try {
            b = Base64.getDecoder().decode(s);
        } catch (IllegalArgumentException malformed) {
            throw invalid();
        }
        require(Base64.getEncoder().encodeToString(b).equals(s));
        return b;
    }

    static String hash(byte[] bytes) {
        try {
            return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(bytes));
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
    }

    private static void wasm(byte[] data) {
        require(
                data.length >= 8
                        && Arrays.equals(
                                data, 0, 8, new byte[] {0, 97, 115, 109, 1, 0, 0, 0}, 0, 8));
        int p = 8, last = 0;
        while (p < data.length) {
            int id = data[p++] & 255, rank = id == 12 ? 19 : id * 2;
            require(id <= 12 && (id == 0 || rank > last));
            if (id != 0) last = rank;
            long n = 0;
            for (int i = 0; ; i++) {
                require(p < data.length && i < 5);
                int octet = data[p++] & 255;
                require(i != 4 || octet <= 15);
                n |= (long) (octet & 127) << (i * 7);
                if (octet < 128) break;
            }
            require(n <= data.length - p);
            p += (int) n;
        }
    }

    private static void bitmap(byte[] data) {
        require(data.length >= 54 && data[0] == 'B' && data[1] == 'M');
        var b = ByteBuffer.wrap(data).order(ByteOrder.LITTLE_ENDIAN);
        int w = b.getInt(18), h = b.getInt(22);
        require(w >= 1 && w <= 1024 && h >= 1 && h <= 1024);
        int pixels = h * 4 * ((3 * w + 3) / 4);
        require(
                b.getInt(2) == data.length
                        && b.getInt(6) == 0
                        && b.getInt(10) == 54
                        && b.getInt(14) == 40
                        && b.getShort(26) == 1
                        && b.getShort(28) == 24
                        && b.getInt(30) == 0
                        && (b.getInt(34) == 0 || b.getInt(34) == pixels)
                        && b.getInt(46) == 0
                        && b.getInt(50) == 0
                        && data.length == 54 + pixels);
    }

    private static final String WS = "[ \\t\\r\\n]*+";
    private static final Pattern RULE =
            Pattern.compile(WS + "\\.[a-z][a-z0-9-]{0,47}" + WS + "\\{" + WS);
    private static final Pattern DECL =
            Pattern.compile(
                    "(?:background-color|color)"
                            + WS
                            + ":"
                            + WS
                            + "#[a-fA-F0-9]{6}"
                            + WS
                            + ";"
                            + WS);
    private static final Pattern END = Pattern.compile("\\}" + WS);

    private static void css(String s) {
        int i = 0;
        require(!s.isEmpty());
        var rule = RULE.matcher(s);
        var decl = DECL.matcher(s);
        var end = END.matcher(s);
        while (i < s.length()) {
            require(rule.region(i, s.length()).lookingAt());
            i = rule.end();
            require(decl.region(i, s.length()).lookingAt());
            do {
                i = decl.end();
            } while (decl.region(i, s.length()).lookingAt());
            require(end.region(i, s.length()).lookingAt());
            i = end.end();
        }
    }

    private String role(String path, byte[] bytes, JsonNode m) throws IOException {
        if (path.equals(m.path("backendEntry").textValue())) {
            wasm(bytes);
            return "BACKEND";
        }
        if (path.endsWith(".bmp")) {
            bitmap(bytes);
            return "RESOURCE";
        }
        String s = text(bytes);
        require(s.codePoints().noneMatch(c -> c < 32 && c != 9 && c != 10 && c != 13 || c == 127));
        if (path.equals(m.required("rendererEntry").textValue())) {
            if ("DECLARATIVE_UI".equals(m.get("executionType").textValue()))
                require(matches("View", parse(bytes)));
            else
                require(
                        s.codePoints()
                                .anyMatch(
                                        c ->
                                                !(" \t\r\n\u00a0\u1680\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009\u200a\u2028\u2029\u202f\u205f\u3000\ufeff"
                                                                .indexOf(c)
                                                        >= 0)));
            return "RENDERER";
        }
        if (path.equals("ui/render.css")) {
            require(!"DECLARATIVE_UI".equals(m.get("executionType").textValue()));
            css(s);
        } else require(path.startsWith("ui/assets/") && path.endsWith(".txt"));
        return "RESOURCE";
    }

    static Set<String> set(JsonNode array) {
        Set<String> result = new HashSet<>();
        array.forEach(n -> result.add(n.textValue()));
        return result;
    }

    record Verified(
            JsonNode manifest,
            String id,
            String hash,
            String plugin,
            String version,
            String kind,
            String validatorVersion,
            String renderer,
            String backend,
            byte[] key,
            byte[] bytes) {
        String format() {
            return manifest.required("apiVersion").textValue();
        }

        Object receipt() {
            return Map.of(
                    "requestId",
                    id,
                    "packageHash",
                    hash,
                    "pluginId",
                    plugin,
                    "version",
                    version,
                    "executionType",
                    kind,
                    "rendererHash",
                    renderer,
                    "validatorVersion",
                    validatorVersion,
                    "result",
                    "VERIFIED");
        }
    }

    Verified verify(JsonNode req) throws IOException {
        JsonNode pkg = req.get("package"),
                m = pkg.get("manifest"),
                files = pkg.get("files"),
                payloads = pkg.get("payloads");
        var classes =
                Map.of("ui", "ui", "event", "events", "action", "actions", "query", "queries");
        Set<String> slots = new HashSet<>(), caps = new HashSet<>();
        for (var item : m.get("permissions")) {
            String[] p = item.textValue().split("\\.", 2);
            caps.add(classes.get(p[0]));
            if (p[0].equals("ui")) slots.add(p[1]);
        }
        require(
                caps.contains("ui")
                        && caps.equals(set(m.get("capabilities")))
                        && slots.equals(set(m.get("slots"))));
        if ("2.2".equals(m.get("apiVersion").textValue()))
            require(set(m.get("permissions")).containsAll(Set.of(
                    "ui.message_renderer", "event.message.created", "event.poll.vote",
                    "action.send_plugin_message", "action.record_vote")));
        require(files.size() == payloads.size());
        int total = 0;
        String previous = "", renderer = null, backend = null;
        for (int i = 0; i < files.size(); i++) {
            var f = files.get(i);
            String path = f.get("path").textValue();
            var payload = payloads.get(i);
            require(path.compareTo(previous) > 0 && path.equals(payload.get("path").textValue()));
            previous = path;
            byte[] b = base64(payload.get("base64").textValue());
            total += b.length;
            require(b.length <= 1 << 20 && total <= 4 << 20);
            String h = hash(b);
            require(h.equals(f.get("sha256").textValue()));
            String role = role(path, b, m);
            require(role.equals(f.get("role").textValue()));
            if (role.equals("BACKEND")) backend = h;
            if (role.equals("RENDERER")) renderer = h;
        }
        String kind = m.get("executionType").textValue();
        require(renderer != null && (!kind.equals("BUSINESS") || backend != null));
        var signed = JSON.createObjectNode();
        signed.set("files", files);
        signed.set("manifest", m);
        byte[] key = base64(m.get("signerKey").textValue()),
                signature = base64(pkg.get("signature").textValue());
        require(key.length == 32 && signature.length == 64);
        byte[] spki =
                ByteBuffer.allocate(44)
                        .put(HexFormat.of().parseHex("302a300506032b6570032100"))
                        .put(key)
                        .array();
        try {
            var verifier = Signature.getInstance("Ed25519");
            verifier.initVerify(
                    KeyFactory.getInstance("Ed25519").generatePublic(new X509EncodedKeySpec(spki)));
            verifier.update(canonical(signed));
            require(verifier.verify(signature));
        } catch (SignatureException
                | InvalidKeyException
                | java.security.spec.InvalidKeySpecException malformed) {
            throw invalid();
        } catch (NoSuchAlgorithmException e) {
            throw new IllegalStateException(e);
        }
        byte[] bytes = canonical(pkg);
        String hash = hash(bytes);
        require(hash.equals(req.get("packageHash").textValue()));
        return new Verified(
                m,
                req.get("requestId").textValue(),
                hash,
                m.get("pluginId").textValue(),
                m.get("version").textValue(),
                kind,
                registrationSchema(req).requiredAt("/$defs/Receipt/properties/validatorVersion/const").textValue(),
                renderer,
                backend,
                key,
                bytes);
    }
}
