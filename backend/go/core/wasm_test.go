package core

import (
	"context"
	"crypto/ed25519"
	"crypto/rand"
	"encoding/base64"
	"encoding/json"
	"fmt"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"reflect"
	"strings"
	"sync/atomic"
	"testing"
	"time"
)

func wasmTestSchemas(t *testing.T) regSchemas {
	t.Helper()
	dir, err := filepath.Abs("../../../contracts/plugin-api")
	if err != nil {
		t.Fatal(err)
	}
	t.Setenv("IM_REGISTRY_SCHEMAS", dir)
	schemas, err := registrySchemas()
	if err != nil {
		t.Fatal(err)
	}
	return schemas
}

func TestWasmStorageRange(t *testing.T) {
	var fixture struct {
		Inputs map[string]struct{ ArgsJSON, SQLState, StorageAs string }
	}
	raw, err := os.ReadFile("../../../contracts/fixtures/wasm-guest-v1/action-storage.json")
	if err != nil {
		t.Fatal(err)
	}
	if err = json.Unmarshal(raw, &fixture); err != nil {
		t.Fatal(err)
	}
	for name, sample := range fixture.Inputs {
		t.Run(name, func(t *testing.T) {
			_, ok := wasmObject([]byte(sample.ArgsJSON))
			if !ok {
				t.Fatal("valid mailbox arguments rejected")
			}
			_, ok = storageJSON([]byte(sample.ArgsJSON))
			if ok != (sample.SQLState == "" || sample.StorageAs != "") {
				t.Fatal("wrong native storage range")
			}
		})
	}
	for _, bad := range []string{`{"a":{"b":1,"b":2}}`, `{"a":[{"b":1,"\u0062":2}]}`, `{"x":"\ud83c"}`, `{"x":"\udc00"}`, `{"x":[1}`, `{"x":[1,]}`, `{"x":`, `{"x":{}}{}`} {
		if _, ok := wasmObject([]byte(bad)); ok {
			t.Fatalf("accepted malformed document %q", bad)
		}
	}
}

func TestWasmNestedActionValue(t *testing.T) {
	schemas := wasmTestSchemas(t)
	const call = `{"apiVersion":"1.0","type":"action","action":"plugin_state","requestId":"00000000-0000-4000-8000-000000000001","pluginId":"00000000-0000-4000-8000-000000000002","version":"1","conversationId":"00000000-0000-4000-8000-000000000003"}`
	// One offline mailbox. Only parsing and storage classification are exercised.
	prefix := `{"op":"put","key":"x","value":` + strings.Repeat("[", 10001)
	suffix := strings.Repeat("]", 10001) + "}"
	for _, test := range []struct{ leaf, normalized string }{
		{`{"a":"\u0000"}`, ""},
		{`{"a":[10e-16384, -0e999999999999]}`, `{"a":[1e-16383, 0]}`},
	} {
		raw := []byte(`{"args":` + prefix + test.leaf + suffix + `,"call":` + call + `}`)
		req, ok := parseGuestCall(raw, schemas)
		if !ok {
			t.Fatal("valid plugin_state request rejected")
		}
		args, ok := storageJSON(req.rawArgs)
		if ok != (test.normalized != "") || ok && args != prefix+test.normalized+suffix {
			t.Fatal("wrong classification or lossless number normalization")
		}
	}
}

func registerWasmTestArtifact(t *testing.T, f *groupFixture, b wasmBinding, schemas regSchemas) {
	t.Helper()
	raw, err := os.ReadFile("../../../contracts/fixtures/registry/golden.json")
	if err != nil {
		t.Fatal(err)
	}
	var fixtures struct {
		Positive []struct {
			Name    string
			Request json.RawMessage
		}
	}
	if err = json.Unmarshal(raw, &fixtures); err != nil {
		t.Fatal(err)
	}
	var req regObject
	for _, row := range fixtures.Positive {
		if row.Name == "business" {
			if err = json.Unmarshal(row.Request, &req); err != nil {
				t.Fatal(err)
			}
		}
	}
	pkg := req["package"].(regObject)
	m := pkg["manifest"].(regObject)
	pub, private, err := ed25519.GenerateKey(rand.Reader)
	if err != nil {
		t.Fatal(err)
	}
	perms := []string{"event.message.created", "action.plugin_state", "action.send_message", "query.members", "query.messages", "query.conversation", "query.friendship", "ui.panel", "action.ui"}
	m["pluginId"], m["version"], m["signerKey"] = b.plugin, b.version, base64.StdEncoding.EncodeToString(pub)
	m["permissions"], m["capabilities"] = perms, []string{"events", "queries", "actions", "ui"}
	sig := ed25519.Sign(private, regCanonical(regObject{"manifest": m, "files": pkg["files"]}))
	pkg["signature"] = base64.StdEncoding.EncodeToString(sig)
	req["requestId"], req["packageHash"] = groupUUID(t), digest(regCanonical(pkg))
	parsed, err := registryJSON(regCanonical(req))
	if err != nil {
		t.Fatal(err)
	}
	req = parsed.(regObject)
	if !schemas.valid("Register", req) {
		t.Fatal("invalid test registration")
	}
	f.exec(`INSERT INTO registry_keys(public_key) VALUES($1)`, []byte(pub))
	f.exec(`INSERT INTO registry_publishers(plugin_id,publisher_id,public_key) VALUES($1,$2,$3)`, b.plugin, f.users[0], []byte(pub))
	// The scoped bridge consumes an independently verifiable, persisted package.
	packageData, err := verifyRegistry(req, schemas)
	if err != nil {
		t.Fatal(err)
	}
	volume := t.TempDir()
	t.Setenv("IM_REGISTRY_VOLUME", volume)
	if err = os.WriteFile(filepath.Join(volume, packageData.hash), packageData.raw, 0600); err != nil {
		t.Fatal(err)
	}
	f.exec(`INSERT INTO plugin_artifacts(plugin_id,version,package_hash,backend_hash,renderer_hash,manifest,status,registry_format,execution_type,publisher_id,signer_key,validator_version)
 VALUES($1,$2,$3,$4,$5,$6::jsonb,'VERIFIED','2.0','BUSINESS',$7,$8,'registry-2.0.0')`, b.plugin, b.version, packageData.hash, packageData.backend, packageData.renderer, string(regCanonical(packageData.m)), f.users[0], []byte(pub))
	f.exec(`INSERT INTO registry_version_access(plugin_id,version,publisher_id,approved_by) VALUES($1,$2,$3,$4)`, b.plugin, b.version, f.users[0], f.users[1])
	f.exec(`INSERT INTO registry_grants(actor_id,conversation_id,plugin_id,version,purpose,granted,invited,consented)
 VALUES($1,$2,$3,$4,'PUBLIC',true,false,false),($1,$2,$3,$4,'TEST',true,true,true)`, b.actor, b.conversation, b.plugin, b.version)
	grant := regCanonical(regObject{"grantFormat": "1", "purpose": "PUBLIC", "permissions": perms, "pluginVersion": b.version})
	f.exec(`INSERT INTO plugin_instances(conversation_id,plugin_id,active_version,grants,status) VALUES($1,$2,$3,$4::jsonb,'ENABLED')`, b.conversation, b.plugin, b.version, string(grant))
}

func TestWasmDispatchKnownOutcomes(t *testing.T) {
	ctx := context.Background()
	f := newGroupFixture(t, 2)
	f.friend(0, 1)
	b := wasmBinding{actor: f.users[0], conversation: f.create(0, 1).ConversationID, plugin: groupUUID(t), version: "1.0.0"}
	registerWasmTestArtifact(t, f, b, wasmTestSchemas(t))
	send := func() {
		frame := sendFrame{RequestID: groupUUID(t)}
		frame.Payload.ConversationID = b.conversation
		frame.Payload.Content = textContent{Kind: "TEXT", Text: "committed source"}
		if _, err := f.s.commitMessage(ctx, f.claims[0], frame); err != nil {
			t.Fatal(err)
		}
	}
	d := newWasmDispatcher(f.s)
	var attempts atomic.Int32
	// Exercise the real token claim, including artifact verification and source
	// binding. The Host stub controls which trusted outcome the scanner observes.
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
		var data struct{ Module string }
		// The Registry business vector exports only echo, without the guest ABI.
		if claim.Code != 200 || json.Unmarshal(claim.Body.Bytes(), &data) != nil ||
			data.Module != "AGFzbQEAAAABBQFgAAF/AwIBAAcIAQRlY2hvAAAKBgEEAEEqCw==" {
			t.Error("expected the verified Registry module", claim.Code)
			w.WriteHeader(500)
			return
		}
		switch attempts.Add(1) {
		case 1:
			w.WriteHeader(503)
		case 2:
			fmt.Fprint(w, `{"outcome":"unknown"}`)
		case 3:
			fmt.Fprint(w, `{"outcome":"invalid"}`)
		default:
			fmt.Fprint(w, `{"outcome":"incompatible"}`)
		}
	}))
	defer host.Close()
	d.hostURL = host.URL
	rescan := func(want int32) {
		t.Helper()
		if event, _ := d.scan(ctx, "", ""); event == "" {
			t.Fatal("scan did not visit the committed source")
		}
		deadline := time.Now().Add(10 * time.Second)
		for {
			d.mu.Lock()
			idle := len(d.running) == 0
			d.mu.Unlock()
			if idle {
				break
			}
			if time.Now().After(deadline) {
				t.Fatal("delivery did not finish")
			}
			time.Sleep(time.Millisecond)
		}
		if got := attempts.Load(); got != want {
			t.Fatalf("Host saw %d attempts, want %d", got, want)
		}
	}
	send()
	rescan(1)
	rescan(2)
	rescan(3)
	rescan(3) // invalid suppresses only this invocation.
	send()
	rescan(4)
	send()
	rescan(4) // incompatible covers even a new event for the same artifact.
	rescan(4)
	if n := f.count("SELECT count(*) FROM wasm_execution_results WHERE plugin_id=$1", b.plugin); n != 0 {
		t.Fatal("unexpected durable completion or resource violation", n)
	}
}
func TestWasmTransactionAndRevocation(t *testing.T) {
	ctx := context.Background()
	f := newGroupFixture(t, 3)
	f.friend(0, 1)
	f.friend(1, 2)
	group := f.create(0, 1)
	add := groupRequest{groupUUID(t), []string{f.users[2]}}
	for i := 0; i < 2; i++ {
		if _, err := f.change(1, add, group.ConversationID); err != nil {
			t.Fatal(err)
		}
	}
	if n := f.count(`SELECT count(*) FROM wasm_event_sources s JOIN outbox_events o USING(event_id)
 WHERE s.conversation_id=$1 AND s.actor_id=$2 AND o.payload->>'memberId'=$3`, group.ConversationID, f.users[1], f.users[2]); n != 1 {
		t.Fatal("incorrect logical member attribution", n)
	}
	b := wasmBinding{conversation: group.ConversationID, actor: f.users[0], plugin: groupUUID(t), version: "1.0.0", kind: "message.created"}
	send := sendFrame{RequestID: groupUUID(t)}
	send.Payload.ConversationID = b.conversation
	send.Payload.Content = textContent{Kind: "TEXT", Text: "source"}
	msg, err := f.s.commitMessage(ctx, f.claims[0], send)
	if err != nil {
		t.Fatal(err)
	}
	if _, err = f.s.commitMessage(ctx, f.claims[0], send); err != nil {
		t.Fatal(err)
	}
	if err = f.db.QueryRow(ctx, `SELECT s.event_id FROM wasm_event_sources s JOIN outbox_events o USING(event_id)
 WHERE s.conversation_id=$1 AND s.actor_id=$2 AND o.message_id=$3`, b.conversation, b.actor, msg.MessageID).Scan(&b.event); err != nil {
		t.Fatal(err)
	}
	schemas := wasmTestSchemas(t)
	registerWasmTestArtifact(t, f, b, schemas)
	reply, allowed, err := f.s.wasmClaim(ctx, b)
	if err != nil || !allowed || len(reply["module"].([]byte)) == 0 {
		t.Fatal("module claim", allowed, err)
	}
	storedGrant := ""
	if err = f.db.QueryRow(ctx, "SELECT grants::text FROM plugin_instances WHERE conversation_id=$1 AND plugin_id=$2", b.conversation, b.plugin).Scan(&storedGrant); err != nil {
		t.Fatal(err)
	}
	f.exec("UPDATE plugin_instances SET grants='{}' WHERE conversation_id=$1 AND plugin_id=$2", b.conversation, b.plugin)
	if ok, err := f.s.canDispatch(ctx, b); err != nil || ok {
		t.Fatal("old grant", ok, err)
	}
	f.exec("UPDATE plugin_instances SET grants=$3 WHERE conversation_id=$1 AND plugin_id=$2", b.conversation, b.plugin, storedGrant)
	call := guestCall{doc: regObject{"pluginId": b.plugin, "version": b.version, "conversationId": b.conversation}, action: "send_message", id: "ABCDABCD-ABCD-4000-8000-ABCDABCDABCD"}
	setText := func(text string) {
		call.args = regObject{"text": text}
		call.rawArgs = regCanonical(call.args)
	}
	setText("accepted")
	invoke := func(c guestCall) regObject {
		r, v, e := f.s.wasmCall(ctx, b, c)
		if e != nil || v {
			t.Fatal(r, v, e)
		}
		return r
	}
	result := invoke(call)
	if result["type"] != "action.committed" || result["requestId"] != call.id {
		t.Fatal("expected receipt to echo request ID", result)
	}
	call.id = strings.ToLower(call.id)
	replay := invoke(call)
	result["requestId"] = call.id
	if len(result) != 4 || result["messageId"] == nil || result["seq"] == nil || !reflect.DeepEqual(replay, result) {
		t.Fatal("expected one message and a receipt echoing the replay request ID", replay)
	}
	setText("different")
	if invoke(call)["reason"] != "conflict" {
		t.Fatal("receipt content conflict")
	}
	f.exec("UPDATE registry_grants SET granted=false WHERE actor_id=$1 AND plugin_id=$2 AND purpose='PUBLIC'", b.actor, b.plugin)
	if ok, err := f.s.canDispatch(ctx, b); err != nil || ok {
		t.Fatal("revoked PUBLIC with remaining TEST", ok, err)
	}
	setText("a\x00b")
	if invoke(call)["reason"] != "denied" {
		t.Fatal("current authority takes precedence")
	}
	f.exec("UPDATE registry_grants SET granted=true WHERE actor_id=$1 AND plugin_id=$2 AND purpose='PUBLIC'", b.actor, b.plugin)
	if invoke(call)["reason"] != "invalid" || invoke(call)["reason"] != "invalid" {
		t.Fatal("unrepresentable input must precede receipt lookup")
	}
	if n := f.count("SELECT count(*) FROM wasm_action_attempts WHERE plugin_id=$1", b.plugin); n != 6 {
		t.Fatalf("got %d attempts", n)
	}
	// Read the put value and receipt arguments through PostgreSQL's JSONB
	// operators, including JSON null and a replay with equivalent decimals.
	stateDoc := regObject{"apiVersion": "1.0", "type": "action", "pluginId": b.plugin, "version": b.version, "conversationId": b.conversation, "requestId": groupUUID(t), "action": "plugin_state"}
	put := func(value string) regObject {
		raw := []byte(`{"call":` + string(regCanonical(stateDoc)) + `,"args":{"op":"put","key":"saved","value":` + value + `}}`)
		req, ok := parseGuestCall(raw, schemas)
		if !ok {
			t.Fatal("invalid test put")
		}
		return invoke(req)
	}
	if put(`{"amount":1.200,"other":null}`)["type"] != "action.committed" ||
		put(`{"other":null,"amount":12e-1}`)["type"] != "action.committed" {
		t.Fatal("equivalent plugin state replay failed")
	}
	if n := f.count(`SELECT count(*) FROM plugin_kv WHERE plugin_id=$1 AND key='saved' AND value='{"other":null,"amount":1.2}'::jsonb`, b.plugin); n != 1 {
		t.Fatal("incorrect persisted put value")
	}
	q := guestCall{doc: call.doc, query: "members", size: 1}
	page := invoke(q)
	if page["hasMore"] != true {
		t.Fatal("expected bounded members page", page)
	}
	q.token = page["nextPageToken"].(string)
	if next := invoke(q); next["nextPageToken"] == q.token {
		t.Fatal("cursor did not advance")
	}
	for i := 0; i < 3; i++ {
		if i > 0 {
			send.RequestID = groupUUID(t)
			m, err := f.s.commitMessage(ctx, f.claims[0], send)
			if err != nil {
				t.Fatal(err)
			}
			if err = f.db.QueryRow(ctx, "SELECT event_id FROM outbox_events WHERE message_id=$1", m.MessageID).Scan(&b.event); err != nil {
				t.Fatal(err)
			}
		}
		if err = f.s.recordWasmResult(ctx, b, "limit"); err != nil {
			t.Fatal(err)
		}
		if _, allowed, err := f.s.wasmClaim(ctx, b); err != nil || allowed {
			t.Fatal("a stale scan reclaimed a confirmed invocation", allowed, err)
		}
		if err = f.s.recordWasmResult(ctx, b, "limit"); err != nil {
			t.Fatal(err)
		}
	}
	if n := f.count("SELECT count(*) FROM plugin_instances WHERE plugin_id=$1 AND status='AUTO_DISABLED' AND consecutive_violations=3", b.plugin); n != 1 {
		t.Fatal("incorrect circuit breaker")
	}
	if n := f.count("SELECT count(*) FROM user_sync_events WHERE user_id=$1 AND event_type='plugin.changed' AND payload->>'subjectId'=$2", f.users[0], b.conversation); n != 1 {
		t.Fatal("incorrect Owner notification")
	}
}
