package im.platform.core.im;

import im.platform.core.im.Lifecycle.State;
import im.platform.core.im.LifecycleHttp.*;
import im.platform.core.registry.Registry;
import im.platform.shared.authsupport.ApiFailure;
import org.slf4j.LoggerFactory;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.support.TransactionTemplate;

import java.io.IOException;
import java.io.UncheckedIOException;
import java.util.*;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.FutureTask;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public final class LifecycleRecovery {
    private final Lifecycle life;
    private final Command command;
    private final JdbcTemplate db;
    private final UUID group;
    private final String plugin;

    LifecycleRecovery(Lifecycle life, Command command) {
        this.life = life;
        this.command = command;
        db = life.db;
        group = life.group;
        plugin = command.plugin();
    }

    // Keep JSONB in PostgreSQL. This preserves JSON nulls, nested values and
    // full precision across profiles without rewriting a single private row.
    private static final String SNAPSHOT = """
            SELECT jsonb_build_object('version',i.active_version,'previous',i.previous_version,'grants',i.grants,
              'package',a.package_hash,'backend',a.backend_hash,'renderer',a.renderer_hash,
              'selection',(SELECT to_jsonb(p) FROM group_presentations p
                             WHERE p.conversation_id=i.conversation_id AND p.plugin_id=i.plugin_id),
              'kv',coalesce((SELECT jsonb_object_agg(k.key,jsonb_build_object('schema',k.schema_version,'value',k.value))
                             FROM plugin_kv k WHERE (k.conversation_id,k.plugin_id)=(i.conversation_id,i.plugin_id)),'{}'))
            FROM plugin_instances i JOIN plugin_artifacts a ON (a.plugin_id,a.version)=(i.plugin_id,i.active_version)
            WHERE i.conversation_id=? AND i.plugin_id=?
            """;

    private State current() {
        var s = life.state(plugin);
        if (!s.pending() || s.operation() != command.revision())
            throw new IllegalStateException("Plugin operation no longer pending");
        return s;
    }

    private boolean unchanged(State s) {
        if (s.snapshot()) {
            // An independently changed presentation belongs to its writer.
            // Selection is revalidated separately before switching.
            return db.queryForObject("SELECT snapshot-'selection'=(" + SNAPSHOT
                    + ")-'selection' FROM plugin_lifecycle WHERE conversation_id=? AND plugin_id=?",
                    Boolean.class, group, plugin, group, plugin);
        }
        if (!command.switching()) return true;
        // A failed drain has no snapshot. Require the original authorized
        // activation and prove that no subsequent snapshot was lost.
        return db.queryForObject("""
                SELECT NOT EXISTS (SELECT FROM plugin_operation_steps
                  WHERE conversation_id=? AND plugin_id=? AND revision=? AND progress='CHECKING')
                AND EXISTS (
                  SELECT FROM plugin_instances i JOIN plugin_artifacts a
                    ON (a.plugin_id,a.version)=(i.plugin_id,i.active_version)
                  CROSS JOIN (SELECT command->'target' AS t FROM plugin_operations p
                    JOIN plugin_operation_steps j USING(conversation_id,plugin_id,revision)
                    WHERE p.conversation_id=? AND p.plugin_id=? AND p.revision<?
                      AND j.progress='SUCCEEDED' AND jsonb_exists(p.command,'target')
                    ORDER BY p.revision DESC LIMIT 1) prior
                  WHERE i.conversation_id=? AND i.plugin_id=? AND i.active_version=t->>'version'
                    AND a.package_hash=t->>'packageHash' AND i.grants->'purpose'=t->'purpose'
                    AND i.grants->'permissions'=t->'permissions')
                """, Boolean.class, group, plugin, s.operation(), group, plugin, s.operation(), group, plugin);
    }

    private boolean drain(long start) {
        long deadline = start + TimeUnit.SECONDS.toNanos(5);
        if (deadline - System.nanoTime() <= 0) return false;
        // JDBC query timeouts exclude connection setup and round to seconds.
        // Bound the whole read-only poll, including connect and socket reads.
        // Interrupting the virtual thread also closes blocked JDK sockets.
        var poll = new FutureTask<>(() -> pollIdle(deadline));
        Thread.startVirtualThread(poll);
        try {
            return poll.get(deadline - System.nanoTime(), TimeUnit.NANOSECONDS)
                    && deadline - System.nanoTime() > 0;
        } catch (TimeoutException expired) {
            return false;
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException("Interrupted while draining plugin", interrupted);
        } catch (ExecutionException failed) {
            if (failed.getCause() instanceof RuntimeException failure) throw failure;
            if (failed.getCause() instanceof Error error) throw error;
            throw new IllegalStateException("Plugin drain failed", failed.getCause());
        } finally {
            poll.cancel(true);
        }
    }

    private boolean pollIdle(long deadline) throws InterruptedException {
        while (deadline - System.nanoTime() > 0) {
            var idle = db.queryForObject("""
                    SELECT claim_event IS NULL FROM plugin_lifecycle
                    WHERE conversation_id=? AND plugin_id=? AND pending AND operation_revision=?
                    """, Boolean.class, group, plugin, command.revision());
            if (idle) return true;
            long remaining = deadline - System.nanoTime();
            TimeUnit.NANOSECONDS.sleep(Math.min(remaining, TimeUnit.MILLISECONDS.toNanos(25)));
        }
        return false;
    }

    private Target oldTarget(State s) {
        return new Target(s.active(), null, s.purpose(), List.of());
    }

    private Map<String, Object> claim(boolean old) {
        return life.transaction(members -> {
            var s = current();
            if (s.claimed() || s.revision() != s.operation()
                    || old && (!command.switching() || !s.status().equals("ENABLED"))
                    || !old && !s.progress().equals("CHECKING")) throw Lifecycle.invalidState();
            var target = old ? oldTarget(s) : command.target();
            var artifact = life.artifact(command, target);
            if (!artifact.kind().equals("BUSINESS")) throw new IllegalStateException("Expected a BUSINESS pair");
            return Map.of("module", Base64.getEncoder().encodeToString(artifact.module()), "preflight",
                    Map.of("conversationId", group, "pluginId", plugin, "version", target.version(),
                            "operationId", command.id()));
        });
    }

    // This audit grants no ability to change an instance. Even after Session
    // or owner revocation, record the failure only against the original pending
    // receipt while holding its instance lock.
    static void recordDenial(Lifecycle life, UUID operation, ApiFailure denied) {
        if (denied.status != 401 && !unavailable(denied)) throw denied;
        try {
            life.tx.executeWithoutResult(status -> {
                var rows = life.db.queryForList("""
                        SELECT o.plugin_id,o.revision FROM plugin_operations o
                        JOIN plugin_instances i USING(conversation_id,plugin_id)
                        WHERE o.actor_id=? AND o.conversation_id=? AND o.request_id=? FOR UPDATE OF i
                        """, life.actor, life.group, operation);
                if (rows.isEmpty()) return;
                var row = rows.getFirst();
                life.db.update("""
                        INSERT INTO plugin_operation_steps(conversation_id,plugin_id,revision,progress,reason)
                        SELECT conversation_id,plugin_id,operation_revision,'RECOVERY_REQUIRED',?
                        FROM plugin_lifecycle WHERE conversation_id=? AND plugin_id=? AND pending AND operation_revision=?
                        """, "AUTHORITY_LOST", life.group, row.get("plugin_id"), row.get("revision"));
            });
        } catch (RuntimeException auditFailure) {
            auditFailure.addSuppressed(denied);
            throw auditFailure;
        }
    }

    private String pause(String reason) {
        return life.transaction(members -> {
            current();
            return life.step(command, "RECOVERY_REQUIRED", reason);
        });
    }

    private String preflightFailure(boolean old, String prefix) {
        try {
            String outcome = life.wasm.preflight(() -> claim(old));
            if (outcome.equals("success")) return null;
            // Keep the bounded cause even if recovery or the audit fails.
            LoggerFactory.getLogger(LifecycleRecovery.class).warn("Plugin operation {} preflight old={}: {}",
                    command.id(), old, outcome);
            return prefix + outcome.toUpperCase(Locale.ROOT);
        } catch (IOException failure) {
            var unconfirmed = new UncheckedIOException(failure);
            try {
                pause(prefix + "UNCONFIRMED");
            } catch (RuntimeException auditFailure) {
                unconfirmed.addSuppressed(auditFailure);
            }
            throw unconfirmed;
        }
    }

    String prepare(String stage, long start) {
        if (stage.equals("DRAINING") && !drain(start)) return restore("DRAIN_TIMEOUT");
        String next;
        try {
            next = life.transaction(members -> {
                var s = current();
                if (s.claimed() || s.revision() != s.operation()) throw Lifecycle.invalidState();
                if (command.operation().equals("DISABLE")) return life.apply(command, members, s, null);
                var artifact = life.artifact(command, command.target());
                life.validate(command, s, artifact);
                if (!artifact.kind().equals("BUSINESS")) return life.apply(command, members, s, artifact);
                if (command.switching())
                    db.update("UPDATE plugin_lifecycle SET snapshot=(" + SNAPSHOT
                            + ") WHERE conversation_id=? AND plugin_id=?", group, plugin, group, plugin);
                return life.step(command, "CHECKING", null);
            });
        } catch (RuntimeException failure) {
            return afterFailure(failure);
        }
        if (next.equals("SUCCEEDED")) return next;
        String rejection = preflightFailure(false, "PREFLIGHT_");
        if (rejection != null) return restore(rejection);
        try {
            return life.transaction(members -> {
                var s = current();
                if (s.claimed() || s.revision() != s.operation() || !s.progress().equals("CHECKING"))
                    throw Lifecycle.invalidState();
                if (!unchanged(s)) throw Lifecycle.incompatible();
                var artifact = life.artifact(command, command.target());
                life.validate(command, s, artifact);
                return life.apply(command, members, s, artifact);
            });
        } catch (RuntimeException failure) {
            return afterFailure(failure);
        }
    }

    static boolean unavailable(ApiFailure failure) {
        return failure.code.equals("AUTHORIZATION_DENIED") || failure.code.equals("REGISTRY_CONTENT_DAMAGED");
    }

    private String afterFailure(RuntimeException failure) {
        if (failure instanceof Unconfirmed) throw failure; // Never restore over a possibly committed switch.
        if (failure instanceof Conflict) return restore("STATE_CHANGED");
        if (failure instanceof ApiFailure rejected) {
            if (unavailable(rejected)) return restore("TARGET_" + rejected.code);
            throw rejected;
        }
        // A failed statement or deferred trigger aborts the step. Check the old
        // pair, but keep the original failure even when restoration succeeds.
        try {
            restore("TRANSACTION_FAILED");
        } catch (RuntimeException recoveryFailure) {
            failure.addSuppressed(recoveryFailure);
        }
        throw failure;
    }

    private String oldFailure(State s) {
        if (s.claimed() || s.revision() != s.operation() || !unchanged(s)) return "OLD_STATE_UNVERIFIED";
        if (!life.authorized(plugin, s)) return "OLD_HEALTH_AUTHORIZATION_DENIED";
        try {
            life.artifact(command, oldTarget(s));
            return null;
        } catch (ApiFailure failure) {
            if (!unavailable(failure)) throw failure;
            // Known revocation or damaged old content cannot reopen the gate.
            return "OLD_HEALTH_" + failure.code;
        }
    }

    private String restore(String reason) {
        String stage = life.transaction(members -> {
            var s = current();
            if (s.claimed()) return life.step(command, "RECOVERY_REQUIRED", "OUTSTANDING_CALL");
            if (command.operation().equals("DISABLE") && s.status().equals("ENABLED"))
                return life.apply(command, members, s, null);
            if (command.switching() && s.status().equals("ENABLED")) {
                String failure = oldFailure(s);
                if (failure != null) return life.step(command, "RECOVERY_REQUIRED", reason + "+" + failure);
                return "VERIFY_OLD";
            }
            // An intervening AUTO_DISABLED wins. Never replace its status or
            // counter on a failed switch or a failed explicit restart.
            if (command.operation().equals("INSTALL")) {
                db.update("""
                        UPDATE plugin_instances SET status='INSTALL_FAILED',updated_at=now()
                        WHERE conversation_id=? AND plugin_id=?
                        """, group, plugin);
                life.notifyMembers(command, members, "INSTALL_FAILED");
            }
            return life.step(command, "FAILED", reason);
        });
        if (!stage.equals("VERIFY_OLD")) return stage;
        String rejection = preflightFailure(true, reason + "+OLD_HEALTH_");
        if (rejection != null) return pause(rejection);
        return life.transaction(members -> {
            String failure = oldFailure(current());
            return failure == null ? life.step(command, "FAILED", reason)
                    : life.step(command, "RECOVERY_REQUIRED", reason + "+" + failure);
        });
    }

    // Startup never renews a drain or interprets local worker loss as termination.
    public static void interrupted(JdbcTemplate db) {
        db.update("""
                INSERT INTO plugin_operation_steps(conversation_id,plugin_id,revision,progress,reason)
                SELECT l.conversation_id,l.plugin_id,l.operation_revision,'RECOVERY_REQUIRED','CORE_RESTART'
                FROM plugin_lifecycle l JOIN plugin_instances i USING(conversation_id,plugin_id)
                WHERE l.pending AND (SELECT progress FROM plugin_operation_steps p WHERE
                    (p.conversation_id,p.plugin_id,p.revision)=(l.conversation_id,l.plugin_id,l.operation_revision)
                    ORDER BY step_id DESC LIMIT 1) IN ('PREPARING','CHECKING','DRAINING') FOR UPDATE OF i
                """);
    }

    private static final class Refused extends RuntimeException {
        Refused(String message) { super(message); }
    }

    public static void recover(JdbcTemplate db, TransactionTemplate tx, Registry registry,
                               WasmDispatch wasm, String setting) {
        var parts = setting.split(",", -1);
        if ((parts.length != 3 && parts.length != 6) || !Groups.validId(parts[0])
                || !Groups.validId(parts[1]) || !Groups.validId(parts[2]))
            throw new IllegalArgumentException("Invalid plugin recovery identity");
        var life = new Lifecycle(db, tx, registry, wasm, UUID.fromString(parts[1]), UUID.fromString(parts[0]), null);
        UUID operation = UUID.fromString(parts[2]);
        var logger = LoggerFactory.getLogger(LifecycleRecovery.class);
        try {
            var recovery = life.transaction(members -> {
                var rows = db.queryForList("""
                        SELECT command::text,revision FROM plugin_operations
                        WHERE actor_id=? AND conversation_id=? AND request_id=?
                        """, life.actor, life.group, operation);
                if (rows.isEmpty()) throw new Refused("No matching plugin operation");
                var row = rows.getFirst();
                var c = LifecycleHttp.parse(Lifecycle.stored((String) row.get("command")));
                if (c.revision() != (long) row.get("revision") || !c.id().equals(operation))
                    throw new IllegalStateException("Inconsistent plugin receipt");
                var s = life.state(c.plugin());
                if (!s.pending() || s.operation() != c.revision() || !s.progress().equals("RECOVERY_REQUIRED")
                        || s.claimed() != (parts.length == 6))
                    throw new Refused("Recovery evidence does not match pending operation");
                var work = new LifecycleRecovery(life, c);
                if (s.claimed()) work.reconcile(parts, s);
                return work;
            });
            String stage = recovery.restore("OPERATOR_VERIFIED");
            if (stage.equals("RECOVERY_REQUIRED")) throw new Refused("Old pair could not be verified");
        } catch (Refused refusal) {
            // The request failed. Keep the durable pause, without taking down IM.
            logger.error("Plugin recovery refused for operation {}", operation, refusal);
        } catch (ApiFailure denied) {
            recordDenial(life, operation, denied);
            logger.error("Plugin recovery authorization refused for operation {}", operation, denied);
        }
    }

    private void reconcile(String[] parts, State s) {
        if (!Groups.validId(parts[3]) || !parts[4].equals(s.active())
                || !parts[5].equals(Long.toString(command.expected()))) throw new Refused("Unexpected plugin claim");
        UUID event = UUID.fromString(parts[3]);
        // The operator attests termination of precisely this call. Match the
        // original source and independently reconcile committed Action history.
        boolean verified = db.queryForObject("""
                SELECT EXISTS (
                  SELECT FROM plugin_lifecycle l JOIN wasm_event_sources s
                    ON s.event_id=l.claim_event AND s.conversation_id=l.conversation_id
                  JOIN outbox_events e ON e.event_id=s.event_id JOIN plugin_subscriptions p
                    ON (p.conversation_id,p.plugin_id,p.event_type)=(l.conversation_id,l.plugin_id,e.event_type)
                  WHERE l.conversation_id=? AND l.plugin_id=? AND l.claim_event=? AND l.claim_version=?
                    AND l.claim_revision=? AND s.source_order>p.after_order)
                AND NOT EXISTS (SELECT FROM wasm_execution_results WHERE conversation_id=? AND plugin_id=? AND event_id=?)
                AND NOT EXISTS (SELECT FROM wasm_action_attempts a WHERE a.conversation_id=? AND a.plugin_id=? AND a.event_id=?
                  AND a.outcome IN ('committed','replayed') AND NOT EXISTS (SELECT FROM wasm_action_receipts r
                    WHERE r.conversation_id=a.conversation_id AND r.plugin_id=a.plugin_id
                      AND r.request_id=a.request_id AND r.action=a.action))
                AND NOT EXISTS (SELECT FROM wasm_action_receipts r WHERE r.conversation_id=? AND r.plugin_id=? AND r.event_id=?
                  AND NOT EXISTS (SELECT FROM wasm_action_attempts a WHERE a.conversation_id=r.conversation_id
                    AND a.plugin_id=r.plugin_id AND a.event_id=r.event_id AND a.request_id=r.request_id
                    AND a.action=r.action AND a.outcome='committed'))
                """, Boolean.class, group, plugin, event, s.active(), command.expected(), group, plugin, event,
                group, plugin, event, group, plugin, event);
        if (!verified) throw new Refused("Outstanding claim or Action not reconciled");
        if (!WasmResult.clearClaim(db, group, plugin, event, s.active()))
            throw new IllegalStateException("Missing managed plugin");
        life.step(command, "RECOVERY_REQUIRED", "OPERATOR_CONFIRMED_TERMINATION_" + event);
    }
}
