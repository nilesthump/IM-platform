package im.platform.core.im;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.JsonNode;
import im.platform.core.im.LifecycleHttp.*;
import im.platform.core.registry.Registry;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.TransactionSystemException;
import org.springframework.transaction.support.TransactionTemplate;

import java.io.UncheckedIOException;
import java.sql.SQLException;
import java.util.*;
import java.util.function.Function;

final class Lifecycle {
    final JdbcTemplate db;
    final TransactionTemplate tx;
    final Registry registry;
    final WasmDispatch wasm;
    final UUID group, actor;
    // Only an explicit, local operator recovery has no HTTP Session.
    private final Runnable session;

    Lifecycle(JdbcTemplate db, TransactionTemplate tx, Registry registry, WasmDispatch wasm,
              UUID group, UUID actor, Runnable session) {
        this.db = db;
        this.tx = tx;
        this.registry = registry;
        this.wasm = wasm;
        this.group = group;
        this.actor = actor;
        this.session = session;
    }

    record State(String status, String active, String previous, JsonNode grant, long revision,
                 long operation, boolean pending, String retained, boolean claimed, boolean snapshot,
                 String progress, boolean selected, long presentation) {
        String purpose() { return grant.path("purpose").textValue(); }
    }

    record Receipt(UUID requestId, UUID conversationId, UUID operationId, String pluginId,
                   long revision, String progress) {}

    record Artifact(String kind, String format, String backend, byte[] module) {}

    static Conflict invalidState() { return new Conflict("operation", "INVALID_STATE"); }
    static Conflict incompatible() { return new Conflict("target", "INCOMPATIBLE"); }

    static JsonNode stored(String json) {
        try {
            return WasmDispatch.JSON.readTree(json);
        } catch (JsonProcessingException failure) {
            throw new UncheckedIOException("Invalid stored plugin metadata", failure);
        }
    }

    // Serialize visible changes with group writes and the per-user Sync order.
    // Re-read after each lock under READ COMMITTED, never hold a lock at Host.
    <T> T transaction(Function<List<UUID>, T> work) {
        for (;;) {
            try {
                T result = tx.execute(status -> {
                    var users = Presentation.lockUsers(db, actor, group);
                    if (session != null) session.run();
                    if (!Presentation.lockOwner(db, actor, group)) throw Registry.denied();
                    var members = Presentation.recipients(db, group);
                    if (!users.containsAll(members)) {
                        status.setRollbackOnly(); // Concurrent addition won the group lock, no writes yet.
                        return null;
                    }
                    T value = Objects.requireNonNull(work.apply(members));
                    if (session != null) session.run();
                    return value;
                });
                if (result != null) return result;
            } catch (TransactionSystemException failure) {
                if (uncertainCommit(failure)) throw new Unconfirmed(failure);
                throw failure;
            }
        }
    }

    State state(String plugin) {
        var rows = db.queryForList("""
                SELECT status,active_version,previous_version,grants::text FROM plugin_instances
                WHERE conversation_id=? AND plugin_id=? FOR UPDATE
                """, group, plugin);
        if (rows.isEmpty()) return new State("ABSENT", null, null, null, 0, 0, false, null,
                false, false, null, false, 0);
        var row = rows.getFirst();
        var managed = db.queryForList("""
                SELECT revision,operation_revision,pending,retained_purpose,claim_event,snapshot IS NOT NULL AS saved,
                    (SELECT progress FROM plugin_operation_steps s WHERE (s.conversation_id,s.plugin_id,s.revision)
                       =(l.conversation_id,l.plugin_id,l.operation_revision) ORDER BY step_id DESC LIMIT 1) AS progress
                FROM plugin_lifecycle l WHERE conversation_id=? AND plugin_id=? FOR UPDATE
                """, group, plugin);
        if (managed.isEmpty()) throw Registry.denied();
        var lifecycle = managed.getFirst();
        boolean pending = (boolean) lifecycle.get("pending");
        String progress = (String) lifecycle.get("progress");
        if (progress == null || pending == (progress.equals("SUCCEEDED") || progress.equals("FAILED")))
            throw new IllegalStateException("Inconsistent plugin lifecycle progress");
        var presentation = db.queryForList("""
                SELECT revision,plugin_id FROM group_presentations WHERE conversation_id=? FOR UPDATE
                """, group);
        return new State((String) row.get("status"), (String) row.get("active_version"),
                (String) row.get("previous_version"), stored((String) row.get("grants")),
                (long) lifecycle.get("revision"), (long) lifecycle.get("operation_revision"), pending,
                (String) lifecycle.get("retained_purpose"), lifecycle.get("claim_event") != null,
                (boolean) lifecycle.get("saved"), progress,
                !presentation.isEmpty() && plugin.equals(presentation.getFirst().get("plugin_id")),
                presentation.isEmpty() ? 0 : (long) presentation.getFirst().get("revision"));
    }

    private Receipt find(UUID request, UUID id, JsonNode input) {
        var rows = db.queryForList("""
                SELECT plugin_id,revision,command=?::jsonb AS same,
                  (SELECT progress FROM plugin_operation_steps s WHERE (s.conversation_id,s.plugin_id,s.revision)
                     =(o.conversation_id,o.plugin_id,o.revision) ORDER BY step_id DESC LIMIT 1) AS progress
                FROM plugin_operations o WHERE actor_id=? AND conversation_id=? AND request_id=?
                """, input == null ? null : input.toString(), actor, group, id);
        if (rows.isEmpty()) return null;
        var row = rows.getFirst();
        if (input != null && !(boolean) row.get("same")) throw new Conflict("requestId", "DIFFERENT_INPUT");
        return new Receipt(request, group, id, (String) row.get("plugin_id"),
                (long) row.get("revision"), Objects.requireNonNull((String) row.get("progress")));
    }

    static boolean uncertainCommit(TransactionSystemException failure) {
        // A deferred constraint failure is definitive. A connection loss at commit is not.
        return failure.getApplicationException() == null && failure.getCause() instanceof SQLException sql
                && ("08006".equals(sql.getSQLState()) || "08007".equals(sql.getSQLState()));
    }

    boolean authorized(String plugin, State s) {
        if (!"ENABLED".equals(s.status())) return false;
        var grant = s.grant();
        if (!WasmBridge.fields(grant, "grantFormat", "pluginVersion", "purpose", "permissions")
                || !s.active().equals(grant.get("pluginVersion").textValue())
                || !grant.get("permissions").isArray()) return false;
        var row = registry.eligible(actor, group, plugin, s.active(), s.purpose());
        if (row == null || !grantFormat((String) row.get("registry_format")).equals(grant.get("grantFormat").textValue()))
            return false;
        return WasmBridge.validPermissions(grant, stored((String) row.get("manifest")));
    }

    Object lookup(UUID request, boolean operation, String key) {
        return tx.execute(status -> {
            session.run();
            if (!Presentation.lockOwner(db, actor, group)) throw Registry.denied();
            if (operation) {
                var receipt = find(request, UUID.fromString(key), null);
                if (receipt == null) throw Registry.denied();
                session.run();
                return receipt;
            }
            var s = state(key);
            var result = new HashMap<String, Object>();
            result.put("requestId", request);
            result.put("conversationId", group);
            result.put("pluginId", key);
            result.put("revision", s.revision());
            result.put("status", s.status());
            result.put("activeVersion", authorized(key, s) ? s.active() : null);
            result.put("progress", s.progress());
            session.run();
            return result;
        });
    }

    Artifact artifact(Command c, Target target) {
        var row = registry.eligible(actor, group, c.plugin(), target.version(), target.purpose());
        if (row == null || !Set.of("2.0", "2.1", "2.2").contains(row.get("registry_format"))) throw Registry.denied();
        if (target.hash() != null && !target.hash().equals(row.get("package_hash"))) throw incompatible();
        byte[] module = registry.verifyContent(row, c.id(), c.plugin(), target.version());
        var declared = stored((String) row.get("manifest")).required("permissions");
        for (String permission : target.permissions())
            if (!WasmDispatch.contains(declared, permission)) throw Registry.denied();
        return new Artifact((String) row.get("execution_type"), (String) row.get("registry_format"),
                (String) row.get("backend_hash"), module);
    }

    private static String grantFormat(String format) {
        return switch (format) {
            case "2.0" -> "1";
            case "2.1" -> "2";
            case "2.2" -> "3";
            default -> throw new IllegalStateException("Unexpected managed Registry format");
        };
    }

    private static String grants(Command c, Artifact artifact) {
        return WasmDispatch.JSON.valueToTree(Map.of("grantFormat", grantFormat(artifact.format()),
                "pluginVersion", c.target().version(), "purpose", c.target().purpose(),
                "permissions", c.target().permissions())).toString();
    }

    void validate(Command c, State s, Artifact artifact) {
        Target target = c.target();
        if (c.switching()) {
            if (s.selected() != (c.presentation() != null)
                    || c.presentation() != null && c.presentation() != s.presentation())
                throw new Conflict("expectedPresentationRevision", Long.toString(s.presentation()));
            if (s.selected() && (!Set.of("2.1", "2.2").contains(artifact.format())
                    || !target.permissions().contains(Presentation.PERMISSION))) throw incompatible();
            if (s.selected() && s.presentation() == Presentation.MAX_REVISION) throw invalidState();
            if (target.version().equals(s.active())
                    || c.operation().equals("ROLLBACK") && !target.version().equals(s.previous())) throw incompatible();
        }
        String baseline = s.active();
        String purpose;
        if (c.operation().equals("INSTALL")) {
            if (c.retained() != (s.retained() != null)) throw invalidState();
            if (!c.retained()) return;
            baseline = s.previous();
            purpose = s.retained();
        } else {
            if (c.operation().equals("ENABLE") && !target.version().equals(s.active())) throw incompatible();
            purpose = s.purpose();
        }
        if (!target.purpose().equals(purpose)) throw incompatible();
        var prior = db.queryForMap("""
                SELECT execution_type,backend_hash FROM plugin_artifacts WHERE plugin_id=? AND version=?
                """, c.plugin(), baseline);
        if (!artifact.kind().equals(prior.get("execution_type"))) throw incompatible();
        if (artifact.kind().equals("BUSINESS") && !c.operation().equals("ENABLE")
                && db.queryForObject("""
                    SELECT EXISTS (SELECT 1 FROM plugin_kv WHERE conversation_id=? AND plugin_id=?
                      AND (schema_version<>1 OR ?::text IS DISTINCT FROM ?::text))
                    """, Boolean.class, group, c.plugin(), prior.get("backend_hash"), artifact.backend()))
            throw incompatible();
    }

    private static boolean allowed(Command c, State s) {
        if (s.pending() || s.revision() == Presentation.MAX_REVISION) return false;
        return switch (c.operation()) {
            case "INSTALL" -> Set.of("ABSENT", "RETAINED", "INSTALL_FAILED").contains(s.status());
            case "ENABLE" -> Set.of("DISABLED", "AUTO_DISABLED").contains(s.status());
            case "DISABLE", "UPGRADE", "ROLLBACK" -> "ENABLED".equals(s.status());
            case "UNINSTALL" -> !s.selected() && Set.of("DISABLED", "AUTO_DISABLED", "INSTALL_FAILED").contains(s.status());
            default -> throw new IllegalStateException("Unexpected plugin operation");
        };
    }

    private record Acceptance(Receipt replay, String stage, long start) {}

    Receipt submit(Command c) {
        var accepted = transaction(members -> {
            var receipt = find(c.id(), c.id(), c.input());
            if (receipt != null) return new Acceptance(receipt, null, 0);
            var s = state(c.plugin());
            var artifact = c.target() == null ? null : artifact(c, c.target());
            if (s.revision() != c.expected()) throw new Conflict("expectedRevision", Long.toString(s.revision()));
            if (!allowed(c, s)) throw invalidState();
            if (artifact != null) validate(c, s, artifact);
            if (s.status().equals("ABSENT"))
                db.update("INSERT INTO plugin_instances(conversation_id,plugin_id,status) VALUES(?,?,'INSTALLING')",
                        group, c.plugin());
            db.update("""
                    INSERT INTO plugin_operations(actor_id,conversation_id,request_id,plugin_id,revision,command)
                    VALUES(?,?,?,?,?,?::jsonb)
                    """, actor, group, c.id(), c.plugin(), c.revision(), c.input().toString());
            db.update("""
                    INSERT INTO plugin_lifecycle(conversation_id,plugin_id,revision,operation_revision,pending)
                    VALUES(?,?,?,?,true) ON CONFLICT (conversation_id,plugin_id) DO UPDATE
                    SET revision=excluded.revision,operation_revision=excluded.operation_revision,pending=true
                    """, group, c.plugin(), c.revision(), c.revision());
            String stage = "PREPARING";
            if (c.operation().equals("INSTALL")) {
                db.update("""
                        UPDATE plugin_instances SET status='INSTALLING',desired_version=?,grants=?::jsonb,updated_at=now()
                        WHERE conversation_id=? AND plugin_id=?
                        """, c.target().version(), grants(c, artifact), group, c.plugin());
                notifyMembers(c, members, "INSTALLING");
            } else if (c.switching() && artifact.kind().equals("BUSINESS")
                    || c.operation().equals("DISABLE") && s.claimed()) {
                stage = "DRAINING";
            } else if (!c.operation().equals("ENABLE")) {
                return new Acceptance(null, apply(c, members, s, artifact), 0);
            }
            return new Acceptance(null, step(c, stage, null), System.nanoTime());
        });
        if (accepted.replay() != null) return accepted.replay();
        String progress = accepted.stage();
        if (!progress.equals("SUCCEEDED")) {
            try {
                progress = new LifecycleRecovery(this, c).prepare(progress, accepted.start());
            } catch (im.platform.shared.authsupport.ApiFailure denied) {
                LifecycleRecovery.recordDenial(this, c.id(), denied);
                throw denied;
            }
        }
        return new Receipt(c.id(), group, c.id(), c.plugin(), c.revision(), progress);
    }

    String step(Command c, String stage, String reason) {
        if ((stage.equals("SUCCEEDED") || stage.equals("FAILED")) && db.update("""
                UPDATE plugin_lifecycle SET pending=false,snapshot=NULL
                WHERE conversation_id=? AND plugin_id=? AND operation_revision=? AND pending AND claim_event IS NULL
                """, group, c.plugin(), c.revision()) != 1)
            throw new IllegalStateException("Plugin operation not settled");
        db.update("""
                INSERT INTO plugin_operation_steps(conversation_id,plugin_id,revision,progress,reason)
                VALUES(?,?,?,?,?)
                """, group, c.plugin(), c.revision(), stage, reason);
        return stage;
    }

    void notifyMembers(Command c, List<UUID> members, String status) {
        for (var member : members) Social.event(db, member, "plugin.changed", group, true);
        if (session == null) return; // Operational recovery is not an attributable member event.
        UUID event = UUID.randomUUID();
        db.update("""
                INSERT INTO outbox_events(event_id,aggregate_type,aggregate_id,event_type,conversation_id,payload)
                VALUES(?,'conversation',?,'plugin.lifecycle',?,jsonb_build_object('pluginId',?::text,'status',?::text))
                """, event, group, group, c.plugin(), status);
        WasmDispatch.bindSource(db, event, group, actor);
    }

    String apply(Command c, List<UUID> members, State s, Artifact artifact) {
        String status;
        switch (c.operation()) {
            case "DISABLE" -> {
                status = "DISABLED";
                db.update("""
                        UPDATE plugin_instances SET status='DISABLED',updated_at=now()
                        WHERE conversation_id=? AND plugin_id=?
                        """, group, c.plugin());
            }
            case "UNINSTALL" -> {
                status = "RETAINED";
                db.update("""
                        UPDATE plugin_lifecycle SET retained_purpose=coalesce(retained_purpose,?)
                        WHERE conversation_id=? AND plugin_id=?
                        """, s.purpose(), group, c.plugin());
                db.update("""
                        UPDATE plugin_instances SET status='RETAINED',previous_version=coalesce(active_version,previous_version,desired_version),
                          active_version=NULL,desired_version=NULL,grants='{}',updated_at=now()
                        WHERE conversation_id=? AND plugin_id=?
                        """, group, c.plugin());
            }
            default -> {
                status = "ENABLED";
                if (c.switching() && s.selected() && db.update("""
                        UPDATE group_presentations SET version=?,revision=revision+1
                        WHERE conversation_id=? AND plugin_id=? AND revision=? AND version=? AND purpose=?
                        """, c.target().version(), group, c.plugin(), s.presentation(), s.active(), c.target().purpose()) != 1)
                    throw new IllegalStateException("Inconsistent selected plugin");
                db.update("""
                        UPDATE plugin_instances SET status='ENABLED',active_version=?,desired_version=NULL,grants=?::jsonb,
                          previous_version=CASE WHEN ? THEN active_version WHEN ? THEN NULL ELSE previous_version END,
                          consecutive_violations=CASE WHEN ? THEN consecutive_violations ELSE 0 END,updated_at=now()
                        WHERE conversation_id=? AND plugin_id=?
                        """, c.target().version(), grants(c, artifact), c.switching(), c.operation().equals("INSTALL"),
                        c.switching(), group, c.plugin());
                db.update("UPDATE plugin_lifecycle SET retained_purpose=NULL WHERE conversation_id=? AND plugin_id=?",
                        group, c.plugin());
            }
        }
        notifyMembers(c, members, status);
        // Allocate fresh lower bounds after the enabling event. Continuous
        // subscriptions keep their original boundary except for version-pinned ballots.
        if (artifact == null || artifact.kind().equals("BUSINESS")) {
            var permissions = artifact == null ? "[]" : c.input().requiredAt("/target/permissions").toString();
            db.update("""
                    DELETE FROM plugin_subscriptions WHERE conversation_id=? AND plugin_id=?
                    AND (NOT jsonb_exists(?::jsonb,'event.' || event_type) OR (event_type='poll.vote' AND ?))
                    """, group, c.plugin(), permissions, c.switching());
            if (artifact != null) for (String permission : c.target().permissions()) {
                if (permission.startsWith("event."))
                    db.update("""
                            INSERT INTO plugin_subscriptions(conversation_id,plugin_id,event_type)
                            VALUES(?,?,?) ON CONFLICT DO NOTHING
                            """, group, c.plugin(), permission.substring(6));
            }
        }
        return step(c, "SUCCEEDED", null);
    }
}
