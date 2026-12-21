package im.platform.core.im;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import im.platform.shared.authsupport.ApiFailure;
import org.junit.jupiter.api.Test;
import org.springframework.transaction.TransactionSystemException;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.sql.SQLException;

import static org.junit.jupiter.api.Assertions.*;

class PollTest {
    private static JsonNode vectors() throws IOException {
        return WasmBridge.JSON.readTree(Path.of("../../contracts/fixtures/group/poll.json").toFile());
    }

    @Test void trustedFormatSelectsOneMailbox() throws IOException {
        var fixture = vectors();
        var poll = fixture.required("create");
        assertNotNull(WasmBridge.parse(WasmBridge.bytes(poll), true));
        assertNull(WasmBridge.parse(WasmBridge.bytes(poll), false));
        var legacy = poll.deepCopy();
        ((ObjectNode) legacy.required("call")).put("action", "send_message").put("apiVersion", "1.0");
        ((ObjectNode) legacy).putObject("args").put("text", "legacy");
        assertNotNull(WasmBridge.parse(WasmBridge.bytes(legacy), false));
        assertNull(WasmBridge.parse(WasmBridge.bytes(legacy), true));
        assertNull(WasmBridge.parse(new byte[65537], true));
    }

    @Test void twoDistinctOptionsAndExactScalarBounds() throws IOException {
        var create = vectors().required("create");
        var args = (ObjectNode) create.required("args");
        var options = args.putArray("options").add("a").add("a");
        assertNull(WasmBridge.parse(WasmBridge.bytes(create), true));
        options.removeAll().add("a").add("🌍".repeat(128));
        args.put("question", "🌍".repeat(256)).put("fallbackText", "x".repeat(4096));
        assertTrue(WasmBridge.parse(WasmBridge.bytes(create), true).storable());
        args.put("fallbackText", "x".repeat(4097));
        assertNull(WasmBridge.parse(WasmBridge.bytes(create), true));
        args.put("fallbackText", "bad" + (char) 0);
        assertFalse(WasmBridge.parse(WasmBridge.bytes(create), true).storable());
        args.put("actorId", "untrusted");
        assertNull(WasmBridge.parse(WasmBridge.bytes(create), true));
    }

    @Test void neverRoundBallots() throws IOException {
        String count = vectors().required("count").toString();
        for (var n : new String[]{"1", "10e-1", "-0.0", "0e9999999999999999"}) {
            var raw = count.replace("\"choice\":1", "\"choice\":" + n);
            assertNotNull(WasmBridge.parse(raw.getBytes(StandardCharsets.UTF_8), true), n);
        }
        for (var n : new String[]{"true", "null", "-1", "2", "1e-9999999", "0.999999999999999999",
                "1.0000000000000000001", "1,\"choice\":0"}) {
            var raw = count.replace("\"choice\":1", "\"choice\":" + n);
            assertNull(WasmBridge.parse(raw.getBytes(StandardCharsets.UTF_8), true), n);
        }
    }

    @Test void onlyConnectionLossAtCommitIsUnconfirmed() {
        assertTrue(Lifecycle.uncertainCommit(new TransactionSystemException("commit", new SQLException("lost", "08007"))));
        assertFalse(Lifecycle.uncertainCommit(new TransactionSystemException("commit", new SQLException("audit", "P0001"))));
        var rollback = new TransactionSystemException("rollback", new SQLException("lost", "08006"));
        rollback.initApplicationException(new IllegalStateException("unrelated failure"));
        assertFalse(Lifecycle.uncertainCommit(rollback));
    }

    @Test void revisionRequiresPositiveExactInteger() throws IOException {
        var json = WasmBridge.JSON;
        assertEquals(1, PollHttp.revision(json.readTree("1")));
        assertEquals(Presentation.MAX_REVISION, PollHttp.revision(json.readTree("9007199254740991")));
        for (var n : new String[]{"0", "0.5", "9007199254740992", "null", "\"1\""})
            assertThrows(ApiFailure.class, () -> PollHttp.revision(json.readTree(n)));
    }
}
