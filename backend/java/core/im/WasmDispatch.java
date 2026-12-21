package im.platform.core.im;

import com.fasterxml.jackson.databind.*;
import com.fasterxml.jackson.databind.node.*;

import im.platform.core.registry.Registry;
import im.platform.shared.authsupport.ApiFailure;

import jakarta.servlet.http.HttpServletRequest;

import org.slf4j.LoggerFactory;
import org.springframework.http.*;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.support.TransactionTemplate;

import java.io.*;
import java.net.*;
import java.sql.Timestamp;
import java.util.*;
import java.util.concurrent.*;
import java.util.function.Supplier;

public final class WasmDispatch implements AutoCloseable {
    static final ObjectMapper JSON =
            new ObjectMapper()
                    .enable(
                            DeserializationFeature.FAIL_ON_TRAILING_TOKENS,
                            DeserializationFeature.FAIL_ON_READING_DUP_TREE_KEY);
    private final JdbcTemplate db;
    private final TransactionTemplate tx;

    @FunctionalInterface
    public interface RegistryLoader {
        Registry load() throws IOException;
    }

    private final RegistryLoader registries;
    private final URI host =
            URI.create(
                    System.getenv()
                            .getOrDefault("IM_WASM_HOST_URL", "http://plugin-host-java:8080"));
    private final Set<Instance> active = ConcurrentHashMap.newKeySet();
    private final ConcurrentMap<String, Delivery> live = new ConcurrentHashMap<>();
    private final Map<String, Boolean> invalid =
            Collections.synchronizedMap(
                    new LinkedHashMap<>(256, 0.75f, true) {
                        @Override
                        protected boolean removeEldestEntry(Map.Entry<String, Boolean> entry) {
                            return size() > 256;
                        }
                    });
    private final ExecutorService requests = Executors.newFixedThreadPool(2);
    private Thread scanner;
    private volatile boolean closing;
    private Timestamp afterTime = new Timestamp(0);
    private static final UUID ZERO = new UUID(0, 0);
    private UUID afterEvent = ZERO;
    private String afterPlugin = "";

    record Instance(UUID conversation, String plugin) {}

    record Source(
            UUID event,
            Instance instance,
            UUID actor,
            String version,
            String kind,
            Timestamp created,
            String hash,
            String format) {
        boolean poll() { return "2.2".equals(format); }
    }

    record Grant(JsonNode installed, JsonNode manifest, Map<String, Object> artifact) {
        boolean permits(String capability, String permission) {
            return contains(manifest.path("capabilities"), capability)
                    && contains(installed.path("permissions"), permission);
        }
    }

    private static final class Delivery {
        final Source source;
        final Supplier<Map<String, Object>> preflight;
        boolean claimed;
        String refusal;
        boolean closed;
        org.springframework.jdbc.datasource.SingleConnectionDataSource session;
        TransactionTemplate transactions;
        WasmBridge bridge;

        Delivery(Source source, Supplier<Map<String, Object>> preflight) {
            this.source = source;
            this.preflight = preflight;
        }
    }

    public WasmDispatch(JdbcTemplate db, TransactionTemplate tx, RegistryLoader registries) {
        this.db = db;
        this.tx = tx;
        this.registries = registries;
    }

    public static void bindSource(JdbcTemplate db, UUID event, UUID conv, UUID actor) {
        db.update(
                "INSERT INTO wasm_event_sources(event_id,conversation_id,actor_id) VALUES (?,?,?)",
                event,
                conv,
                actor);
    }

    static boolean contains(JsonNode array, String value) {
        for (var entry : array) if (value.equals(entry.textValue())) return true;
        return false;
    }

    public void start() {
        scanner =
                Thread.ofPlatform()
                        .name("wasm-dispatch")
                        .start(
                                () -> {
                                    try {
                                        while (!closing) {
                                            try {
                                                if (active.size() < 2) scan();
                                            } catch (
                                                    org.springframework.dao.DataAccessException
                                                            scanFailure) {
                                                // No delivery was acknowledged. Retry the durable
                                                // source scan independently of IM.
                                                LoggerFactory.getLogger(WasmDispatch.class)
                                                        .error(
                                                                "Wasm source scan failed",
                                                                scanFailure);
                                                Thread.sleep(900);
                                            }
                                            Thread.sleep(100);
                                        }
                                    } catch (InterruptedException interrupted) {
                                        if (!closing) {
                                            Thread.currentThread().interrupt();
                                            throw new IllegalStateException(interrupted);
                                        }
                                    }
                                });
    }

    private void scan() {
        var batch =
                db.query(
                        """
                        SELECT s.event_id,s.conversation_id,i.plugin_id,s.actor_id,i.active_version,o.event_type,o.created_at,a.package_hash,a.registry_format
                        FROM wasm_event_sources s JOIN outbox_events o USING(event_id)
                        JOIN plugin_instances i ON i.conversation_id=s.conversation_id AND i.status='ENABLED'
                        JOIN plugin_artifacts a ON (a.plugin_id,a.version)=(i.plugin_id,i.active_version)
                        LEFT JOIN plugin_lifecycle l ON (l.conversation_id,l.plugin_id)=(i.conversation_id,i.plugin_id)
                        LEFT JOIN plugin_subscriptions p ON (p.conversation_id,p.plugin_id,p.event_type)=(i.conversation_id,i.plugin_id,o.event_type)
                        WHERE a.execution_type='BUSINESS' AND i.grants->>'pluginVersion'=i.active_version
                          AND (l.revision IS NULL AND i.grants->>'grantFormat'='1'
                            OR NOT l.pending AND l.claim_event IS NULL AND s.source_order>p.after_order)
                          AND (i.grants->'permissions') @> jsonb_build_array('event.' || o.event_type)
                        AND (o.event_type IN ('message.created','member.joined','plugin.lifecycle')
                          OR (o.event_type='poll.vote' AND a.registry_format='2.2' AND EXISTS
                            (SELECT FROM poll_votes v WHERE v.event_id=s.event_id AND v.conversation_id=i.conversation_id
                              AND v.plugin_id=i.plugin_id AND v.version=i.active_version AND v.actor_id=s.actor_id)))
                        AND (a.registry_format<>'2.2' OR NOT EXISTS
                          (SELECT FROM wasm_action_receipts r WHERE r.message_id=o.message_id))
                          AND (o.created_at,s.event_id,i.plugin_id)>(?,?,?)
                          AND NOT EXISTS (SELECT 1 FROM wasm_execution_results r WHERE (r.event_id,r.conversation_id,r.plugin_id)=(s.event_id,s.conversation_id,i.plugin_id))
                        ORDER BY o.created_at,s.event_id,i.plugin_id LIMIT 32
                        """,
                        (r, n) ->
                                new Source(
                                        r.getObject(1, UUID.class),
                                        new Instance(r.getObject(2, UUID.class), r.getString(3)),
                                        r.getObject(4, UUID.class),
                                        r.getString(5),
                                        r.getString(6),
                                        r.getTimestamp(7),
                                        r.getString(8), r.getString(9)),
                        afterTime,
                        afterEvent,
                        afterPlugin);
        if (batch.isEmpty()) {
            afterTime = new Timestamp(0);
            afterEvent = ZERO;
            afterPlugin = "";
            return;
        }
        for (Source source : batch) {
            if (active.size() >= 2) break;
            afterTime = source.created;
            afterEvent = source.event;
            afterPlugin = source.instance.plugin;
            if (invalid.containsKey(source.hash)
                    || invalid.containsKey(source.toString())
                    || !active.add(source.instance)) continue;
            requests.execute(
                    () -> {
                        try {
                            run(source);
                        } catch (IOException
                                | UncheckedIOException
                                | org.springframework.dao.DataAccessException
                                | org.springframework.transaction.TransactionException transport) {
                            LoggerFactory.getLogger(WasmDispatch.class)
                                    .error(
                                            "Wasm delivery unconfirmed for event {} and plugin {}",
                                            source.event,
                                            source.instance.plugin,
                                            transport);
                        } finally {
                            active.remove(source.instance);
                        }
                    });
        }
    }

    private void run(Source source) throws IOException {
        var shared = new WasmBridge(db, registries.load());
        if (!Boolean.TRUE.equals(tx.execute(s -> shared.currentGrant(source) != null))) return;
        var delivery = new Delivery(source, null);
        String outcome = runHost(delivery);
        switch (outcome) {
            case "refused" -> { return; }
            case "busy", "incompatible", "invalid" -> {
                // A full Host can refuse before claiming. Only a matching,
                // confirmed refusal may release a reservation made in Core.
                if (delivery.claimed) tx.executeWithoutResult(s -> WasmResult.release(db, source));
                if (!outcome.equals("busy")) {
                    invalid.put(outcome.equals("incompatible") ? source.hash : source.toString(), true);
                    LoggerFactory.getLogger(WasmDispatch.class)
                            .warn("Wasm guest {} for event {} and plugin {}",
                                    outcome, source.event, source.instance.plugin);
                }
            }
            default -> WasmResult.finish(db, tx, source, outcome);
        }
    }

    String preflight(Supplier<Map<String, Object>> claim) throws IOException {
        return runHost(new Delivery(null, claim));
    }

    private String runHost(Delivery delivery) throws IOException {
        String token = UUID.randomUUID().toString();
        live.put(token, delivery);
        try {
            var conn =
                    (HttpURLConnection)
                            host.resolve("/__wasm/run").toURL().openConnection(Proxy.NO_PROXY);
            try {
                byte[] body = JSON.writeValueAsBytes(Map.of("token", token));
                conn.setRequestMethod("POST");
                conn.setInstanceFollowRedirects(false);
                conn.setConnectTimeout(1500);
                conn.setReadTimeout(12000);
                conn.setDoOutput(true);
                conn.setRequestProperty("Content-Type", "application/json");
                conn.setFixedLengthStreamingMode(body.length);
                try (var output = conn.getOutputStream()) {
                    output.write(body);
                }
                int code = conn.getResponseCode();
                synchronized (delivery) {
                    delivery.closed = true;
                    if (code == 429) return "busy";
                    if (code == 204 && !delivery.claimed)
                        return delivery.refusal == null ? "refused" : delivery.refusal;
                }
                if (code != 200) throw new IOException("Unconfirmed Plugin Host response " + code);
                JsonNode result;
                try (var input = conn.getInputStream()) {
                    byte[] reply = input.readNBytes(129);
                    if (reply.length > 128) throw new IOException("Oversized Plugin Host response");
                    result = JSON.readTree(reply);
                }
                if (result == null
                        || !result.isObject()
                        || result.size() != 1
                        || !result.path("outcome").isTextual())
                    throw new IOException("Corrupt Plugin Host response");
                if (!delivery.claimed) throw new IOException("Unclaimed Wasm execution result");
                String outcome = result.get("outcome").textValue();
                return switch (outcome) {
                    case "success", "timeout", "panic", "limit", "invalid", "incompatible" -> outcome;
                    default -> throw new IOException("Unknown Plugin Host outcome");
                };
            } finally {
                conn.disconnect();
            }
        } finally {
            live.remove(token);
            synchronized (delivery) {
                delivery.closed = true;
                if (delivery.session != null) delivery.session.destroy();
            }
        }
    }

    private Delivery delivery(HttpServletRequest request) {
        String auth = request.getHeader("Authorization");
        if (auth == null || !auth.startsWith("Bearer ")) return null;
        return live.get(auth.substring(7));
    }

    public ResponseEntity<?> claim(HttpServletRequest request) throws IOException {
        var d = delivery(request);
        if (d == null) return ResponseEntity.status(403).build();
        if (request.getInputStream().read() != -1) return ResponseEntity.badRequest().build();
        synchronized (d) {
            if (d.claimed || d.closed) return ResponseEntity.status(403).build();
            if (d.preflight != null) {
                try {
                    var payload = d.preflight.get();
                    d.claimed = true;
                    return ResponseEntity.ok(payload);
                } catch (ApiFailure denied) {
                    // A known denial prior to handoff issues neither module nor bridge.
                    if (denied.status != 401 && !LifecycleRecovery.unavailable(denied)) throw denied;
                    d.refusal = denied.code; // Retain the cause in Core, never in the 204 reply.
                    return ResponseEntity.noContent().build();
                }
            }
            // Reuse only the connection for this invocation. Every bridge call commits its own
            // transaction and reads fresh authority.
            var connectionSource = Objects.requireNonNull(db.getDataSource());
            try {
                var connection = connectionSource.getConnection();
                d.session =
                        new org.springframework.jdbc.datasource.SingleConnectionDataSource(
                                connection, true);
                connection.setNetworkTimeout(Runnable::run, 4000);
            } catch (java.sql.SQLException failure) {
                throw new IOException("Cannot open invocation database session", failure);
            }
            var scoped = new JdbcTemplate(d.session);
            d.transactions =
                    new TransactionTemplate(
                            new org.springframework.jdbc.datasource.DataSourceTransactionManager(
                                    d.session));
            d.transactions.setTimeout(3);
            d.bridge =
                    new WasmBridge(scoped, registries.load().withDatabase(scoped, d.transactions));
            Map<String, Object> payload =
                    d.transactions.execute(
                            s -> {
                                var grant = d.bridge.currentGrant(d.source);
                                if (grant == null) return null;
                                if (Boolean.TRUE.equals(
                                        scoped.queryForObject(
                                                "SELECT EXISTS (SELECT 1 FROM"
                                                    + " wasm_execution_results WHERE"
                                                    + " conversation_id=? AND plugin_id=? AND"
                                                    + " event_id=?)",
                                                Boolean.class,
                                                d.source.instance.conversation,
                                                d.source.instance.plugin,
                                                d.source.event))) return null;
                                try {
                                    var source = d.source;
                                    var module =
                                            d.bridge.registry.verifyContent(
                                                    grant.artifact,
                                                    source.event,
                                                    source.instance.plugin,
                                                    source.version);
                                    var event = event(scoped, source);
                                    if (JSON.writeValueAsBytes(event).length > WasmBridge.MAILBOX)
                                        throw new IOException("Authoritative event exceeds Wasm mailbox");
                                    // The instance lock from currentGrant serializes the gate and
                                    // reservation. Unmanaged legacy instances have no slot row.
                                    scoped.update("""
                                            UPDATE plugin_lifecycle SET claim_event=?,claim_version=?,claim_revision=revision
                                            WHERE conversation_id=? AND plugin_id=?
                                            """, source.event, source.version, source.instance.conversation, source.instance.plugin);
                                    return Map.of("module", Base64.getEncoder().encodeToString(module), source.poll() ? "pollEvent" : "event", event);
                                } catch (IOException io) {
                                    throw new UncheckedIOException(io);
                                }
                            });
            if (payload == null) return ResponseEntity.noContent().build();
            d.claimed = true;
            return ResponseEntity.ok(payload);
        }
    }

    private JsonNode event(JdbcTemplate db, Source s) throws IOException {
        var obj =
                JSON.createObjectNode()
                        .put("eventId", s.event.toString())
                        .put("event", s.kind)
                        .put("conversationId", s.instance.conversation.toString())
                        .put("pluginId", s.instance.plugin)
                        .put("version", s.version)
                        .put("actorId", s.actor.toString());
        JsonNode payload;
        if (s.kind.equals("message.created")) {
            payload =
                    db.queryForObject(
                            """
                            SELECT m.request_id,m.server_message_id,m.seq,m.text_body,m.created_at
                            FROM outbox_events o JOIN messages m ON (m.server_message_id,m.conversation_id)=(o.message_id,o.conversation_id)
                            WHERE o.event_id=? AND m.conversation_id=? AND m.sender_id=? AND m.kind='TEXT'
                            """,
                            (r, n) ->
                                    JSON.createObjectNode()
                                            .put(
                                                    "conversationId",
                                                    s.instance.conversation.toString())
                                            .put("senderId", s.actor.toString())
                                            .put("messageId", r.getString(2))
                                            .put("seq", r.getLong(3))
                                            .put("requestId", r.getString(1))
                                            .put(
                                                    "createdAt",
                                                    r.getTimestamp(5).toInstant().toString())
                                            .set(
                                                    "content",
                                                    JSON.createObjectNode()
                                                            .put("kind", "TEXT")
                                                            .put("text", r.getString(4))),
                            s.event,
                            s.instance.conversation,
                            s.actor);
        } else if (s.kind.equals("poll.vote")) {
            payload = db.queryForObject("""
                    SELECT message_id,choice FROM poll_votes
                    WHERE event_id=? AND conversation_id=? AND plugin_id=? AND version=? AND actor_id=?
                    """, (r, n) -> JSON.createObjectNode().put("messageId", r.getString(1)).put("choice", r.getInt(2)),
                    s.event, s.instance.conversation, s.instance.plugin, s.version, s.actor);
        } else {
            payload =
                    JSON.readTree(
                            db.queryForObject(
                                    "SELECT payload::text FROM outbox_events WHERE event_id=? AND"
                                            + " conversation_id=?",
                                    String.class,
                                    s.event,
                                    s.instance.conversation));
            boolean valid =
                    s.kind.equals("member.joined")
                            ? payload.size() == 1
                                    && Groups.validId(payload.path("memberId").textValue())
                            : payload.size() == 2
                                    && Groups.validId(payload.path("pluginId").textValue())
                                    && Set.of(
                                                    "INSTALLING",
                                                    "ENABLED",
                                                    "DISABLED",
                                                    "INSTALL_FAILED",
                                                    "AUTO_DISABLED",
                                                    "UNINSTALLED",
                                                    "RETAINED",
                                                    "PURGED")
                                            .contains(payload.path("status").asText(""));
            if (!valid) throw new IOException("Invalid committed Wasm event payload");
        }
        return obj.set("payload", payload);
    }

    public ResponseEntity<?> call(HttpServletRequest request) throws IOException {
        Delivery d = delivery(request);
        if (d == null) return ResponseEntity.status(403).build();
        synchronized (d) {
            if (d.preflight != null || !d.claimed || d.closed) return ResponseEntity.status(403).build();
            var raw = request.getInputStream().readNBytes(65537);
            var parsed = WasmBridge.parse(raw, d.source.poll());
            if (parsed == null) return ResponseEntity.badRequest().build();
            var result = d.transactions.execute(s -> d.bridge.call(d.source, parsed));
            var response = ResponseEntity.ok().contentType(MediaType.APPLICATION_JSON);
            if (result.violation()) response.header("X-Wasm-Violation", "1");
            return response.body(result.value());
        }
    }

    @Override
    public void close() throws InterruptedException {
        closing = true;
        if (scanner != null) {
            scanner.interrupt();
            scanner.join();
        }
        requests.shutdown();
        if (!requests.awaitTermination(15, TimeUnit.SECONDS))
            throw new IllegalStateException("Wasm dispatcher shutdown not confirmed");
    }
}
