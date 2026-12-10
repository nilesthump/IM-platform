import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;
import java.nio.file.Path;

/** Replay the committed message fixture through the compiled Java Plugin Host. */
class EventTimestampProbe {
    public static void main(String[] args) throws Exception {
        var json = new ObjectMapper();
        var event = json.readTree(Path.of(args[0]).toFile()).path("events").get(0);
        var payload = (ObjectNode) event.get("payload");
        var check = Class.forName("im.platform.pluginhost.WasmWorker")
                .getDeclaredMethod("validEvent", JsonNode.class);
        check.setAccessible(true);
        for (var entry : json.readTree(Path.of(args[1]).toFile()).properties()) {
            String timestamp = entry.getKey();
            payload.put("createdAt", timestamp);
            boolean valid = (boolean) check.invoke(null, event);
            if (valid != entry.getValue().booleanValue() || !timestamp.equals(payload.get("createdAt").textValue()))
                throw new AssertionError(timestamp);
            System.out.printf("%s accepted=%s%n", timestamp, valid);
        }
    }
}
