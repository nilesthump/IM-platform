package im.platform.pluginhost;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.node.ObjectNode;
import org.junit.jupiter.api.Test;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;

import static org.junit.jupiter.api.Assertions.*;

class PollWorkerTest {
    private static final ObjectMapper JSON = new ObjectMapper();

    private static JsonNode vectors() throws IOException {
        return JSON.readTree(Path.of("../../contracts/fixtures/group/poll.json").toFile());
    }

    @Test void claimAndGuestHaveSeparateAuthority() throws IOException {
        var v = vectors();
        var ballot = v.required("voteEvent");
        assertFalse(WasmWorker.validEvent(ballot, false));
        assertTrue(WasmWorker.validEvent(ballot, true));
        ((ObjectNode) ballot.required("payload")).put("choice", 2);
        assertFalse(WasmWorker.validEvent(ballot, true));
        var text = v.required("source");
        assertTrue(WasmWorker.validEvent(text, true));
        var request = JSON.writeValueAsBytes(v.required("create"));
        var result = (ObjectNode) v.required("created");
        assertTrue(WasmWorker.validResult(result, request, text, false, true));
        assertFalse(WasmWorker.validResult(result, request, text, false, false));
        result.remove("seq");
        assertFalse(WasmWorker.validResult(result, request, text, false, true));
    }

    @Test void receiptMustMatchOriginalInput() throws IOException {
        var v = vectors();
        String count = v.required("count").toString();
        var ballot = v.required("voteEvent");
        var result = (ObjectNode) v.required("counted");
        for (String choice : new String[]{"0", "1.000000000000000001", "10e-1"}) {
            var bytes = count.replace("\"choice\":1", "\"choice\":" + choice).getBytes(StandardCharsets.UTF_8);
            assertEquals(choice.equals("10e-1"), WasmWorker.validResult(result, bytes, ballot, false, true));
        }
        byte[] request = count.getBytes(StandardCharsets.UTF_8);
        var limit = JSON.createObjectNode().put("type", "rejected").put("reason", "limit");
        assertFalse(WasmWorker.validResult(limit, request, ballot, false, true));
        assertTrue(WasmWorker.validResult(limit, request, ballot, true, true));
        assertTrue(WasmWorker.validResult(result, request, ballot, false, true));
        result.put("requestId", v.required("vote").required("requestId").textValue());
        assertFalse(WasmWorker.validResult(result, request, ballot, false, true));
    }
}
