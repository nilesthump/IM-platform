package im.platform.pluginhost;

import com.fasterxml.jackson.databind.*;

import jakarta.servlet.http.HttpServletRequest;

import org.springframework.http.ResponseEntity;

import java.io.*;
import java.math.BigDecimal;
import java.net.*;
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.util.*;
import java.util.concurrent.*;

final class WasmWorker implements AutoCloseable {
    private static final int MAILBOX = 65536;
    private static final int MODULE_LIMIT = 1048576;
    private static final java.util.regex.Pattern WIRE_TIMESTAMP = java.util.regex.Pattern.compile(
            "(?!0000)[0-9]{4}-[0-9]{2}-[0-9]{2}[Tt](?:[01][0-9]|2[0-3]):[0-5][0-9]:[0-5][0-9]"
                    + "(?:[.][0-9]+)?(?:Z|[+-](?:[01][0-9]|2[0-3]):[0-5][0-9])");
    private static final ObjectMapper JSON =
            new ObjectMapper(
                            com.fasterxml.jackson.core.JsonFactory.builder()
                                    .enable(
                                            com.fasterxml.jackson.core.StreamReadFeature
                                                    .STRICT_DUPLICATE_DETECTION)
                                    .streamReadConstraints(
                                            com.fasterxml.jackson.core.StreamReadConstraints
                                                    .builder()
                                                    .maxNestingDepth(MAILBOX)
                                                    .maxNumberLength(MAILBOX)
                                                    .maxNameLength(MAILBOX)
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

    WasmWorker() {
        idle.addAll(slots);
    }

    // Admission is bounded by the two slots. No task is cancelled: completion
    // means that its underlying exchange, signal or wait has actually returned.
    private static <T> CompletableFuture<T> workerTask(Callable<T> task) {
        var done = new CompletableFuture<T>();
        Thread.ofPlatform().daemon(true).name("wasm-worker").start(() -> {
            try {
                done.complete(task.call());
            } catch (Throwable failure) {
                done.completeExceptionally(failure);
            }
        });
        return done;
    }

    private record Termination(CompletableFuture<?> signal, CompletableFuture<?> exit,
                               CompletableFuture<?> exchange) {
        private static CompletableFuture<Void> observe(CompletableFuture<?> step, Throwable primary) {
            return step.handle((unused, error) -> {
                Throwable cause = error instanceof CompletionException ? error.getCause() : error;
                if (cause != null && cause != primary) {
                    primary.addSuppressed(cause);
                    // A failure can arrive after the request's cleanup deadline.
                    System.getLogger(WasmWorker.class.getName())
                            .log(System.Logger.Level.ERROR, "Wasm worker shutdown", cause);
                }
                return null;
            });
        }

        void await(Throwable failure, Runnable release) {
            var done = CompletableFuture.allOf(observe(signal, failure), observe(exit, failure),
                    observe(exchange, failure)).thenRun(() -> {
                        if (!exit.isCompletedExceptionally()) release.run();
                    });
            try {
                done.get(2, TimeUnit.SECONDS);
            } catch (InterruptedException interrupted) {
                failure.addSuppressed(interrupted);
                Thread.currentThread().interrupt();
            } catch (TimeoutException deadline) {
                failure.addSuppressed(new IOException("Worker termination not confirmed before deadline", deadline));
            } catch (ExecutionException cleanup) {
                failure.addSuppressed(cleanup.getCause());
            }
        }
    }

    private static final class Slot implements AutoCloseable {
        Process process;
        boolean closed;
        DataInputStream in;
        DataOutputStream out;
        CompletableFuture<Process> started = CompletableFuture.completedFuture(null);
        CompletableFuture<String> exchange = CompletableFuture.completedFuture(null);
        Termination stopping;

        private void start() throws IOException {
            if (process != null) return;
            var builder =
                    new ProcessBuilder(
                            System.getenv()
                                    .getOrDefault(
                                            "IM_WASM_WORKER", "/usr/local/bin/im-wasm-worker"));
            builder.environment().clear();
            process = builder.redirectError(ProcessBuilder.Redirect.INHERIT).start();
            in = new DataInputStream(new BufferedInputStream(process.getInputStream()));
            out = new DataOutputStream(new BufferedOutputStream(process.getOutputStream()));
        }

        synchronized CompletableFuture<String> begin(Callable<String> operation) throws IOException {
            if (closed) throw new IOException("Plugin Host is shutting down");
            var child = new CompletableFuture<Process>();
            started = child;
            exchange = workerTask(() -> {
                try {
                    start();
                } finally {
                    // A child created before stream setup failed still needs reaping.
                    child.complete(process);
                }
                return operation.call();
            });
            return exchange;
        }

        synchronized Termination terminate() {
            if (stopping == null) {
                var signal = started.thenCompose(child -> child == null
                        ? CompletableFuture.completedFuture(null) : workerTask(child::destroyForcibly));
                var exit = started.thenCompose(child -> child == null
                        ? CompletableFuture.completedFuture(null) : workerTask(child::waitFor));
                stopping = new Termination(signal, exit, exchange);
            }
            return stopping;
        }

        synchronized void reset() {
            process = null;
            stopping = null;
            started = CompletableFuture.completedFuture(null);
            exchange = CompletableFuture.completedFuture(null);
        }

        @Override
        public void close() throws IOException {
            synchronized (this) { closed = true; }
            var failure = new IOException("Cannot finish Plugin Host shutdown");
            terminate().await(failure, () -> {});
            if (failure.getSuppressed().length > 0) throw failure;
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
            List<String> flags =
                    connection.getHeaderFields().entrySet().stream()
                            .filter(e -> "X-Wasm-Violation".equalsIgnoreCase(e.getKey()))
                            .flatMap(e -> e.getValue().stream())
                            .toList();
            if (!flags.isEmpty()
                    && (code != 200 || !path.equals("/__wasm/call") || !flags.equals(List.of("1"))))
                throw new IOException("Invalid violation header");
            if (code != 200) return new Reply(code, new byte[0], false);
            try (var input = connection.getInputStream()) {
                var bytes = input.readNBytes(max + 1);
                if (bytes.length == 0 || bytes.length > max)
                    throw new IOException("Invalid Core reply size");
                return new Reply(code, bytes, !flags.isEmpty());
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

    private static boolean validPreflight(JsonNode binding) {
        if (!exact(binding, "conversationId", "pluginId", "version", "operationId")) return false;
        for (String field : List.of("conversationId", "pluginId", "operationId")) {
            if (!binding.get(field).asText("").matches("[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}"))
                return false;
        }
        return scalarText(binding.get("version"), 1, 64)
                && binding.get("version").textValue().matches("[0-9]+[.][0-9]+[.][0-9]+(?:-[a-z0-9-]+)?");
    }

    static boolean validEvent(JsonNode event, boolean poll) {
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
        if (poll) {
            for (String key : List.of("eventId", "conversationId", "actorId", "pluginId")) {
                var id = event.get(key).textValue();
                if (!id.equals(id.toLowerCase(Locale.ROOT))) return false;
            }
            if (!scalarText(event.get("version"), 1, 64)
                    || !event.get("version").textValue().matches("[0-9]+[.][0-9]+[.][0-9]+(?:-[a-z0-9-]+)?"))
                return false;
            if ("poll.vote".equals(event.get("event").textValue()))
                return exact(p, "messageId", "choice") && id(p, "messageId")
                        && p.get("messageId").textValue().equals(p.get("messageId").textValue().toLowerCase(Locale.ROOT))
                        && p.get("choice").isIntegralNumber() && p.get("choice").canConvertToInt()
                        && (p.get("choice").intValue() == 0 || p.get("choice").intValue() == 1);
            if (!"message.created".equals(event.get("event").textValue())) return false;
        }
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
                String stamp = p.path("createdAt").textValue();
                if (stamp == null || !WIRE_TIMESTAMP.matcher(stamp).matches()) yield false;
                try {
                    java.time.LocalDate.parse(stamp.substring(0, 10));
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

    private static boolean storableNumber(String raw) {
        // Zero remains representable even when its exponent will not fit a BigDecimal.
        int i = 0;
        while (i < raw.length() && "-.0".indexOf(raw.charAt(i)) >= 0) i++;
        if (i == raw.length() || raw.charAt(i) == 'e' || raw.charAt(i) == 'E') return true;
        try {
            var n = new BigDecimal(raw).stripTrailingZeros();
            return (long) n.precision() - n.scale() <= 131072 && n.scale() <= 16383;
        } catch (NumberFormatException | ArithmeticException exponentOutOfRange) {
            // Jackson supplied a valid number. Its nonzero value exceeds the ABI domain.
            return false;
        }
    }

    // Core has already processed the call. For success and other refusals inspect
    // the original args, including exact numeric tokens, before trusting its reply.
    private record ReplyRequest(JsonNode fields, boolean storable, String op) {}

    private static ReplyRequest replyRequest(byte[] bytes) throws IOException {
        var request = JSON.createObjectNode();
        boolean storable = true;
        String op = "";
        var fieldReader = JSON.reader().without(DeserializationFeature.FAIL_ON_TRAILING_TOKENS);
        try (var p = JSON.getFactory().createParser(bytes)) {
            p.nextToken();
            if (!p.isExpectedStartObjectToken()) return null;
            String key;
            while ((key = p.nextFieldName()) != null) {
                p.nextToken();
                if (!key.equals("args")) {
                    request.set(key, fieldReader.readTree(p));
                    continue;
                }
                if (!p.isExpectedStartObjectToken()) return null;
                int depth = 1;
                while (depth > 0) {
                    switch (p.nextToken()) {
                        case START_ARRAY, START_OBJECT -> depth++;
                        case END_ARRAY, END_OBJECT -> depth--;
                        case FIELD_NAME, VALUE_STRING -> {
                            if (p.getText().indexOf(0) >= 0) storable = false;
                            if (depth == 1 && p.currentToken().isScalarValue()
                                    && "op".equals(p.currentName())) op = p.getText();
                        }
                        case VALUE_NUMBER_INT, VALUE_NUMBER_FLOAT -> {
                            if (!storableNumber(p.getText())) storable = false;
                        }
                    }
                }
                request.putNull(key); // Only the presence of args is needed to bind a receipt.
            }
            if (p.nextToken() != null) return null;
        }
        return new ReplyRequest(request, storable, op);
    }

    // The only number in the restricted request is choice. Compare its actual
    // token before accepting a success, never a rounded binary floating value.
    private static boolean sameChoice(byte[] bytes, int expected) throws IOException {
        try (var p = JSON.getFactory().createParser(bytes)) {
            while (p.nextToken() != null) {
                if (!p.currentToken().isNumeric() || !"choice".equals(p.currentName())) continue;
                String raw = p.getText();
                if (raw.matches("-?0(?:[.]0+)?(?:[eE][+-]?[0-9]+)?")) return expected == 0;
                if (expected != 1 || !storableNumber(raw)) return false;
                return new BigDecimal(raw).compareTo(BigDecimal.ONE) == 0;
            }
            return false;
        }
    }

    private static boolean pollResult(JsonNode result, byte[] requestBytes, JsonNode event) throws IOException {
        var request = object(requestBytes);
        var call = request.path("call");
        var args = request.path("args");
        if (!exact(request, "call", "args") || !args.isObject()
                || !exact(call, "apiVersion", "type", "pluginId", "version", "action", "conversationId", "requestId")
                || !"1.1".equals(call.get("apiVersion").textValue()) || !"action".equals(call.get("type").textValue()))
            return false;
        boolean rejected = "rejected".equals(result.path("type").textValue());
        String reason = result.path("reason").asText("");
        if (rejected && reason.equals("denied")) return true;
        for (String key : List.of("pluginId", "version", "conversationId"))
            if (!event.get(key).equals(call.get(key))) return false;
        if (!event.get("eventId").equals(call.get("requestId"))) return false;
        boolean committed = "action.committed".equals(result.path("type").textValue())
                && event.get("eventId").equals(result.path("requestId"));
        if ("poll.vote".equals(event.get("event").textValue())) {
            if (!"record_vote".equals(call.get("action").textValue())
                    || !exact(args, "messageId", "choice")) return false;
            if (rejected && reason.equals("conflict")) return true;
            var ballot = event.get("payload");
            if (!ballot.get("messageId").equals(args.get("messageId"))
                    || !sameChoice(requestBytes, ballot.get("choice").intValue())) return false;
            return committed && exact(result, "type", "requestId") || rejected && reason.equals("limit");
        }
        var options = args.path("options");
        if (!"send_plugin_message".equals(call.get("action").textValue())
                || !exact(args, "question", "options", "fallbackText")
                || !scalarText(args.get("question"), 1, 256) || !scalarText(args.get("fallbackText"), 1, 4096)
                || !options.isArray() || options.size() != 2 || options.get(0).equals(options.get(1))
                || !scalarText(options.get(0), 1, 128) || !scalarText(options.get(1), 1, 128)) return false;
        for (var item : List.of(args.get("question"), args.get("fallbackText"), options.get(0), options.get(1)))
            if (item.textValue().indexOf(0) >= 0) return rejected && reason.equals("invalid");
        return rejected && reason.equals("conflict")
                || committed && exact(result, "type", "requestId", "messageId", "seq")
                    && id(result, "messageId") && positive(result.get("seq"));
    }

    static boolean validResult(
            JsonNode result, byte[] requestBytes, JsonNode event, boolean violation, boolean poll)
            throws IOException {
        String kind = result.path("type").asText("");
        boolean limit =
                kind.equals("rejected") && "limit".equals(result.path("reason").textValue());
        if (violation != limit) return false;
        boolean rejected = kind.equals("rejected");
        if (rejected && !exact(result, "type", "reason")) return false;
        if (poll) return pollResult(result, requestBytes, event);
        var parsed = replyRequest(requestBytes);
        if (parsed == null) return false;
        var request = parsed.fields();
        boolean action = request.has("call");
        var call = action ? request.path("call") : request;
        if (!"1.0".equals(call.path("apiVersion").textValue())
                || !id(call, "pluginId") || !id(call, "conversationId")
                || !scalarText(call.path("version"), 1, MAILBOX)
                || !(action ? "action" : "query").equals(call.path("type").textValue()))
            return false;
        String operation = call.path(action ? "action" : "query").asText("");
        var pageSize = call.path("pageSize");
        if (action) {
            if (!exact(request, "call", "args") || call.size() != 7 || !id(call, "requestId")
                    || !Set.of("send_message", "plugin_state", "ui").contains(operation)
                    || (operation.equals("plugin_state") && !Set.of("put", "delete").contains(parsed.op())))
                return false;
        } else if (call.size() != 8 || !scalarText(call.path("pageToken"), 0, MAILBOX)
                || !pageSize.canConvertToExactIntegral() || !pageSize.canConvertToInt()
                || pageSize.intValue() < 1 || pageSize.intValue() > 100
                || !Set.of("conversation", "friendship", "members", "messages").contains(operation))
            return false;
        String reason = result.path("reason").asText("");
        if (rejected && reason.equals("denied")) return true;
        for (String key : List.of("pluginId", "version", "conversationId"))
            if (!event.get(key).equals(call.path(key))) return false;
        if (action && !parsed.storable()) return rejected && reason.equals("invalid");
        if (rejected) {
            return switch (reason) {
                case "invalid" -> !action && !call.path("pageToken").asText("").isEmpty();
                case "conflict" -> action;
                case "limit" -> !action || (operation.equals("plugin_state") && parsed.op().equals("put"));
                case "unavailable_slot" -> action && operation.equals("ui");
                default -> false;
            };
        }
        if (action) {
            if (!kind.equals("action.committed")
                    || !id(result, "requestId")
                    || !result.get("requestId").equals(call.path("requestId"))) return false;
            return switch (operation) {
                case "send_message" ->
                        exact(result, "type", "requestId", "messageId", "seq")
                                && id(result, "messageId")
                                && positive(result.path("seq"));
                case "plugin_state", "ui" -> exact(result, "type", "requestId");
                default -> false;
            };
        }
        String query = operation;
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
                || !scalarText(result.get("requestPageToken"), 0, MAILBOX)
                || !result.get("requestPageToken").equals(request.path("pageToken"))
                || !result.get("items").isArray()
                || result.get("items").size() > request.path("pageSize").intValue()
                || !result.get("sideEffects").isIntegralNumber()
                || result.get("sideEffects").bigIntegerValue().signum() != 0
                || !result.get("hasMore").isBoolean()
                || !scalarText(result.get("nextPageToken"), 0, MAILBOX)) return false;
        for (String key : List.of("apiVersion", "pluginId", "version", "query", "conversationId"))
            if (!result.get(key).equals(request.path(key))) return false;
        boolean more = result.get("hasMore").booleanValue();
        String next = result.get("nextPageToken").textValue();
        if (more
                ? next.isEmpty()
                        || next.equals(request.path("pageToken").textValue())
                        || result.get("items").isEmpty()
                : !next.isEmpty()) return false;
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
                        case "friendship" ->
                                exact(item, "peerUserId")
                                        && id(item, "peerUserId")
                                        && !event.get("actorId")
                                                .textValue()
                                                .equalsIgnoreCase(
                                                        item.get("peerUserId").textValue());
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
            if (claim.status != 200)
                throw new IOException("Core refused worker claim: " + claim.status);
            var data = object(claim.bytes);
            boolean preflight = data.has("preflight");
            boolean poll = data.has("pollEvent");
            String field = preflight ? "preflight" : poll ? "pollEvent" : "event";
            var binding = data.get(field);
            if (!exact(data, "module", field)
                    || !data.path("module").isTextual()
                    || !(preflight ? validPreflight(binding) : validEvent(binding, poll)))
                throw new IOException("Malformed claimed invocation");
            var module = Base64.getDecoder().decode(data.required("module").textValue());
            var eventBytes = preflight ? new byte[0] : JSON.writeValueAsBytes(binding);
            if (module.length == 0 || module.length > MODULE_LIMIT || eventBytes.length > MAILBOX)
                throw new IOException("Invalid claimed module or event");
            String instance =
                    binding.required("conversationId").textValue()
                            + "/"
                            + binding.required("pluginId").textValue();
            if (!active.add(instance)) return ResponseEntity.status(429).build();
            key = instance;
            safe = false;
            long deadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(8);
            var exchange = slot.begin(() -> {
                String outcome = exchange(slot, token, module, eventBytes, preflight ? null : binding, poll, deadline);
                checkDeadline(deadline);
                return outcome;
            });
            try {
                String outcome = exchange.get(deadline - System.nanoTime(), TimeUnit.NANOSECONDS);
                safe = true;
                return ResponseEntity.ok(Map.of("outcome", outcome));
            } catch (ExecutionException failed) {
                if (failed.getCause() instanceof Error error) throw error;
                throw (Exception) failed.getCause();
            }
        } catch (Throwable failure) {
            if (!safe) {
                String instance = key;
                slot.terminate().await(failure, () -> {
                    slot.reset();
                    active.remove(instance);
                    idle.add(slot);
                });
            }
            if (failure instanceof InterruptedException) Thread.currentThread().interrupt();
            throw failure;
        } finally {
            if (safe) {
                if (key != null) active.remove(key);
                idle.add(slot);
            }
        }
    }

    private static void checkDeadline(long deadline) throws TimeoutException {
        if (System.nanoTime() - deadline >= 0)
            throw new TimeoutException("Worker exchange exceeded supervision deadline");
    }

    private String exchange(
            Slot slot, String token, byte[] module, byte[] eventBytes, JsonNode event, boolean poll, long deadline)
            throws IOException, TimeoutException {
        checkDeadline(deadline);
        slot.write('M', module);
        int ready = slot.tag();
        slot.payload(0, 0);
        if (ready == 'I') return "incompatible";
        if (ready != 'R') throw new IOException("Unexpected compilation response");
        checkDeadline(deadline);
        // A validated preflight has no event and never receives bridge access.
        slot.write(event == null ? 'H' : 'E', eventBytes);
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
            if (event == null) throw new IOException("Unexpected bridge request during Wasm preflight");
            byte[] request = slot.payload(1, MAILBOX);
            checkDeadline(deadline);
            Reply result = post("/__wasm/call", token, request, MAILBOX);
            if (result.status == 400) {
                slot.write('B', new byte[0]);
                continue;
            }
            if (result.status != 200)
                throw new IOException("Core could not confirm bridge outcome: " + result.status);
            JsonNode response = object(result.bytes);
            if (!validResult(response, request, event, result.violation, poll))
                throw new IOException("Invalid bridge response");
            slot.write(result.violation ? 'L' : 'A', result.bytes);
        }
    }

    @Override
    public void close() throws IOException {
        try (Slot second = slots.get(1); Slot first = slots.get(0)) {
            // Close both slots even if terminating the first child fails.
        }
    }
}
