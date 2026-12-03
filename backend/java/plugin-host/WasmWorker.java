package im.platform.pluginhost;

import com.fasterxml.jackson.databind.*;

import jakarta.servlet.http.HttpServletRequest;

import org.springframework.http.ResponseEntity;

import java.io.*;
import java.net.*;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.util.*;
import java.util.concurrent.*;

final class WasmWorker implements AutoCloseable {
    private static final int MAILBOX = 65536;
    private static final int MODULE_LIMIT = 1048576;
    private static final ObjectMapper JSON =
            new ObjectMapper(
                            com.fasterxml.jackson.core.JsonFactory.builder()
                                    .streamReadConstraints(
                                            com.fasterxml.jackson.core.StreamReadConstraints
                                                    .builder()
                                                    .maxNestingDepth(65536)
                                                    .maxNumberLength(65536)
                                                    .build())
                                    .build())
                    .enable(
                            DeserializationFeature.FAIL_ON_READING_DUP_TREE_KEY,
                            DeserializationFeature.FAIL_ON_TRAILING_TOKENS);
    private final URI core =
            URI.create(System.getenv().getOrDefault("IM_WASM_CORE_URL", "http://core-java:8080"));
    private final List<Slot> slots = List.of(new Slot(), new Slot());
    private final ArrayBlockingQueue<Slot> idle = new ArrayBlockingQueue<>(2);
    private final Set<String> active = ConcurrentHashMap.newKeySet();
    private final ScheduledExecutorService watchdog =
            Executors.newSingleThreadScheduledExecutor(
                    Thread.ofPlatform().daemon(true).name("wasm-watchdog").factory());

    WasmWorker() {
        idle.addAll(slots);
    }

    private static final class Slot {
        Process process;
        boolean closed;
        DataInputStream in;
        DataOutputStream out;

        synchronized Process start() throws IOException {
            if (closed) throw new IOException("Plugin Host is shutting down");
            if (process != null) return process;
            var builder =
                    new ProcessBuilder(
                            System.getenv()
                                    .getOrDefault(
                                            "IM_WASM_WORKER", "/usr/local/bin/im-wasm-worker"));
            builder.environment().clear();
            process = builder.redirectError(ProcessBuilder.Redirect.INHERIT).start();
            in = new DataInputStream(new BufferedInputStream(process.getInputStream()));
            out = new DataOutputStream(new BufferedOutputStream(process.getOutputStream()));
            return process;
        }

        synchronized void shutdown() throws InterruptedException {
            closed = true;
            stop();
        }

        synchronized void stop() throws InterruptedException {
            if (process == null) return;
            process.destroyForcibly();
            if (!process.waitFor(2, TimeUnit.SECONDS))
                throw new IllegalStateException("Cannot confirm worker termination");
            process = null;
        }

        void write(int tag, byte[] bytes) throws IOException {
            out.writeByte(tag);
            out.writeInt(bytes.length);
            out.write(bytes);
            out.flush();
        }

        int tag() throws IOException {
            return in.readUnsignedByte();
        }

        byte[] payload(int min, int max) throws IOException {
            int n = in.readInt();
            if (n < min || n > max) throw new IOException("Invalid worker frame size");
            var bytes = new byte[n];
            in.readFully(bytes);
            return bytes;
        }
    }

    record Reply(int status, byte[] bytes, boolean violation) {}

    private Reply post(String path, String token, byte[] body, int max) throws IOException {
        var connection =
                (HttpURLConnection) core.resolve(path).toURL().openConnection(Proxy.NO_PROXY);
        try {
            connection.setRequestMethod("POST");
            connection.setInstanceFollowRedirects(false);
            connection.setConnectTimeout(1500);
            connection.setReadTimeout(1500);
            connection.setDoOutput(true);
            connection.setRequestProperty("Content-Type", "application/json");
            connection.setRequestProperty("Authorization", "Bearer " + token);
            connection.setFixedLengthStreamingMode(body.length);
            try (var output = connection.getOutputStream()) {
                output.write(body);
            }
            int code = connection.getResponseCode();
            if (code != 200) return new Reply(code, new byte[0], false);
            try (var input = connection.getInputStream()) {
                var bytes = input.readNBytes(max + 1);
                if (bytes.length == 0 || bytes.length > max)
                    throw new IOException("Invalid Core reply size");
                String flag = connection.getHeaderField("X-Wasm-Violation");
                if (flag != null && !flag.equals("1"))
                    throw new IOException("Invalid violation header");
                return new Reply(code, bytes, flag != null);
            }
        } finally {
            connection.disconnect();
        }
    }

    private static JsonNode object(byte[] bytes) throws IOException {
        String text = StandardCharsets.UTF_8.newDecoder().decode(ByteBuffer.wrap(bytes)).toString();
        JsonNode value = JSON.readTree(text);
        if (value == null || !value.isObject()) throw new IOException("Expected JSON object");
        return value;
    }

    private static boolean exact(JsonNode value, String... fields) {
        if (value == null || !value.isObject() || value.size() != fields.length) return false;
        for (String f : fields) if (!value.has(f)) return false;
        return true;
    }

    private static boolean id(JsonNode value, String key) {
        return value.path(key)
                .asText("")
                .matches("(?i)[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}");
    }

    private static boolean scalarText(JsonNode n, int min, int max) {
        if (!n.isTextual()) return false;
        String text = n.textValue();
        int size = text.codePointCount(0, text.length());
        return size >= min
                && size <= max
                && text.codePoints().noneMatch(c -> c >= 0xd800 && c <= 0xdfff);
    }

    private static boolean validEvent(JsonNode event) {
        if (!exact(
                        event,
                        "event",
                        "eventId",
                        "conversationId",
                        "actorId",
                        "pluginId",
                        "version",
                        "payload")
                || !id(event, "eventId")
                || !id(event, "conversationId")
                || !id(event, "actorId")
                || !id(event, "pluginId")
                || !scalarText(event.get("version"), 1, Integer.MAX_VALUE)) return false;
        var p = event.get("payload");
        return switch (event.path("event").asText("")) {
            case "message.created" -> {
                if (!exact(
                                p,
                                "conversationId",
                                "senderId",
                                "messageId",
                                "seq",
                                "requestId",
                                "createdAt",
                                "content")
                        || !event.get("actorId").equals(p.get("senderId"))
                        || !event.get("conversationId").equals(p.get("conversationId"))
                        || !id(p, "messageId")
                        || !id(p, "requestId")
                        || !positive(p.get("seq"))
                        || !exact(p.get("content"), "kind", "text")
                        || !"TEXT".equals(p.path("content").path("kind").textValue())
                        || !scalarText(p.path("content").path("text"), 1, 4096)) yield false;
                try {
                    java.time.OffsetDateTime.parse(p.path("createdAt").asText(""));
                    yield true;
                } catch (java.time.format.DateTimeParseException malformed) {
                    yield false;
                }
            }
            case "member.joined" -> exact(p, "memberId") && id(p, "memberId");
            case "plugin.lifecycle" ->
                    exact(p, "pluginId", "status")
                            && id(p, "pluginId")
                            && Set.of(
                                            "INSTALLING",
                                            "ENABLED",
                                            "DISABLED",
                                            "INSTALL_FAILED",
                                            "AUTO_DISABLED",
                                            "UNINSTALLED",
                                            "RETAINED",
                                            "PURGED")
                                    .contains(p.path("status").asText(""));
            default -> false;
        };
    }

    private static boolean positive(JsonNode n) {
        return n.isIntegralNumber() && n.bigIntegerValue().signum() > 0 && n.canConvertToLong();
    }

    private static boolean validResult(JsonNode result, JsonNode request) {
        String kind = result.path("type").asText("");
        if (kind.equals("rejected"))
            return exact(result, "type", "reason")
                    && Set.of("denied", "invalid", "conflict", "limit", "unavailable_slot")
                            .contains(result.path("reason").asText(""));
        if (kind.equals("action.committed")) {
            var call = request.path("call");
            if (!id(result, "requestId") || !result.get("requestId").equals(call.path("requestId")))
                return false;
            return "send_message".equals(call.path("action").textValue())
                    ? exact(result, "type", "requestId", "messageId", "seq")
                            && id(result, "messageId")
                            && positive(result.path("seq"))
                    : exact(result, "type", "requestId");
        }
        if (!kind.equals("query.page")
                || !exact(
                        result,
                        "apiVersion",
                        "type",
                        "pluginId",
                        "version",
                        "query",
                        "conversationId",
                        "requestPageToken",
                        "items",
                        "hasMore",
                        "nextPageToken",
                        "sideEffects")
                || !result.get("requestPageToken").equals(request.path("pageToken"))
                || !result.get("items").isArray()
                || result.get("items").size() > request.path("pageSize").intValue()
                || !result.get("sideEffects").isIntegralNumber()
                || result.get("sideEffects").bigIntegerValue().signum() != 0
                || !result.get("hasMore").isBoolean()
                || !result.get("nextPageToken").isTextual()) return false;
        for (String key : List.of("apiVersion", "pluginId", "version", "query", "conversationId"))
            if (!result.get(key).equals(request.path(key))) return false;
        boolean more = result.get("hasMore").booleanValue();
        String next = result.get("nextPageToken").textValue();
        if (more
                ? next.isEmpty()
                        || next.equals(request.path("pageToken").textValue())
                        || result.get("items").isEmpty()
                : !next.isEmpty()) return false;
        String query = result.get("query").asText("");
        if ((query.equals("conversation") || query.equals("friendship"))
                && (more || result.get("items").size() > 1)) return false;
        for (var item : result.get("items")) {
            boolean valid =
                    switch (query) {
                        case "conversation" ->
                                exact(item, "conversationId", "kind")
                                        && item.get("conversationId")
                                                .equals(result.get("conversationId"))
                                        && Set.of("DIRECT", "GROUP")
                                                .contains(item.path("kind").asText(""));
                        case "friendship" -> exact(item, "peerUserId") && id(item, "peerUserId");
                        case "members" -> exact(item, "userId") && id(item, "userId");
                        case "messages" ->
                                exact(item, "messageId", "seq", "senderId", "text")
                                        && id(item, "messageId")
                                        && id(item, "senderId")
                                        && positive(item.path("seq"))
                                        && scalarText(item.get("text"), 1, 4096);
                        default -> false;
                    };
            if (!valid) return false;
        }
        return true;
    }

    ResponseEntity<?> run(HttpServletRequest request) throws Exception {
        var bytes = request.getInputStream().readNBytes(129);
        if (bytes.length > 128) return ResponseEntity.badRequest().build();
        var envelope = object(bytes);
        String token = envelope.path("token").textValue();
        if (envelope.size() != 1
                || token == null
                || !token.matches("[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}"))
            return ResponseEntity.badRequest().build();
        var slot = idle.poll();
        if (slot == null) return ResponseEntity.status(429).build();
        String key = null;
        boolean safe = true;
        try {
            Reply claim = post("/__wasm/claim", token, new byte[0], 1500000);
            if (claim.status == 204) return ResponseEntity.noContent().build();
            if (claim.status == 403) return ResponseEntity.status(403).build();
            if (claim.status != 200 || claim.violation)
                throw new IOException("Core refused worker claim: " + claim.status);
            var data = object(claim.bytes);
            if (!exact(data, "module", "event")
                    || !data.path("module").isTextual()
                    || !validEvent(data.get("event")))
                throw new IOException("Malformed claimed invocation");
            var event = data.required("event");
            var module = Base64.getDecoder().decode(data.required("module").textValue());
            var eventBytes = JSON.writeValueAsBytes(event);
            if (module.length == 0 || module.length > MODULE_LIMIT || eventBytes.length > MAILBOX)
                throw new IOException("Invalid claimed module or event");
            String instance =
                    event.required("conversationId").textValue()
                            + "/"
                            + event.required("pluginId").textValue();
            if (!active.add(instance)) return ResponseEntity.status(429).build();
            key = instance;
            safe = false;
            Process child = slot.start();
            var guard = watchdog.schedule(child::destroyForcibly, 8, TimeUnit.SECONDS);
            try {
                String outcome = exchange(slot, token, module, eventBytes);
                if (!guard.cancel(false))
                    throw new IOException("Worker supervision deadline expired");
                safe = true;
                return ResponseEntity.ok(Map.of("outcome", outcome));
            } finally {
                guard.cancel(false);
            }
        } finally {
            if (!safe) slot.stop();
            if (key != null) active.remove(key);
            idle.add(slot);
        }
    }

    private String exchange(Slot slot, String token, byte[] module, byte[] event)
            throws IOException {
        slot.write('M', module);
        int ready = slot.tag();
        slot.payload(0, 0);
        if (ready == 'I') return "incompatible";
        if (ready != 'R') throw new IOException("Unexpected compilation response");
        slot.write('E', event);
        while (true) {
            int tag = slot.tag();
            if (tag != 'Q') {
                slot.payload(0, 0);
                return switch (tag) {
                    case 'S' -> "success";
                    case 'T' -> "timeout";
                    case 'V' -> "limit";
                    case 'P' -> "panic";
                    case 'B' -> "invalid";
                    default -> throw new IOException("Unexpected worker terminal frame");
                };
            }
            byte[] request = slot.payload(1, MAILBOX);
            Reply result = post("/__wasm/call", token, request, MAILBOX);
            if (result.status == 400) {
                slot.write('B', new byte[0]);
                continue;
            }
            if (result.status != 200)
                throw new IOException("Core could not confirm bridge outcome: " + result.status);
            JsonNode response = object(result.bytes);
            String kind = response.path("type").asText("");
            if (!validResult(response, kind.equals("rejected") ? null : object(request))
                    || result.violation
                            && !(kind.equals("rejected")
                                    && "limit".equals(response.path("reason").textValue())))
                throw new IOException("Invalid bridge response");
            slot.write(result.violation ? 'L' : 'A', result.bytes);
        }
    }

    @Override
    public void close() throws InterruptedException {
        for (Slot slot : slots) slot.shutdown();
        watchdog.shutdownNow();
    }
}
