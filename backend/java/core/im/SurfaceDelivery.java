package im.platform.core.im;

import com.fasterxml.jackson.databind.JsonNode;
import im.platform.shared.authsupport.ApiFailure;
import im.platform.shared.authsupport.Tokens;
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.http.ResponseEntity;
import org.springframework.transaction.support.TransactionTemplate;

import java.io.IOException;
import java.net.URI;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.time.Duration;
import java.util.*;
import java.util.concurrent.ConcurrentHashMap;
import java.util.function.Consumer;
import java.util.function.Supplier;

public final class SurfaceDelivery {
    private static final String DIGEST = "[a-f0-9]{64}";
    private static final String COOKIE = "__Secure-im-render=";
    private static final String SIGNED_CSP = "default-src 'none'; script-src 'self'; style-src 'self'; "
            + "img-src 'self'; connect-src 'none'; base-uri 'none'; form-action 'none'";
    private static final Map<String, String> MIME = Map.of(
            "script", "text/javascript", "style", "text/css", "image", "image/bmp");
    private static final long LIFETIME = Duration.ofSeconds(60).toNanos();
    private static final SecureRandom RANDOM = new SecureRandom();

    private final TransactionTemplate tx;
    private final Presentation presentation;
    private final Consumer<Tokens.Claims> checkSession;
    private final Map<String, Load> loads = new ConcurrentHashMap<>();
    private long window = System.nanoTime();
    private int requests;

    public SurfaceDelivery(TransactionTemplate tx, Presentation presentation, Consumer<Tokens.Claims> checkSession) {
        this.tx = tx;
        this.presentation = presentation;
        this.checkSession = checkSession;
    }

    // Keep only the authenticated facts. A binding never retains a reusable account credential.
    private record Binding(Tokens.Claims session, UUID group, UUID message, String requestId, long revision,
                           JsonNode selection, String renderer) {}

    private static byte[] randomBytes() {
        var bytes = new byte[32];
        RANDOM.nextBytes(bytes);
        return bytes;
    }

    private static final class Load {
        final String id = HexFormat.of().formatHex(randomBytes());
        final long issued = System.nanoTime();
        byte[] proof;
        Binding binding;
        final Set<String> consumed = new HashSet<>();
    }

    private synchronized boolean allow() {
        long now = System.nanoTime();
        if (now - window >= 1_000_000_000L) {
            window = now;
            requests = 0;
        }
        if (requests >= 512) return false;
        requests++;
        return true;
    }

    private synchronized Load issue() {
        long now = System.nanoTime();
        loads.values().removeIf(load -> now - load.issued >= LIFETIME);
        if (loads.size() >= 4096) return null;
        var load = new Load();
        if (loads.putIfAbsent(load.id, load) != null) throw new IllegalStateException("Render ID collision");
        return load;
    }

    private void requireLive(Load load) {
        if (loads.get(load.id) != load || System.nanoTime() - load.issued >= LIFETIME) throw Groups.denied();
    }

    private static ResponseEntity<?> empty(int status) {
        return ResponseEntity.status(status).header("Cache-Control", "no-store").build();
    }

    public ResponseEntity<?> host(HttpServletRequest request, Supplier<Tokens.Claims> authenticate) throws IOException {
        if (!allow()) return empty(503);
        String[] parts = request.getRequestURI().split("/");
        boolean poll = parts[4].equals("messages");
        var bind = request.getMethod().equals("POST")
                ? Presentation.read(request, poll ? null : "revision", poll ? 4096 : 16384) : null;
        String id = bind == null ? Presentation.query(request) : bind.body().path("requestId").textValue();
        if (request.getHeader("Cookie") != null || request.getHeader("Range") != null
                || Collections.list(request.getHeaders("Authorization")).size() > 1) throw Groups.invalid();
        var session = authenticate.get();
        if (!session.clientType().equals("WEB"))
            throw new ApiFailure(401, "AUTH_CLIENT_TYPE_MISMATCH", "A Web session is required.");
        if (!Groups.validId(parts[3]) || !Groups.validId(id) || poll && !Groups.validId(parts[5]))
            throw Groups.invalid();
        UUID group = UUID.fromString(parts[3]);
        if (bind == null) {
            if (!parts[6].matches(DIGEST)) throw Groups.invalid();
            var load = loads.get(parts[6]);
            if (load != null) synchronized (load) {
                // Recheck after waiting, even if membership has been lost. An unbound ID is cancellable.
                tx.executeWithoutResult(status -> checkSession.accept(session));
                var bound = load.binding;
                if (bound == null || (group.equals(bound.group)
                        && session.userId().equals(bound.session.userId())
                        && session.sessionId().equals(bound.session.sessionId())
                        && session.epoch() == bound.session.epoch())) loads.remove(load.id, load);
            }
            return empty(204);
        }

        var body = bind.body();
        var selection = poll ? body : body.path("presentation");
        var permissions = selection.path("permissions");
        String loadId = body.path("loadId").asText("");
        String renderer = body.path("rendererHash").asText("");
        if (body.size() != (poll ? 8 : 5) || !body.path("loadId").isTextual() || !loadId.matches(DIGEST)
                || !body.path("rendererHash").isTextual() || !renderer.matches(DIGEST)
                || (!poll && selection.size() != 5) || !Groups.validId(selection.path("pluginId").textValue())
                || !Presentation.validVersion(selection.path("version").textValue())
                || !Set.of("TEST", "PREVIEW", "PUBLIC").contains(selection.path("purpose").asText(""))
                || !selection.path("packageHash").isTextual() || !selection.get("packageHash").textValue().matches(DIGEST)
                || !poll && (!permissions.isArray() || permissions.size() != 1
                    || !Presentation.PERMISSION.equals(permissions.get(0).textValue()))) throw Groups.invalid();
        long revision = poll ? PollHttp.revision(body.path("revision")) : bind.checkedRevision();
        var binding = new Binding(session, group, poll ? UUID.fromString(parts[5]) : null,
                id, revision, selection, renderer);
        var load = loads.get(loadId);
        if (load == null) throw Groups.denied();
        synchronized (load) {
            requireLive(load);
            if (load.proof == null || load.binding != null) throw Groups.denied();
            authorize(load, binding, null, null);
            load.binding = binding;
        }
        return ResponseEntity.ok().header("Cache-Control", "no-store").body(Map.of("requestId", id, "loadId", loadId));
    }

    // Serialize bind, consumption and cancellation for this load only. Loss of authority or a
    // failed content/transaction check permanently ends it, without masking the actual cause.
    private byte[] authorize(Load load, Binding binding, String dest, String digest) {
        boolean verified = false;
        try {
            var content = tx.execute(status -> {
                var session = binding.session;
                checkSession.accept(session);
                var result = presentation.webPackage(UUID.fromString(session.userId()), binding.group, binding.message,
                        binding.requestId, binding.revision, binding.selection, binding.renderer);
                var bytes = digest == null ? null : select(result, dest, digest);
                checkSession.accept(session);
                return bytes;
            });
            requireLive(load);
            verified = true;
            return content;
        } finally {
            if (!verified) loads.remove(load.id, load);
        }
    }

    private static String single(HttpServletRequest request, String name) {
        var values = Collections.list(request.getHeaders(name));
        return values.size() == 1 ? values.getFirst() : null;
    }

    private static ResponseEntity.BodyBuilder response(String mime) {
        return ResponseEntity.ok().header("Content-Type", mime).header("Cache-Control", "no-store")
                .header("X-Content-Type-Options", "nosniff").header("Referrer-Policy", "no-referrer");
    }

    private ResponseEntity<?> frame() {
        String parent = System.getenv().getOrDefault("IM_RENDER_PARENT", "https://localhost:8443");
        if (!parent.matches("https://localhost(?::[1-9][0-9]{0,4})?")
                || URI.create(parent).getPort() == 443 || URI.create(parent).getPort() > 65535)
            throw new IllegalStateException("Invalid render parent");
        var load = issue();
        if (load == null) return empty(503);
        String html = "<!doctype html><meta charset=\"utf-8\"><main id=\"view\"></main><script src=\"/boot/"
                + load.id + ".js\" data-parent=\"" + parent + "\"></script>";
        return response("text/html").header("Content-Security-Policy", SIGNED_CSP,
                "worker-src 'none'; frame-src 'none'; object-src 'none'; frame-ancestors " + parent)
                .body(html.getBytes(StandardCharsets.UTF_8));
    }

    private ResponseEntity<?> boot(Load load) throws IOException {
        if (load.proof != null) throw Groups.denied();
        String script = Files.readString(Path.of("/run/im-render/boot.js"));
        if (script.isBlank()) throw new IOException("Empty render bootstrap");
        var proof = randomBytes();
        requireLive(load);
        load.proof = proof;
        return response("text/javascript").header("Set-Cookie", COOKIE + HexFormat.of().formatHex(proof)
                + "; Secure; HttpOnly; SameSite=None; Partitioned; Path=/r/" + load.id + "/")
                .body(script.getBytes(StandardCharsets.UTF_8));
    }

    private ResponseEntity<?> file(Load load, String dest, String digest, String cookie) {
        if (load.binding == null || cookie == null || !cookie.matches(COOKIE + DIGEST)
                || !MessageDigest.isEqual(load.proof, HexFormat.of().parseHex(cookie.substring(COOKIE.length())))) throw Groups.denied();
        byte[] bytes = authorize(load, load.binding, dest, digest);
        if (bytes == null || !load.consumed.add(dest + digest)) throw Groups.denied();
        return response(MIME.get(dest)).body(bytes);
    }

    private static byte[] select(JsonNode pkg, String dest, String digest) {
        var inventory = pkg.required("files");
        for (int i = 0; i < inventory.size(); i++) {
            var entry = inventory.get(i);
            String path = entry.required("path").textValue();
            if (!digest.equals(entry.required("sha256").textValue())) continue;
            boolean permitted = switch (dest) {
                case "script" -> path.equals("ui/render.bundle.js");
                case "style" -> path.equals("ui/render.css");
                case "image" -> path.startsWith("ui/assets/") && path.endsWith(".bmp");
                default -> false;
            };
            if (!permitted) continue;
            // Registry.verify already checked the signed order, path, digest and canonical Base64.
            return Base64.getDecoder().decode(pkg.required("payloads").get(i).required("base64").textValue());
        }
        return null;
    }

    public ResponseEntity<?> render(HttpServletRequest request) throws IOException {
        if (!allow()) return empty(503);
        if (!"1".equals(single(request, "X-IM-Render-Site")) || !"GET".equals(request.getMethod())
                || request.getQueryString() != null || request.getHeader("Authorization") != null
                || request.getHeader("Range") != null || request.getInputStream().read() != -1) throw Groups.denied();
        String path = request.getRequestURI(), dest = single(request, "Sec-Fetch-Dest");
        String mode = single(request, "Sec-Fetch-Mode");
        if (path.equals("/frame")) {
            if (!"iframe".equals(dest) || !"navigate".equals(mode) || request.getHeader("Cookie") != null)
                throw Groups.denied();
            return frame();
        }
        if (!"no-cors".equals(mode) || dest == null || !MIME.containsKey(dest)) throw Groups.denied();
        boolean boot = path.matches("/boot/" + DIGEST + "[.]js");
        if (boot) {
            if (!"script".equals(dest) || request.getHeader("Cookie") != null) throw Groups.denied();
        } else if (!path.matches("/r/" + DIGEST + "/" + DIGEST)) throw Groups.denied();
        String[] parts = path.split("/");
        var load = loads.get(boot ? parts[2].substring(0, 64) : parts[2]);
        if (load == null) throw Groups.denied();
        synchronized (load) {
            requireLive(load);
            return boot ? boot(load) : file(load, dest, parts[3], single(request, "Cookie"));
        }
    }
}
