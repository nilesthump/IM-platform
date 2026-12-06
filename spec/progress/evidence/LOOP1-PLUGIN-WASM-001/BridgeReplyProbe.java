import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.lang.reflect.Method;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.io.*;
import java.util.concurrent.*;

/** Standalone replay of the compiled Java supervisor against the frozen mailbox fixtures. */
class BridgeReplyProbe {
    static Method validator;
    static int checked;

    static void check(String label, JsonNode result, JsonNode request, JsonNode event,
                      boolean flag, boolean expected) throws Exception {
        checkRaw(label, result, request.toString(), event, flag, expected);
    }

    static void checkRaw(String label, JsonNode result, String request, JsonNode event,
                         boolean flag, boolean expected) throws Exception {
        if (!validator.invoke(null, result, request.getBytes(StandardCharsets.UTF_8), event, flag).equals(expected))
            throw new AssertionError(label);
        checked++;
    }

    public static void main(String[] args) throws Exception {
        var json = new ObjectMapper();
        var fixture = json.readTree(Path.of(args[0]).toFile());
        validator = Class.forName("im.platform.pluginhost.WasmWorker").getDeclaredMethod(
                "validResult", JsonNode.class, byte[].class, JsonNode.class, boolean.class);
        validator.setAccessible(true);
        var denied = json.createObjectNode().put("type", "rejected").put("reason", "denied");
        var limit = denied.deepCopy().put("reason", "limit");
        for (var exchange : fixture.get("exchanges")) {
            ObjectNode event = fixture.get("events").get(exchange.path("sourceEvent").asInt(0)).deepCopy();
            ObjectNode result = exchange.get("result").deepCopy();
            ObjectNode request = exchange.get("request").deepCopy();
            check("frozen exchange", result, request, event, result.equals(limit), true);
            if (result.path("type").asText().equals("rejected")) continue;
            check("success with limit flag", result, request, event, true, false);
            String action = request.path("call").path("action").asText("");
            check("operation conflict", denied.deepCopy().put("reason", "conflict"), request, event,
                    false, !action.isEmpty());
            check("operation unavailable_slot", denied.deepCopy().put("reason", "unavailable_slot"),
                    request, event, false, action.equals("ui"));
            check("operation limit", limit, request, event, true, action.isEmpty()
                    || (action.equals("plugin_state") && "put".equals(request.path("args").path("op").textValue())));
            for (String key : new String[]{"pluginId", "conversationId", "version"}) {
                var other = event.deepCopy().set(key, event.get("actorId"));
                check(key, result, request, other, false, false);
                check("valid denial", denied, request, other, false, true);
                for (String reason : new String[]{"invalid", "limit", "conflict", "unavailable_slot"})
                    check("cross-binding " + reason, denied.deepCopy().put("reason", reason),
                            request, other, reason.equals("limit"), false);
            }
            if (request.has("call")) {
                var call = (ObjectNode) request.get("call");
                check("unknown action", result, request.deepCopy().set("call",
                        call.deepCopy().put("action", "other")), event, false, false);
                check("wrong request ID", result.deepCopy().set("requestId",
                        event.get("actorId")), request, event, false, false);
                check("wrong call type", result, request.deepCopy().set("call",
                        call.deepCopy().put("type", "query")), event, false, false);
            } else {
                check("wrong call type", result, request.deepCopy().put("type", "action"), event, false, false);
                var unknown = result.deepCopy().put("query", "other").put("hasMore", false).put("nextPageToken", "");
                unknown.putArray("items");
                check("unknown empty page", unknown, request.deepCopy().put("query", "other"), event, false, false);
                check("wrong token type", result.deepCopy().put("requestPageToken", 1),
                        request.deepCopy().put("pageToken", 1), event, false, false);
                if ("friendship".equals(result.get("query").textValue())) {
                    var self = result.deepCopy();
                    self.putArray("items").addObject().set("peerUserId", event.get("actorId"));
                    check("self friendship", self, request, event, false, false);
                }
            }
        }
        var event = fixture.get("events").get(0);
        var query = fixture.get("exchanges").get(0).get("request");
        check("limit", limit, query, event, true, true);
        check("unmarked limit", limit, query, event, false, false);
        check("denied", denied, query, event, false, true);
        check("marked denial", denied, query, event, true, false);
        var invalid = denied.deepCopy().put("reason", "invalid");
        check("eligible first page", invalid, ((ObjectNode)query).deepCopy().put("pageToken", ""), event, false, false);
        check("invalid continuation", invalid, ((ObjectNode)query).deepCopy().put("pageToken", "unknown"), event, false, true);
        var storage = json.readTree(Path.of(args[0]).resolveSibling("action-storage.json").toFile());
        for (var input : storage.get("inputs")) {
            var exchange = fixture.get("exchanges").get(input.path("action").asText().equals("send_message") ? 1 : 2);
            String request = "{\"call\":" + exchange.get("request").get("call") + ",\"args\":" + input.get("argsJson").asText() + "}";
            boolean storable = !input.has("sqlState") || input.has("storageAs");
            checkRaw("committed " + request, exchange.get("result"), request, event, false, storable);
            for (String reason : new String[]{"invalid", "denied", "limit", "conflict", "unavailable_slot", "unknown"}) {
                boolean put = input.path("action").asText().equals("plugin_state")
                        && input.get("argsJson").asText().contains("\"op\":\"put\"");
                boolean valid = reason.equals("denied") || (reason.equals("invalid") && !storable)
                        || (storable && (reason.equals("conflict") || (reason.equals("limit") && put)));
                var reply = denied.deepCopy().put("reason", reason);
                checkRaw(reason + " " + request, reply, request, event, reason.equals("limit"), valid);
                checkRaw("incorrect marker", reply, request, event, !reason.equals("limit"), false);
            }
        }
        var exchange = fixture.get("exchanges").get(2);
        var call = exchange.get("request").get("call");
        var parse = Class.forName("im.platform.core.im.WasmBridge").getDeclaredMethod("parse", byte[].class);
        parse.setAccessible(true);
        var storable = parse.getReturnType().getDeclaredMethod("storable");
        storable.setAccessible(true);
        for (String value : new String[]{"true", "\"a\\u0000b\""}) {
            boolean valid = value.equals("true");
            String request = "{\"call\":" + call + ",\"args\":{\"op\":\"put\",\"key\":\"x\",\"value\":{\""
                    + "x".repeat(50001) + "\":" + value + "}}}";
            byte[] bytes = request.getBytes(StandardCharsets.UTF_8);
            if (bytes.length > 65536) throw new AssertionError("oversized probe fixture");
            var parsed = parse.invoke(null, (Object) bytes);
            if (parsed == null || !storable.invoke(parsed).equals(valid))
                throw new AssertionError("long member name at Core");
            checkRaw("long member at Host", exchange.get("result"), request, event, false, valid);
            checkRaw("long member denial", denied, request, event, false, true);
        }
        System.out.println("PASS Java supervisor: " + checked + " bridge result checks");
        verifyCleanup(event);
    }

    static java.lang.reflect.Field field(Object target, String name) throws Exception {
        var f = target.getClass().getDeclaredField(name);
        f.setAccessible(true);
        return f;
    }

    static class Child extends Process {
        final CountDownLatch signalled = new CountDownLatch(1);
        final CountDownLatch signalReturns = new CountDownLatch(1);
        final CountDownLatch exited = new CountDownLatch(1);
        RuntimeException signalFailure;

        public OutputStream getOutputStream() { throw new AssertionError(); }
        public InputStream getInputStream() { throw new AssertionError(); }
        public InputStream getErrorStream() { throw new AssertionError(); }
        public int exitValue() { throw new AssertionError(); }
        public void destroy() { throw new AssertionError(); }
        public Process destroyForcibly() {
            signalled.countDown();
            try {
                signalReturns.await();
            } catch (InterruptedException unexpected) {
                throw new AssertionError(unexpected);
            }
            if (signalFailure != null) throw signalFailure;
            return this;
        }
        public int waitFor() throws InterruptedException { exited.await(); return 0; }
    }

    static org.springframework.http.ResponseEntity<?> run(Object host, String token) throws Exception {
        var body = new ByteArrayInputStream(("{\"token\":\"" + token + "\"}").getBytes(StandardCharsets.UTF_8));
        var input = new jakarta.servlet.ServletInputStream() {
            public int read() { return body.read(); }
            public boolean isFinished() { return body.available() == 0; }
            public boolean isReady() { return true; }
            public void setReadListener(jakarta.servlet.ReadListener listener) { throw new AssertionError(); }
        };
        var type = jakarta.servlet.http.HttpServletRequest.class;
        var req = java.lang.reflect.Proxy.newProxyInstance(type.getClassLoader(), new Class<?>[]{type},
                (proxy, method, args) -> {
                    if (method.getName().equals("getInputStream")) return input;
                    throw new AssertionError(method);
                });
        var run = host.getClass().getDeclaredMethod("run", type);
        run.setAccessible(true);
        try {
            return (org.springframework.http.ResponseEntity<?>)run.invoke(host, req);
        } catch (java.lang.reflect.InvocationTargetException failed) {
            if (failed.getCause() instanceof Error error) throw error;
            throw (Exception)failed.getCause();
        }
    }

    static AutoCloseable newHost() throws Exception {
        var ctor = Class.forName("im.platform.pluginhost.WasmWorker").getDeclaredConstructor();
        ctor.setAccessible(true);
        return (AutoCloseable)ctor.newInstance();
    }

    static void verifyCleanup(JsonNode event) throws Exception {
        var server = com.sun.net.httpserver.HttpServer.create(new java.net.InetSocketAddress("127.0.0.1", 0), 0);
        String token = java.util.UUID.randomUUID().toString();
        server.createContext("/__wasm/claim", http -> {
            var selected = (ObjectNode)event.deepCopy();
            if (!("Bearer " + token).equals(http.getRequestHeaders().getFirst("Authorization")))
                selected.put("pluginId", "00000000-0000-4000-8000-000000000011");
            var json = new ObjectMapper().createObjectNode().put("module", "AA==");
            json.set("event", selected);
            byte[] claim = json.toString().getBytes(StandardCharsets.UTF_8);
            http.sendResponseHeaders(200, claim.length);
            try (var stream = http.getResponseBody()) { stream.write(claim); }
        });
        server.start();
        var caller = Executors.newSingleThreadExecutor();
        var slow = new Child();
        slow.signalFailure = new IllegalStateException("signal failure");
        var healthy = new Child();
        healthy.signalReturns.countDown();
        healthy.exited.countDown();
        var finishRead = new CountDownLatch(1);
        var startedRead = new CountDownLatch(1);
        var readError = new IOException("late exchange failure");
        try (var host = newHost()) {
            field(host, "core").set(host, java.net.URI.create("http://127.0.0.1:" + server.getAddress().getPort()));
            var slots = (java.util.List<?>)field(host, "slots").get(host);
            var idle = (java.util.Queue<?>)field(host, "idle").get(host);
            var active = (java.util.Set<?>)field(host, "active").get(host);
            for (var slot : slots) field(slot, "out").set(slot, new DataOutputStream(OutputStream.nullOutputStream()));
            field(slots.get(0), "process").set(slots.get(0), slow);
            field(slots.get(0), "in").set(slots.get(0), new DataInputStream(new InputStream() {
                public int read() throws IOException {
                    startedRead.countDown();
                    try { finishRead.await(); } catch (InterruptedException e) { throw new AssertionError(e); }
                    throw readError;
                }
            }));
            field(slots.get(1), "process").set(slots.get(1), healthy);
            field(slots.get(1), "in").set(slots.get(1), new DataInputStream(
                    new ByteArrayInputStream(new byte[]{'R', 0, 0, 0, 0, 'S', 0, 0, 0, 0})));
            var pending = caller.submit(() -> run(host, token));
            if (!startedRead.await(4, TimeUnit.SECONDS)) throw new AssertionError("exchange never started");
            if (run(host, token).getStatusCode().value() != 429) throw new AssertionError("duplicate instance admitted");
            var other = run(host, java.util.UUID.randomUUID().toString());
            if (!java.util.Map.of("outcome", "success").equals(other.getBody())) throw new AssertionError(other);
            if (!slow.signalled.await(10, TimeUnit.SECONDS)) throw new AssertionError("deadline never signalled");
            Throwable primary;
            try {
                pending.get(4, TimeUnit.SECONDS);
                throw new AssertionError("unconfirmed child returned success");
            } catch (ExecutionException failed) {
                primary = failed.getCause();
                if (!(primary instanceof TimeoutException) || primary.getSuppressed().length != 1
                        || !(primary.getSuppressed()[0].getCause() instanceof TimeoutException))
                    throw new AssertionError("missing exchange deadline or cleanup timeout", primary);
            }
            slow.exited.countDown();
            slow.signalReturns.countDown();
            long end = System.nanoTime() + TimeUnit.SECONDS.toNanos(2);
            while (!java.util.Arrays.asList(primary.getSuppressed()).contains(slow.signalFailure)
                    && System.nanoTime() < end) Thread.sleep(5);
            if (!java.util.Arrays.asList(primary.getSuppressed()).contains(slow.signalFailure)
                    || run(host, token).getStatusCode().value() != 429 || idle.size() != 1)
                throw new AssertionError("signal failure or old exchange reservation lost", primary);
            finishRead.countDown();
            end = System.nanoTime() + TimeUnit.SECONDS.toNanos(2);
            while (idle.size() != 2 && System.nanoTime() < end) Thread.sleep(5);
            if (!active.isEmpty() || idle.size() != 2 || field(slots.get(0), "process").get(slots.get(0)) != null
                    || !java.util.Arrays.asList(primary.getSuppressed()).contains(readError))
                throw new AssertionError("late exchange failure or confirmed release missing", primary);

            // A trusted terminal frame racing an already-issued stop cannot win the deadline.
            var racing = new Child();
            var delayed = new PipedInputStream();
            try (var frames = new DataOutputStream(new PipedOutputStream(delayed))) {
                var next = idle.peek();
                field(next, "process").set(next, racing);
                field(next, "in").set(next, new DataInputStream(delayed));
                frames.writeByte('R');
                frames.writeInt(0);
                frames.flush();
                var late = caller.submit(() -> run(host, token));
                try {
                    if (!racing.signalled.await(10, TimeUnit.SECONDS))
                        throw new AssertionError("late-frame deadline never signalled");
                    frames.writeByte('S');
                    frames.writeInt(0);
                    frames.flush();
                    racing.signalReturns.countDown();
                    if (run(host, token).getStatusCode().value() != 429)
                        throw new AssertionError("late terminal released live child");
                    racing.exited.countDown();
                    try {
                        late.get(3, TimeUnit.SECONDS);
                        throw new AssertionError("late terminal accepted");
                    } catch (ExecutionException failed) {
                        if (!(failed.getCause() instanceof TimeoutException)) throw failed;
                    }
                    if (idle.size() != 2 || field(next, "process").get(next) != null)
                        throw new AssertionError("terminated child retained after late terminal");
                } finally {
                    racing.signalReturns.countDown();
                    racing.exited.countDown();
                }
            }
        } finally {
            slow.signalReturns.countDown();
            slow.exited.countDown();
            finishRead.countDown();
            caller.shutdownNow();
            server.stop(0);
        }

        var host = newHost();
        var slots = (java.util.List<?>)field(host, "slots").get(host);
        var first = new Child();
        var second = new Child();
        for (var child : java.util.List.of(first, second)) {
            child.signalFailure = new IllegalStateException("independent signal failure");
            child.signalReturns.countDown();
            child.exited.countDown();
        }
        field(slots.get(0), "process").set(slots.get(0), first);
        field(slots.get(1), "process").set(slots.get(1), second);
        field(slots.get(0), "started").set(slots.get(0), CompletableFuture.completedFuture(first));
        field(slots.get(1), "started").set(slots.get(1), CompletableFuture.completedFuture(second));
        try {
            host.close();
            throw new AssertionError("failed shutdown accepted");
        } catch (IOException failure) {
            var errors = failure.getSuppressed();
            if (errors.length != 2 || errors[0] != first.signalFailure
                    || errors[1].getSuppressed()[0] != second.signalFailure)
                throw new AssertionError("both child shutdown failures required", failure);
        }

        host = newHost();
        var waiting = new Child();
        slots = (java.util.List<?>)field(host, "slots").get(host);
        field(slots.get(0), "process").set(slots.get(0), waiting);
        field(slots.get(0), "started").set(slots.get(0), CompletableFuture.completedFuture(waiting));
        Thread.currentThread().interrupt();
        try {
            host.close();
            throw new AssertionError("interrupted shutdown accepted");
        } catch (IOException failure) {
            if (!Thread.interrupted() || !(failure.getSuppressed()[0] instanceof InterruptedException))
                throw new AssertionError("shutdown interruption lost", failure);
        } finally {
            waiting.signalReturns.countDown();
            waiting.exited.countDown();
        }
        System.out.println("PASS Java run: bounded deadline, independent slot, two late failures, confirmed release and shutdown");
    }
}
