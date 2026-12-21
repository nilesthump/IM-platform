package core

import (
	"context"
	"encoding/json"
	"errors"
	"github.com/jackc/pgx/v5/pgproto3"
	"io"
	"maps"
	"net/http"
	"net/http/httptest"
	"os"
	"slices"
	"strings"
	"testing"
	"time"
)

func pollFixture(t *testing.T, file string) regObject {
	t.Helper()
	raw, err := os.ReadFile("../../../contracts/fixtures/" + file + ".json")
	if err != nil {
		t.Fatal(err)
	}
	obj, err := registryJSON(raw)
	if err != nil {
		t.Fatal(err)
	}
	return obj.(regObject)
}

func TestPollRegistrationAndMailbox(t *testing.T) {
	s := wasmTestSchemas(t)
	r := pollFixture(t, "registry/poll-v2.2")
	for _, key := range []string{"request", "withSurface"} {
		req := r[key].(regObject)
		if !s.validRegistration(req) {
			t.Fatal("invalid registration", key)
		}
		p, err := verifyRegistry(req, s)
		if err != nil || p.format != "2.2" || p.backend == nil || p.validator != "registry-2.2.0" {
			t.Fatal(key, err)
		}
		if key == "request" && string(regCanonical(p.receipt())) != string(regCanonical(r["receipt"])) {
			t.Fatal("wrong receipt")
		}
		p.m["executionType"] = "CUSTOM_UI"
		if s.validRegistration(req) {
			t.Fatal("2.2 UI accepted")
		}
	}
	t.Setenv("IM_REGISTRY_21_WRITES", "true")
	t.Setenv("IM_REGISTRY_22_WRITES", "")
	if on, err := writesEnabled("2.2"); on || err != nil {
		t.Fatal("2.1 enabled 2.2 writes", err)
	}
	vectors := pollFixture(t, "group/poll")
	for _, key := range []string{"create", "count"} {
		req := vectors[key].(regObject)
		if _, ok := parsePollCall(regCanonical(req), s); !ok {
			t.Fatal("rejected valid", key)
		}
		if _, ok := parseGuestCall(regCanonical(req), s); ok {
			t.Fatal("new operation on old ABI")
		}
		req["call"].(regObject)["apiVersion"] = "1.0"
		if _, ok := parsePollCall(regCanonical(req), s); ok {
			t.Fatal("old format accepted")
		}
		req["call"].(regObject)["apiVersion"] = "1.1"
		args := req["args"].(regObject)
		if key == "create" {
			args["options"] = []string{"same", "same"}
		} else {
			args["choice"] = json.Number("1.00000000000000000001")
		}
		if _, ok := parsePollCall(regCanonical(req), s); ok {
			t.Fatal("invalid arguments accepted")
		}
	}
}

// Drop the actual CommandComplete after the server has committed, using
// exactly one disposable connection. The normal pool resolves the outcome.
func pollCommitCut(t *testing.T, f *groupFixture) *authService {
	t.Helper()
	cfg := f.db.Config()
	cfg.MaxConns = 1
	cut := newGroupCommitCut()
	factory := cfg.ConnConfig.BuildFrontend
	cfg.ConnConfig.BuildFrontend = func(r io.Reader, w io.Writer) *pgproto3.Frontend {
		return factory(&groupCutReader{Reader: r, c: cut}, &groupCutWriter{Writer: w, c: cut})
	}
	s := *f.s
	s.db = groupPool(t, cfg)
	cut.arm()
	cut.unblock()
	return &s
}

func TestPollDeniedVoteAndSessionReplacement(t *testing.T) {
	ctx, cancel := context.WithTimeout(context.Background(), 30*time.Second)
	defer cancel()
	f := newGroupFixture(t, 1)
	actor := f.claims[0]
	group, message, request := groupUUID(t), groupUUID(t), groupUUID(t)
	path := "/v1/groups/" + group + "/messages/" + message + "/poll"
	body := groupBody(t, regObject{"requestId": request, "choice": 0})
	vote := func() *httptest.ResponseRecorder {
		return f.request("POST", path, body, f.tokens[0], "application/json")
	}

	// Pause a missing-poll denial immediately before the audit FK check.
	guard, err := f.db.Begin(ctx)
	if err != nil {
		t.Fatal(err)
	}
	defer func() {
		var cleanup error
		groupRollback(ctx, guard, &cleanup)
		if cleanup != nil {
			t.Error(cleanup)
		}
	}()
	if _, err = guard.Exec(ctx, `LOCK TABLE poll_vote_attempts IN SHARE MODE`); err != nil {
		t.Fatal(err)
	}
	response := make(chan *httptest.ResponseRecorder, 1)
	go func() { response <- vote() }()
	voter := f.waitBlocked(guard.Conn().PgConn().PID())

	// Login must wait on the actor before it can lock the same Session.
	login := make(chan error, 1)
	go func() {
		_, _, _, _, err := f.s.newSession(ctx, actor.UserID, clientInput{ClientType: actor.ClientType, DeviceID: "replacement"})
		login <- err
	}()
	f.waitBlocked(voter)
	if err = guard.Commit(ctx); err != nil {
		t.Fatal(err)
	}
	if err = <-login; err != nil {
		t.Fatal(err)
	}
	groupCode(t, <-response, 403, "AUTHORIZATION_DENIED")
	if f.count(`SELECT count(*) FROM sessions WHERE user_id=$1 AND client_type=$2 AND status='ACTIVE'
		AND session_id<>$3 AND session_epoch=$4`, actor.UserID, actor.ClientType, actor.SessionID, actor.SessionEpoch+1) != 1 {
		t.Fatal("replacement did not rotate the active slot exactly once")
	}
	groupCode(t, vote(), 401, "AUTH_SESSION_EPOCH_STALE")
	if f.count("SELECT count(*) FROM poll_vote_attempts") != 1 ||
		f.count(`SELECT count(*) FROM poll_vote_attempts WHERE actor_id=$1 AND conversation_id=$2 AND message_id=$3
			AND request_id=$4 AND outcome='denied'`, actor.UserID, group, message, request) != 1 ||
		f.count("SELECT count(*) FROM poll_votes") != 0 ||
		f.count("SELECT count(*) FROM outbox_events WHERE event_type='poll.vote'") != 0 {
		t.Fatal("only the original authenticated denial should be audited, without a ballot or vote event")
	}
}

func TestPollLifecycleAndVotes(t *testing.T) {
	ctx := context.Background()
	f := newGroupFixture(t, 3)
	f.friend(0, 1)
	group := f.create(0, 1).ConversationID
	schemas := wasmTestSchemas(t)
	req := pollFixture(t, "registry/poll-v2.2")["withSurface"].(regObject)
	p, err := verifyRegistry(req, schemas)
	if err != nil {
		t.Fatal(err)
	}
	t.Setenv("IM_REGISTRY_VOLUME", t.TempDir())
	t.Setenv("IM_REGISTRY_22_WRITES", "true")
	f.exec("INSERT INTO registry_keys(public_key) VALUES($1)", p.key)
	f.exec("INSERT INTO registry_publishers(plugin_id,publisher_id,public_key) VALUES($1,$2,$3)", p.plugin, f.users[0], p.key)
	register := func() {
		t.Helper()
		if _, e := f.s.regRegister(ctx, f.tokens[0], f.claims[0], req, schemas); e != nil {
			t.Fatal(e)
		}
	}
	register()
	t.Setenv("IM_REGISTRY_22_WRITES", "false")
	register()
	f.exec("INSERT INTO registry_version_access(plugin_id,version,publisher_id,approved_by) VALUES($1,$2,$3,$4)", p.plugin, p.version, f.users[0], f.users[1])
	for _, actor := range f.users {
		f.exec(`INSERT INTO registry_grants(actor_id,conversation_id,plugin_id,version,purpose,granted,invited,consented)
   VALUES($1,$2,$3,$4,'PUBLIC',true,false,false)`, actor, group, p.plugin, p.version)
	}
	// Exercise Core's real package verification, install, claim and settlement.
	// The supervisor stub acknowledges preflight only. Execution is tested over TLS.
	d := newWasmDispatcher(f.s)
	host := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		var run struct{ Token string }
		if err := json.NewDecoder(r.Body).Decode(&run); err != nil {
			t.Error(err)
			w.WriteHeader(500)
			return
		}
		request := httptest.NewRequest("POST", "/__wasm/claim", nil)
		request.Header.Set("Authorization", "Bearer "+run.Token)
		reply := httptest.NewRecorder()
		d.endpoint(reply, request)
		var claim regObject
		if reply.Code != 200 || json.Unmarshal(reply.Body.Bytes(), &claim) != nil || !wasmKeys(claim, "preflight", "module") {
			t.Error("bad preflight")
			w.WriteHeader(500)
			return
		}
		if err := json.NewEncoder(w).Encode(regObject{"outcome": "success"}); err != nil {
			t.Error(err)
		}
	}))
	defer host.Close()
	d.hostURL = host.URL
	target := regObject{"version": p.version, "packageHash": p.hash, "purpose": "PUBLIC", "permissions": p.m["permissions"]}
	life := func(op string, revision int) {
		t.Helper()
		cmd := regObject{"requestId": groupUUID(t), "operation": op, "pluginId": p.plugin, "expectedRevision": json.Number(string(regCanonical(revision)))}
		if op != "DISABLE" {
			cmd["target"] = regObject{"version": p.version, "packageHash": p.hash, "purpose": "PUBLIC", "permissions": target["permissions"]}
		}
		if op == "INSTALL" {
			cmd["confirmRetained"] = false
		}
		o := lifeOperation{d: d, actor: f.claims[0], token: f.tokens[0], group: group}
		if err := o.parse(cmd); err != nil {
			t.Fatal(err)
		}
		if result, err := o.submit(ctx); err != nil || result.(regObject)["progress"] != "SUCCEEDED" {
			t.Fatal(result, err)
		}
	}
	life("INSTALL", 0)
	if f.count("SELECT count(*) FROM plugin_instances WHERE grants->>'grantFormat'='3'") != 1 {
		t.Fatal("incorrect grant")
	}
	b := wasmBinding{conversation: group, actor: f.users[0], plugin: p.plugin, version: p.version, kind: "message.created", format: "2.2", hash: p.hash}
	claim := func() {
		t.Helper()
		doc, allowed, err := f.s.wasmClaim(ctx, b)
		if err != nil || !allowed || !wasmKeys(doc, "module", "pollEvent") {
			t.Fatal("claim", allowed, err)
		}
	}
	vectors := pollFixture(t, "group/poll")
	action := func(key string, args regObject) guestCall {
		t.Helper()
		call := vectors[key].(regObject)["call"].(regObject)
		call["conversationId"], call["requestId"], call["version"] = group, b.event, b.version
		c, ok := parsePollCall(regCanonical(regObject{"call": call, "args": args}), schemas)
		if !ok {
			t.Fatal("bad action", key)
		}
		return c
	}
	invoke := func(c guestCall, want string) regObject {
		t.Helper()
		out, violation, e := f.s.wasmCall(ctx, b, c)
		if e != nil || violation != (want == "limit") || (want == "" && out["type"] != "action.committed") || (want != "" && out["reason"] != want) {
			t.Fatal("action", want, out, e)
		}
		return out
	}
	finish := func() {
		t.Helper()
		if err := f.s.recordWasmResult(ctx, b, "success"); err != nil {
			t.Fatal(err)
		}
	}
	beginPublication := func() guestCall {
		t.Helper()
		b.kind = "message.created"
		frame := sendFrame{RequestID: groupUUID(t)}
		frame.Payload.ConversationID = group
		frame.Payload.Content = textContent{Kind: "TEXT", Text: "/poll 午餐"}
		src, err := f.s.commitMessage(ctx, f.claims[0], frame)
		if err != nil {
			t.Fatal(err)
		}
		if err = f.db.QueryRow(ctx, "SELECT event_id FROM outbox_events WHERE message_id=$1", src.MessageID).Scan(&b.event); err != nil {
			t.Fatal(err)
		}
		claim()
		return action("create", vectors["create"].(regObject)["args"].(regObject))
	}
	create := beginPublication()
	otherVersion := create
	otherVersion.doc = regObject{"pluginId": b.plugin, "version": "2.0.0", "conversationId": group}
	invoke(otherVersion, "denied")
	id := invoke(create, "")["messageId"].(string)
	if invoke(create, "")["messageId"] != id {
		t.Fatal("creation replay changed message")
	}
	finish()
	if f.count("SELECT count(*) FROM messages WHERE kind='PLUGIN'") != 1 || f.count("SELECT count(*) FROM wasm_event_sources s JOIN outbox_events o USING(event_id) WHERE o.message_id=$1", id) != 0 {
		t.Fatal("recursive delivery")
	}
	var projected storedMessage
	ref, err := scanHistory(f.db.QueryRow(ctx, historySelect+" AND m.server_message_id=$2", group, id), &projected)
	if err != nil || ref["rendererRef"] != p.renderer || projected.Content.Text != create.args["fallbackText"] || projected.Seq != 2 ||
		f.count("SELECT count(*) FROM outbox_events WHERE message_id=$1 AND payload=$2::jsonb", id, string(regCanonical(createdMessage(projected)))) != 1 {
		t.Fatal("fallback or reference", err)
	}
	frame := sendFrame{RequestID: projected.RequestID}
	frame.Payload.ConversationID, frame.Payload.Content = group, projected.Content
	var refusal apiError
	if _, err = f.s.commitMessage(ctx, f.claims[0], frame); !errors.As(err, &refusal) || refusal.Code != "MESSAGE_REQUEST_CONFLICT" {
		t.Fatal("PLUGIN replayed as TEXT", err)
	}

	path := "/v1/groups/" + group + "/messages/" + id + "/poll"
	get := func(actor int, status int, own string, count string) regObject {
		t.Helper()
		w := f.request("GET", path+"?requestId="+groupUUID(t), "", f.tokens[actor], "")
		if w.Code != status || w.Header().Get("Cache-Control") != "no-store" {
			t.Fatal(w.Code, w.Body.String())
		}
		var data regObject
		if err := json.Unmarshal(w.Body.Bytes(), &data); err != nil {
			t.Fatal(err)
		}
		if status == 200 && (!wasmKeys(data, slices.Collect(maps.Keys(vectors["before"].(regObject)))...) || data["ownVote"] != own || string(regCanonical(data["counts"])) != count || data["canVote"] != (own == "NONE")) {
			t.Fatal(data)
		}
		return data
	}
	before := get(1, 200, "NONE", "[0,0]")
	get(2, 403, "", "")
	bind := surfaceBinding{actor: f.claims[1], group: group, message: id, request: groupUUID(t), plugin: p.plugin, version: p.version, renderer: p.renderer, hash: p.hash, purpose: "PUBLIC", revision: 1}
	render := surfaceDelivery{auth: f.s}
	file := surfaceFile{p.renderer, "script"}
	if bytes, err := render.check(ctx, &bind, f.tokens[1], &file); err != nil || len(bytes) == 0 {
		t.Fatal("message renderer", err)
	}
	if bytes, err := render.check(ctx, &bind, f.tokens[1], &surfaceFile{*p.backend, "script"}); err != nil || len(bytes) != 0 {
		t.Fatal("backend exposed", err)
	}
	bind.message = ""
	if _, err := render.check(ctx, &bind, f.tokens[1], &file); err == nil {
		t.Fatal("message authority granted surface")
	}
	if _, err = f.s.updatePresentation(ctx, f.tokens[0], f.claims[0], group, groupUUID(t), presentationUpdate{plugin: &p.plugin, version: &p.version}); err != nil {
		t.Fatal(err)
	}
	if bytes, err := render.check(ctx, &bind, f.tokens[1], &file); err != nil || len(bytes) == 0 {
		t.Fatal("business surface", err)
	}
	bind.message = id
	bind.revision++
	if _, err := render.check(ctx, &bind, f.tokens[1], &file); err == nil {
		t.Fatal("stale message load")
	}
	if before["pluginId"] != p.plugin {
		t.Fatal("incorrect projection")
	}
	vote := func(actor int, rid string, choice int) int {
		data := string(regCanonical(regObject{"requestId": rid, "choice": choice}))
		return f.request("POST", path, data, f.tokens[actor], "application/json").Code
	}
	rid := groupUUID(t)
	f.exec(`CREATE FUNCTION no_audit() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'no audit'; END $$;
 CREATE CONSTRAINT TRIGGER reject_vote AFTER INSERT ON poll_vote_attempts DEFERRABLE INITIALLY DEFERRED FOR EACH ROW EXECUTE FUNCTION no_audit()`)
	if vote(1, rid, 1) != 500 || f.count("SELECT count(*) FROM poll_votes") != 0 {
		t.Fatal("deferred audit failure committed")
	}
	f.exec("DROP TRIGGER reject_vote ON poll_vote_attempts")
	results := make(chan int, 4)
	for range 4 {
		go func() { results <- vote(1, rid, 1) }()
	}
	for range 4 {
		if code := <-results; code != 200 {
			t.Fatal(code)
		}
	}
	if vote(1, rid, 0) != 409 || vote(1, groupUUID(t), 1) != 409 || vote(2, rid, 1) != 403 {
		t.Fatal("missing refusal")
	}
	for outcome, n := range map[string]int{"accepted": 1, "replayed": 3, "conflict": 2, "denied": 1} {
		if f.count("SELECT count(*) FROM poll_vote_attempts WHERE outcome=$1", outcome) != n {
			t.Fatal(outcome)
		}
	}
	if f.count("SELECT count(*) FROM outbox_events WHERE event_type='poll.vote' AND payload='{}' AND message_id IS NULL") != 1 {
		t.Fatal("wrong private source")
	}
	get(1, 200, "ACCEPTED", "[0,0]")
	b.actor, b.kind = f.users[1], "poll.vote"
	if err = f.db.QueryRow(ctx, "SELECT event_id FROM poll_votes WHERE actor_id=$1", b.actor).Scan(&b.event); err != nil {
		t.Fatal(err)
	}
	claim()
	ballot := regObject{"messageId": id, "choice": 1}
	count := action("count", ballot)
	invoke(action("count", regObject{"messageId": id, "choice": 0}), "conflict")
	forged := count
	forged.id = groupUUID(t)
	invoke(forged, "denied")
	f.exec("UPDATE registry_grants SET granted=false WHERE actor_id=$1", b.actor)
	invoke(count, "denied")
	if vote(1, rid, 1) != 403 {
		t.Fatal("authorized revoked replay")
	}
	f.exec("UPDATE registry_grants SET granted=true WHERE actor_id=$1", b.actor)
	key := "poll/" + id + "/" + b.actor
	f.exec("INSERT INTO plugin_kv VALUES($1,$2,$3,'0',1)", group, p.plugin, key)
	invoke(count, "conflict")
	f.exec("DELETE FROM plugin_kv")
	f.exec("INSERT INTO plugin_kv VALUES($1,$2,'full',to_jsonb(repeat('a',4194304)),1)", group, p.plugin)
	invoke(count, "limit")
	f.exec("DELETE FROM plugin_kv")
	f.exec("CREATE TRIGGER refuse_count BEFORE INSERT ON wasm_action_attempts FOR EACH ROW EXECUTE FUNCTION no_audit()")
	if _, _, err := f.s.wasmCall(ctx, b, count); err == nil || f.count("SELECT count(*) FROM plugin_kv") != 0 {
		t.Fatal("audit rollback")
	}
	f.exec("DROP TRIGGER refuse_count ON wasm_action_attempts")
	lost := pollCommitCut(t, f)
	if _, _, err := lost.wasmCall(ctx, b, count); !errors.Is(err, io.ErrUnexpectedEOF) {
		t.Fatal("lost count outcome", err)
	}
	if f.count("SELECT count(*) FROM wasm_action_receipts WHERE event_id=$1 AND action='record_vote'", b.event) != 1 {
		t.Fatal("committed receipt missing")
	}
	invoke(count, "")
	finish()
	if f.count("SELECT count(*) FROM plugin_kv WHERE key=$1 AND value='1' AND schema_version=1", key) != 1 || vote(1, rid, 1) != 200 {
		t.Fatal("wrong state")
	}
	get(1, 200, "COUNTED", "[0,1]")
	get(0, 200, "NONE", "[0,1]")
	other := groupUUID(t)
	request := httptest.NewRequest("POST", path, strings.NewReader(string(regCanonical(regObject{"requestId": other, "choice": 0}))))
	request.SetPathValue("conversationId", group)
	request.SetPathValue("messageId", id)
	request.Header.Set("Content-Type", "application/json")
	request.Header.Set("Authorization", "Bearer "+f.tokens[0])
	reply := httptest.NewRecorder()
	pollCommitCut(t, f).pollHTTP(reply, request)
	if reply.Code != 503 || !strings.Contains(reply.Body.String(), "POLL_UNCONFIRMED") {
		t.Fatal(reply.Code, reply.Body.String())
	}
	get(0, 200, "ACCEPTED", "[0,1]")
	if vote(0, other, 0) != 200 {
		t.Fatal("second member")
	}
	life("DISABLE", 1)
	get(0, 403, "", "")
	life("ENABLE", 2)
	get(0, 200, "FAILED", "[0,1]")
	b.actor = f.users[0]
	if err = f.db.QueryRow(ctx, "SELECT event_id FROM poll_votes WHERE actor_id=$1", b.actor).Scan(&b.event); err != nil {
		t.Fatal(err)
	}
	if _, allowed, err := f.s.wasmClaim(ctx, b); err != nil || allowed {
		t.Fatal("revived a closed subscription", err)
	}
	get(1, 200, "COUNTED", "[0,1]")
	create = beginPublication()
	checkPollPublicationOrder(t, f, b, create, path)
	finish()
	f.exec(`UPDATE plugin_instances SET grants=jsonb_set(grants,'{grantFormat}','"2"')`)
	get(1, 403, "", "")
}

// Publish a new poll while its sender reads an earlier poll and logs in again.
func checkPollPublicationOrder(t *testing.T, f *groupFixture, b wasmBinding, create guestCall, path string) {
	t.Helper()
	ctx, cancel := context.WithTimeout(context.Background(), 30*time.Second)
	defer cancel()
	guard, err := f.db.Begin(ctx)
	if err != nil {
		t.Fatal(err)
	}
	defer func() {
		var cleanup error
		groupRollback(ctx, guard, &cleanup)
		if cleanup != nil {
			t.Error(cleanup)
		}
	}()
	// Stop the INSERT after the conversation lock but before the sender FK.
	if _, err = guard.Exec(ctx, "LOCK TABLE messages IN SHARE MODE"); err != nil {
		t.Fatal(err)
	}
	published := make(chan error, 1)
	go func() {
		out, violation, err := f.s.wasmCall(ctx, b, create)
		if err == nil && (violation || out["type"] != "action.committed") {
			t.Error("publication rejected", out)
		}
		published <- err
	}()
	writer := f.waitBlocked(guard.Conn().PgConn().PID())
	request := path + "?requestId=" + groupUUID(t)
	read := make(chan int, 1)
	go func() { read <- f.request("GET", request, "", f.tokens[0], "").Code }()
	reader := f.waitBlocked(writer)
	login := make(chan error, 1)
	go func() {
		_, _, _, _, err := f.s.newSession(ctx, b.actor, clientInput{ClientType: f.claims[0].ClientType, DeviceID: "replacement"})
		login <- err
	}()
	// Wait for login to block on either transaction, then verify which one.
	app := f.db.Config().ConnConfig.RuntimeParams["application_name"]
	for f.count(`SELECT count(*) FROM pg_stat_activity WHERE application_name=$3 AND pid<>$2
		AND ($1=ANY(pg_blocking_pids(pid)) OR $2=ANY(pg_blocking_pids(pid)))`, writer, reader, app) == 0 {
		select {
		case <-ctx.Done():
			t.Fatal("replacement did not block", ctx.Err())
		case <-time.After(10 * time.Millisecond):
		}
	}
	if f.count("SELECT count(*) FROM pg_stat_activity WHERE application_name=$2 AND $1=ANY(pg_blocking_pids(pid))", writer, app) != 2 {
		t.Error("expected both login and poll reader to wait on the publisher")
	}
	if err = guard.Commit(ctx); err != nil {
		t.Fatal(err)
	}
	if sent, code, replaced := <-published, <-read, <-login; sent != nil || code != 200 || replaced != nil {
		t.Fatal("publication, poll read, login:", sent, code, replaced)
	}
	if f.count(`SELECT count(*) FROM wasm_action_receipts r JOIN messages m ON r.message_id=m.server_message_id
		JOIN outbox_events o ON o.message_id=r.message_id WHERE r.event_id=$1 AND m.sender_id=$2
		AND m.kind='PLUGIN' AND o.event_type='message.created'`, b.event, b.actor) != 1 {
		t.Fatal("expected one committed poll, receipt and Outbox event")
	}
}
