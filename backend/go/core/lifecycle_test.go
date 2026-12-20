package core

import (
	"context"
	"encoding/json"
	"github.com/jackc/pgx/v5/pgproto3"
	"io"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"slices"
	"strings"
	"testing"
	"time"
)

func TestLifecycleDelayedCommitCannotRestartDrain(t *testing.T) {
	// Even an idle reply would arrive too late. Do not issue a new query.
	op := &lifeOperation{}
	if idle, err := op.drain(context.Background(), time.Now().Add(-5*time.Second)); err != nil || idle {
		t.Fatal("accepted a timed-out drain", idle, err)
	}
}

func TestLifecycleCommandVectors(t *testing.T) {
	wasmTestSchemas(t)
	raw, err := os.ReadFile("../../../contracts/fixtures/group/lifecycle.json")
	if err != nil {
		t.Fatal(err)
	}
	var tests struct{ Commands, Invalid []json.RawMessage }
	if err = json.Unmarshal(raw, &tests); err != nil {
		t.Fatal(err)
	}
	parse := func(raw []byte) regObject {
		v, err := registryJSON(raw)
		if err != nil {
			t.Fatal(err)
		}
		return v.(regObject)
	}
	for _, input := range tests.Commands {
		var o lifeOperation
		if err = o.parse(parse(input)); err != nil {
			t.Fatalf("valid command: %s: %v", input, err)
		}
	}
	for _, patch := range tests.Invalid {
		obj := parse(tests.Commands[0])
		for k, v := range parse(patch) {
			obj[k] = v
		}
		if err = (&lifeOperation{}).parse(obj); err == nil {
			t.Fatalf("invalid command accepted: %s", patch)
		}
	}
	var original, replay lifeOperation
	obj := parse(tests.Commands[1])
	if err = original.parse(obj); err != nil {
		t.Fatal(err)
	}
	obj = parse(tests.Commands[1])
	slices.Reverse(obj["target"].(regObject)["permissions"].([]any))
	obj["expectedRevision"] = json.Number("1.00e0")
	if err = replay.parse(obj); err != nil || string(regCanonical(original.command)) != string(regCanonical(replay.command)) {
		t.Fatal("replay normalization", err)
	}
	for _, raw := range []string{`{"a":{"b":1,"b":2}}`, `{}{}`, `{"b":"\ud800"}`, strings.Repeat(" ", 16385) + "{}"} {
		req := httptest.NewRequest("POST", "/", strings.NewReader(raw))
		req.Header.Set("Content-Type", "application/json")
		id := ""
		if _, err = presentationInput(req, &id); err == nil {
			t.Error("accepted invalid JSON or oversized command")
		}
	}
}

func TestLifecyclePreflightCannotUseBridge(t *testing.T) {
	d := newWasmDispatcher(&authService{})
	token := groupUUID(t)
	d.tokens[token] = &wasmInvocation{claimed: true, preflight: &lifeOperation{}}
	for _, path := range []string{"/__wasm/call", "/__wasm/claim"} {
		req := httptest.NewRequest("POST", path, nil)
		req.Header.Set("Authorization", "Bearer "+token)
		w := httptest.NewRecorder()
		d.endpoint(w, req)
		if w.Code != 403 {
			t.Fatalf("preflight authorized %s: %d", path, w.Code)
		}
	}
}

func TestLifecycleManagedClaimAndReplay(t *testing.T) {
	ctx := context.Background()
	f := newGroupFixture(t, 2)
	f.friend(0, 1)
	b := wasmBinding{actor: f.users[0], conversation: f.create(0, 1).ConversationID, plugin: groupUUID(t), version: "1.0.0", kind: "message.created"}
	registerWasmTestArtifact(t, f, b, wasmTestSchemas(t))
	d := newWasmDispatcher(f.s)
	if err := f.db.QueryRow(ctx, `SELECT package_hash FROM plugin_artifacts WHERE plugin_id=$1`, b.plugin).Scan(&b.hash); err != nil {
		t.Fatal(err)
	}
	path := "/v1/groups/" + b.conversation + "/plugin-operations"
	id := groupUUID(t)
	body := regCanonical(regObject{"operation": "INSTALL", "pluginId": b.plugin, "expectedRevision": 0, "requestId": id, "confirmRetained": false,
		"target": lifeTarget{b.version, b.hash, "PUBLIC", []string{"event.message.created", "action.plugin_state"}}})
	submit := func(want int) regObject {
		req := httptest.NewRequest("POST", path, strings.NewReader(string(body)))
		req.SetPathValue("conversationId", b.conversation)
		req.Header.Set("Content-Type", "application/json")
		req.Header.Set("Authorization", "Bearer "+f.tokens[0])
		w := httptest.NewRecorder()
		d.lifecycleHTTP(w, req)
		if w.Code != want || w.Header().Get("Cache-Control") != "no-store" {
			t.Fatalf("command %d: %s", w.Code, w.Body.String())
		}
		var doc regObject
		if err := json.Unmarshal(w.Body.Bytes(), &doc); err != nil {
			t.Fatal(err)
		}
		return doc
	}
	submit(403) // Existing records cannot be adopted by an owner.
	f.exec("DELETE FROM plugin_instances WHERE plugin_id=$1", b.plugin)
	host := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		var run struct{ Token string }
		if err := json.NewDecoder(r.Body).Decode(&run); err != nil {
			t.Error(err)
			w.WriteHeader(500)
			return
		}
		req := httptest.NewRequest("POST", "/__wasm/claim", nil)
		req.Header.Set("Authorization", "Bearer "+run.Token)
		claim := httptest.NewRecorder()
		d.endpoint(claim, req)
		var data struct {
			Module    string
			Preflight struct{ OperationID string }
			Event     json.RawMessage
		}
		if claim.Code != 200 || json.Unmarshal(claim.Body.Bytes(), &data) != nil || data.Module == "" || data.Event != nil || data.Preflight.OperationID != id {
			t.Error("invalid preflight binding", claim.Code)
			w.WriteHeader(500)
			return
		}
		if err := json.NewEncoder(w).Encode(regObject{"outcome": "success"}); err != nil {
			t.Error(err)
		}
	}))
	defer host.Close()
	d.hostURL = host.URL
	send := func() string {
		v := sendFrame{RequestID: groupUUID(t)}
		v.Payload.ConversationID = b.conversation
		v.Payload.Content = textContent{Kind: "TEXT", Text: "source"}
		msg, err := f.s.commitMessage(ctx, f.claims[0], v)
		if err != nil {
			t.Fatal(err)
		}
		var event string
		if err = f.db.QueryRow(ctx, "SELECT event_id FROM outbox_events WHERE message_id=$1", msg.MessageID).Scan(&event); err != nil {
			t.Fatal(err)
		}
		return event
	}
	b.event = send()
	submit(200)
	submit(200)
	if n := f.count("SELECT count(*) FROM plugin_operations WHERE plugin_id=$1", b.plugin); n != 1 {
		t.Fatal("receipt count", n)
	}
	if _, ok, err := f.s.wasmClaim(ctx, b); err != nil || ok {
		t.Fatal("pre-install claim", ok, err)
	}
	b.event = send()
	if _, ok, err := f.s.wasmClaim(ctx, b); err != nil || !ok {
		t.Fatal("new claim", ok, err)
	}
	if _, ok, err := f.s.wasmClaim(ctx, b); err != nil || ok {
		t.Fatal("duplicate claim", ok, err)
	}
	// Cut the actual PostgreSQL CommandComplete at the durable acceptance
	// boundary. A second connection sees the very same pending operation.
	cfg := f.db.Config()
	cfg.MaxConns = 1
	cut := newGroupCommitCut()
	factory := cfg.ConnConfig.BuildFrontend
	cfg.ConnConfig.BuildFrontend = func(r io.Reader, w io.Writer) *pgproto3.Frontend {
		return factory(&groupCutReader{Reader: r, c: cut}, &groupCutWriter{Writer: w, c: cut})
	}
	interrupted := *f.s
	interrupted.db = groupPool(t, cfg)
	stopID := groupUUID(t)
	body = regCanonical(regObject{"operation": "DISABLE", "pluginId": b.plugin, "expectedRevision": 1, "requestId": stopID})
	d.core = &interrupted
	cut.arm()
	cut.unblock()
	if reply := submit(503); reply["error"].(regObject)["code"] != "LIFECYCLE_UNCONFIRMED" {
		t.Fatal(reply)
	}
	d.core = f.s
	if reply := submit(200); reply["progress"] != "DRAINING" || reply["revision"] != float64(2) {
		t.Fatal(reply)
	}
	if f.count("SELECT count(*) FROM plugin_operation_steps WHERE revision=2") != 1 {
		t.Fatal("replay changed pending transition")
	}
	call := guestCall{doc: regObject{"pluginId": b.plugin, "conversationId": b.conversation, "version": b.version}, action: "plugin_state", id: groupUUID(t), args: regObject{"key": "test", "op": "put", "value": true}}
	call.rawArgs = regCanonical(call.args)
	if reply, violation, err := f.s.wasmCall(ctx, b, call); err != nil || violation || reply["reason"] != "denied" {
		t.Fatal("paused write", reply, err)
	}
	if err := f.s.recordWasmResult(ctx, b, "success"); err != nil {
		t.Fatal(err)
	}
	if f.count("SELECT count(*) FROM plugin_lifecycle WHERE pending AND claim_event IS NULL") != 1 || f.count("SELECT count(*) FROM plugin_kv") != 0 || f.count("SELECT count(*) FROM wasm_action_attempts WHERE outcome='denied'") != 1 {
		t.Fatal("missing result reconciliation or write during pause")
	}
	accepted := &lifeOperation{d: d, actor: f.claims[0], group: b.conversation, plugin: b.plugin, id: stopID, expected: 1}
	if err := accepted.authorityLost(ctx); err != nil {
		t.Fatal(err)
	}
	if reply := submit(200); reply["progress"] != "RECOVERY_REQUIRED" {
		t.Fatal("lost authority did not leave an audited pause", reply)
	}
	if err := d.interrupted(ctx); err != nil {
		t.Fatal(err)
	}
	if err := d.operator(ctx, strings.Join([]string{b.actor, b.conversation, stopID}, ",")); err != nil {
		t.Fatal(err)
	}
	if reply := submit(200); reply["progress"] != "SUCCEEDED" || f.count("SELECT count(*) FROM plugin_subscriptions") != 0 {
		t.Fatal("failed to finish interrupted disable", reply)
	}

	// A revoked session at the Host callback is a confirmed refusal. It
	// cannot issue a module or be mistaken for an unconfirmed transport.
	f.exec("UPDATE sessions SET status='REVOKED',refresh_token_hash=NULL WHERE user_id=$1", b.actor)
	accepted.token = f.tokens[0]
	token := groupUUID(t)
	d.tokens[token] = &wasmInvocation{preflight: accepted}
	req := httptest.NewRequest("POST", "/__wasm/claim", nil)
	req.Header.Set("Authorization", "Bearer "+token)
	w := httptest.NewRecorder()
	d.endpoint(w, req)
	if w.Code != http.StatusNoContent || w.Body.Len() != 0 || d.tokens[token].claimed || d.tokens[token].refusal != "AUTH_SESSION_REVOKED" {
		t.Fatal("revoked preflight claim", w.Code)
	}
}

func TestLifecycleOldPackageLostAfterHealthCheck(t *testing.T) {
	ctx := context.Background()
	f := newGroupFixture(t, 2)
	f.friend(0, 1)
	b := wasmBinding{actor: f.users[0], conversation: f.create(0, 1).ConversationID, plugin: groupUUID(t), version: "1.0.0"}
	registerWasmTestArtifact(t, f, b, wasmTestSchemas(t))
	d := newWasmDispatcher(f.s)
	o := &lifeOperation{d: d, actor: f.claims[0], token: f.tokens[0], group: b.conversation,
		plugin: b.plugin, op: "UPGRADE", id: groupUUID(t), expected: 1}
	// Enter recovery after a rejected target and a committed snapshot.
	f.exec(`INSERT INTO plugin_operations(actor_id,conversation_id,request_id,plugin_id,revision,command)
 VALUES($1,$2,$3,$4,2,$5::jsonb)`, b.actor, b.conversation, o.id, b.plugin, string(regCanonical(regObject{
		"requestId": o.id, "pluginId": b.plugin, "operation": o.op, "expectedRevision": o.expected,
		"expectedPresentationRevision": nil, "target": lifeTarget{"1.0.1", strings.Repeat("a", 64), "PUBLIC", []string{"event.message.created"}},
	})))
	f.exec(`INSERT INTO plugin_lifecycle(conversation_id,plugin_id,revision,operation_revision,pending,snapshot)
 VALUES($1,$2,2,2,true,(`+lifeSnapshot+`))`, b.conversation, b.plugin)
	f.exec(`INSERT INTO plugin_operation_steps(conversation_id,plugin_id,revision,progress)
 VALUES($1,$2,2,'CHECKING')`, b.conversation, b.plugin)
	var hash string
	if err := f.db.QueryRow(ctx, "SELECT package_hash FROM plugin_artifacts WHERE plugin_id=$1", b.plugin).Scan(&hash); err != nil {
		t.Fatal(err)
	}
	host := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		var run struct{ Token string }
		if err := json.NewDecoder(r.Body).Decode(&run); err != nil {
			t.Error(err)
			w.WriteHeader(500)
			return
		}
		req := httptest.NewRequest("POST", "/__wasm/claim", nil)
		req.Header.Set("Authorization", "Bearer "+run.Token)
		claim := httptest.NewRecorder()
		d.endpoint(claim, req)
		if claim.Code != 200 {
			w.WriteHeader(claim.Code)
			return
		}
		// The real claim verified the old package. Remove only the fixture's
		// private copy before Core receives the successful Host result.
		if err := os.Remove(filepath.Join(registryDir(), hash)); err != nil {
			t.Error(err)
			w.WriteHeader(500)
			return
		}
		if err := json.NewEncoder(w).Encode(regObject{"outcome": "success"}); err != nil {
			t.Error(err)
		}
	}))
	defer host.Close()
	d.hostURL = host.URL
	stage, err := o.restore(ctx, "PREFLIGHT_BUSY")
	if err != nil || stage != "RECOVERY_REQUIRED" {
		t.Fatal("old package loss", stage, err)
	}
	if f.count(`SELECT count(*) FROM plugin_operation_steps s JOIN plugin_lifecycle l USING(conversation_id,plugin_id)
 JOIN plugin_instances i USING(conversation_id,plugin_id) WHERE l.pending AND i.active_version=$1
 AND l.snapshot->>'version'=$1 AND s.revision=l.operation_revision AND s.progress='RECOVERY_REQUIRED'
 AND s.reason='PREFLIGHT_BUSY+OLD_HEALTH_REGISTRY_CONTENT_DAMAGED'`, b.version) != 1 {
		t.Fatal("lost the original failure, old pair, snapshot or pause")
	}
	// An independent recheck now fails before handoff. The private 204
	// must carry no payload and must not erase the local cause.
	if outcome, err := o.preflight(ctx, true); err != nil || outcome != "REGISTRY_CONTENT_DAMAGED" {
		t.Fatal("damaged preflight claim", outcome, err)
	}
}
