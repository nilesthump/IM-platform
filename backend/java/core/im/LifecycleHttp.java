package im.platform.core.im;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ArrayNode;
import im.platform.core.registry.Registry;
import im.platform.shared.authsupport.ApiFailure;
import jakarta.servlet.http.HttpServletRequest;
import org.slf4j.LoggerFactory;
import org.springframework.http.ResponseEntity;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.support.TransactionTemplate;

import java.io.IOException;
import java.util.*;
import java.util.function.Supplier;

public final class LifecycleHttp {
    private LifecycleHttp() {}

    // Accept the wire vocabulary here. Lifecycle checks the signed subset for this version.
    private static final Set<String> PERMISSIONS = Set.of(
            "event.message.created", "event.member.joined", "event.plugin.lifecycle",
            "event.poll.vote", "action.send_plugin_message", "action.record_vote",
            "query.conversation", "query.members", "query.messages", "query.friendship",
            "action.send_message", "action.plugin_state", "action.ui", "ui.page", "ui.modal",
            "ui.panel", "ui.menu", "ui.form", "ui.toolbar", "ui.message_renderer", Presentation.PERMISSION);

    record Target(String version, String hash, String purpose, List<String> permissions) {}

    record Command(UUID id, String plugin, String operation, long expected, Target target,
                   boolean retained, Long presentation, JsonNode input) {
        long revision() { return expected + 1; }
        boolean switching() { return operation.equals("UPGRADE") || operation.equals("ROLLBACK"); }
    }

    static final class Conflict extends RuntimeException {
        final String field, reason;
        Conflict(String field, String reason) {
            super(field + " " + reason);
            this.field = field;
            this.reason = reason;
        }
    }

    static final class Unconfirmed extends RuntimeException {
        Unconfirmed(Throwable cause) { super(cause); }
    }

    private static long revision(JsonNode node) {
        if (!node.isIntegralNumber() || !node.canConvertToLong()
                || node.longValue() < 0 || node.longValue() > Presentation.MAX_REVISION) throw Groups.invalid();
        return node.longValue();
    }

    private static Target target(JsonNode node) {
        String version = node.path("version").textValue();
        String hash = node.path("packageHash").textValue();
        String purpose = node.path("purpose").asText("");
        if (node.size() != 4 || !Presentation.validVersion(version)
                || hash == null || !hash.matches("[0-9a-f]{64}")
                || !Set.of("PREVIEW", "TEST", "PUBLIC").contains(purpose)
                || !(node.get("permissions") instanceof ArrayNode list) || list.size() > 24)
            throw Groups.invalid();
        var permissions = new TreeSet<String>();
        for (var item : list) {
            if (!item.isTextual() || !PERMISSIONS.contains(item.textValue()) || !permissions.add(item.textValue()))
                throw Groups.invalid();
        }
        list.removeAll();
        permissions.forEach(list::add);
        return new Target(version, hash, purpose, List.copyOf(permissions));
    }

    static Command parse(JsonNode body) {
        String id = body.path("requestId").textValue(), plugin = body.path("pluginId").textValue();
        String op = body.path("operation").asText("");
        if (!Groups.validId(id) || !Groups.validId(plugin)) throw Groups.invalid();
        long expected = revision(body.path("expectedRevision"));
        Long presentation = null;
        Target target = null;
        switch (op) {
            case "DISABLE", "UNINSTALL" -> {
                if (body.size() != 4) throw Groups.invalid();
            }
            case "ENABLE", "INSTALL", "UPGRADE", "ROLLBACK" -> {
                if (body.size() != (op.equals("ENABLE") ? 5 : 6)) throw Groups.invalid();
                if (op.equals("INSTALL") && !body.path("confirmRetained").isBoolean()) throw Groups.invalid();
                if (op.equals("UPGRADE") || op.equals("ROLLBACK")) {
                    var selection = body.path("expectedPresentationRevision");
                    if (!selection.isNull()) presentation = revision(selection);
                }
                target = target(body.path("target"));
            }
            default -> throw Groups.invalid();
        }
        return new Command(UUID.fromString(id), plugin, op, expected, target,
                body.path("confirmRetained").booleanValue(), presentation, body);
    }

    public static ResponseEntity<?> handle(HttpServletRequest request, Supplier<Registry.Caller> authenticate,
            JdbcTemplate db, TransactionTemplate tx, Registry registry, WasmDispatch wasm) throws IOException {
        var path = request.getRequestURI().split("/");
        boolean post = request.getMethod().equals("POST");
        var command = post ? parse(Presentation.read(request, null).body()) : null;
        var requestId = post ? command.id() : UUID.fromString(Presentation.query(request));
        if (!Groups.validId(path[3]) || (!post && !Groups.validId(path[5]))
                || request.getHeaders("Cookie").hasMoreElements()
                || Collections.list(request.getHeaders("Authorization")).size() > 1) throw Groups.invalid();
        var caller = authenticate.get();
        var lifecycle = new Lifecycle(db, tx, registry, wasm, UUID.fromString(path[3]), caller.actor(), caller.check());
        try {
            var result = post ? lifecycle.submit(command)
                    : lifecycle.lookup(requestId, path[4].equals("plugin-operations"), path[5]);
            return ResponseEntity.ok().header("Cache-Control", "no-store").body(result);
        } catch (Conflict conflict) {
            var violation = Map.of("field", conflict.field, "reason", conflict.reason);
            return ResponseEntity.status(409).header("Cache-Control", "no-store").body(
                    Map.of("requestId", requestId, "error", Map.of("code", "LIFECYCLE_CONFLICT",
                            "message", "Plugin operation conflicts.", "violations", List.of(violation))));
        } catch (Unconfirmed unknown) {
            LoggerFactory.getLogger(LifecycleHttp.class).error("Unconfirmed plugin operation {}", requestId, unknown);
            throw new ApiFailure(503, "LIFECYCLE_UNCONFIRMED", "Check the original operation.");
        }
    }
}
