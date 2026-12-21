package im.platform.core.im;

import com.fasterxml.jackson.databind.JsonNode;
import im.platform.core.registry.Registry;
import im.platform.shared.authsupport.ApiFailure;
import jakarta.servlet.http.HttpServletRequest;
import org.slf4j.LoggerFactory;
import org.springframework.http.ResponseEntity;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.TransactionSystemException;
import org.springframework.transaction.support.TransactionTemplate;

import java.io.IOException;
import java.util.*;
import java.util.function.Supplier;

public final class PollHttp {
    private PollHttp() {}

    static long revision(JsonNode revision) {
        if (!revision.isIntegralNumber() || !revision.canConvertToLong() || revision.longValue() < 1
                || revision.longValue() > Presentation.MAX_REVISION) throw Groups.invalid();
        return revision.longValue();
    }

    public static ResponseEntity<?> handle(HttpServletRequest request, Supplier<Registry.Caller> authenticate,
            JdbcTemplate db, TransactionTemplate tx, Registry registry) throws IOException {
        var path = request.getRequestURI().split("/");
        boolean vote = request.getMethod().equals("POST");
        var body = vote ? Presentation.read(request, null, 4096).body() : null;
        String id = vote ? body.path("requestId").textValue() : Presentation.query(request);
        if (!Groups.validId(id) || !Groups.validId(path[3]) || !Groups.validId(path[5])
                || request.getHeader("Cookie") != null || Collections.list(request.getHeaders("Authorization")).size() > 1
                || vote && (!WasmBridge.fields(body, "requestId", "choice")
                    || !WasmBridge.validChoice(body.get("choice")))) throw Groups.invalid();
        var caller = authenticate.get();
        UUID group = UUID.fromString(path[3]), message = UUID.fromString(path[5]), requestId = UUID.fromString(id);
        Object response;
        try {
            response = tx.execute(status -> {
                // As in Messages.send, lock the actor before the Session for the audit FK.
                if (vote) db.queryForObject("SELECT user_id FROM users WHERE user_id=? FOR KEY SHARE",
                        UUID.class, caller.actor());
                caller.check().run();
                Object result;
                if (vote) {
                    result = accept(db, registry, caller.actor(), group, message, requestId, body.get("choice").intValue());
                } else {
                    var poll = Poll.current(db, registry, caller.actor(), group, message, false);
                    registry.verifiedPackage(poll.access().artifact(), requestId, poll.plugin(), poll.version());
                    result = poll.projection(db, caller.actor(), requestId);
                }
                caller.check().run();
                return result;
            });
        } catch (TransactionSystemException failure) {
            if (!vote || !Lifecycle.uncertainCommit(failure)) throw failure;
            LoggerFactory.getLogger(PollHttp.class).error("Unconfirmed vote {}", requestId, failure);
            throw new ApiFailure(503, "POLL_UNCONFIRMED", "Retry the original vote.");
        }
        // Return an authenticated refusal only after committing its audit.
        if (response instanceof ApiFailure rejected) throw rejected;
        return ResponseEntity.ok().header("Cache-Control", "no-store").body(response);
    }

    private static Object accept(JdbcTemplate db, Registry registry, UUID actor, UUID group,
                                 UUID message, UUID request, int choice) {
        String outcome;
        Object reply;
        try {
            var poll = Poll.current(db, registry, actor, group, message, true);
            registry.verifiedPackage(poll.access().artifact(), request, poll.plugin(), poll.version());
            outcome = poll.accept(db, actor, request, choice);
            reply = outcome.equals("conflict")
                    ? new ApiFailure(409, "POLL_CONFLICT", "Vote conflicts with an earlier request.")
                    : Map.of("requestId", request, "conversationId", group, "messageId", message, "status", "ACCEPTED");
        } catch (ApiFailure denied) {
            if (!"AUTHORIZATION_DENIED".equals(denied.code) && !"REGISTRY_CONTENT_DAMAGED".equals(denied.code))
                throw denied;
            outcome = "denied";
            reply = denied;
        }
        db.update("""
                INSERT INTO poll_vote_attempts(actor_id,conversation_id,message_id,request_id,outcome)
                VALUES(?,?,?,?,?)
                """, actor, group, message, request, outcome);
        return reply;
    }
}
