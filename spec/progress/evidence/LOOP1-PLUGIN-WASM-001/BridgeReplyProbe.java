import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.lang.reflect.Method;
import java.nio.file.Path;

/** Standalone replay of the compiled Java supervisor against the frozen mailbox fixtures. */
class BridgeReplyProbe {
    static Method validator;
    static int checked;

    static void check(String label, JsonNode result, JsonNode request, JsonNode event,
                      boolean flag, boolean expected) throws Exception {
        if (!validator.invoke(null, result, request, event, flag).equals(expected))
            throw new AssertionError(label);
        checked++;
    }

    public static void main(String[] args) throws Exception {
        var json = new ObjectMapper();
        var fixture = json.readTree(Path.of(args[0]).toFile());
        validator = Class.forName("im.platform.pluginhost.WasmWorker").getDeclaredMethod(
                "validResult", JsonNode.class, JsonNode.class, JsonNode.class, boolean.class);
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
            for (String key : new String[]{"pluginId", "conversationId", "version"}) {
                var other = event.deepCopy().set(key, event.get("actorId"));
                check(key, result, request, other, false, false);
                check("valid denial", denied, request, other, false, true);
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
        check("limit", limit, null, event, true, true);
        check("unmarked limit", limit, null, event, false, false);
        check("denied", denied, null, event, false, true);
        check("marked denial", denied, null, event, true, false);
        System.out.println("PASS Java supervisor: " + checked + " bridge result checks");
    }
}
