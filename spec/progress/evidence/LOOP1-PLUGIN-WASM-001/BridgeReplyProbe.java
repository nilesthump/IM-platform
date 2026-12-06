import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.lang.reflect.Method;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.io.*;
import java.util.concurrent.TimeUnit;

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
        verifyCleanup();
    }

    static void verifyCleanup() throws Exception {
        var type = Class.forName("im.platform.pluginhost.WasmWorker$Slot");
        var create = type.getDeclaredConstructor();
        create.setAccessible(true);
        var process = type.getDeclaredField("process");
        process.setAccessible(true);
        var stop = type.getDeclaredMethod("stopAfterFailure", Throwable.class);
        stop.setAccessible(true);
        var hostType = Class.forName("im.platform.pluginhost.WasmWorker");
        var newHost = hostType.getDeclaredConstructor();
        newHost.setAccessible(true);
        var host = (AutoCloseable)newHost.newInstance();
        var slots = hostType.getDeclaredField("slots");
        slots.setAccessible(true);
        var children = (java.util.List<?>)slots.get(host);
        for (String outcome : new String[]{"exited", "still running", "interrupted"}) {
            var slot = create.newInstance();
            var child = new Process() {
                public OutputStream getOutputStream() { throw new AssertionError(); }
                public InputStream getInputStream() { throw new AssertionError(); }
                public InputStream getErrorStream() { throw new AssertionError(); }
                public int waitFor() { throw new AssertionError("unbounded wait"); }
                public int exitValue() { throw new AssertionError(); }
                public void destroy() { }
                public boolean waitFor(long time, TimeUnit unit) throws InterruptedException {
                    if (time <= 0 || unit.toSeconds(time) > 2) throw new AssertionError("unexpected deadline");
                    if (outcome.equals("interrupted")) throw new InterruptedException("cleanup interrupted");
                    return outcome.equals("exited");
                }
            };
            process.set(slot, child);
            if (outcome.equals("still running")) process.set(children.get(0), child);
            if (outcome.equals("interrupted")) process.set(children.get(1), child);
            var primary = new IOException("exchange failed");
            boolean confirmed = outcome.equals("exited");
            if (!stop.invoke(slot, primary).equals(confirmed) || (process.get(slot) == null) != confirmed
                    || primary.getSuppressed().length != (confirmed ? 0 : 1))
                throw new AssertionError("termination and both causes: " + outcome);
            if (Thread.interrupted() != outcome.equals("interrupted")) throw new AssertionError("interrupt lost");
            if (!confirmed && !(primary.getSuppressed()[0] instanceof IllegalStateException
                    || primary.getSuppressed()[0] instanceof InterruptedException))
                throw new AssertionError(primary);
        }
        try {
            host.close();
            throw new AssertionError("unconfirmed child accepted");
        } catch (IllegalStateException primary) {
            if (primary.getSuppressed().length != 1
                    || !(primary.getSuppressed()[0] instanceof InterruptedException))
                throw new AssertionError("second child shutdown failure missing", primary);
        }
        var watchdog = hostType.getDeclaredField("watchdog");
        watchdog.setAccessible(true);
        if (!((java.util.concurrent.ExecutorService)watchdog.get(host)).isShutdown())
            throw new AssertionError("watchdog left running after child cleanup failed");
        System.out.println("PASS Java failed-exchange cleanup: confirmed, unconfirmed, interrupted");
    }
}
