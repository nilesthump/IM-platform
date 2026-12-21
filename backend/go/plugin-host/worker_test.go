package pluginhost

import (
	"bytes"
	"context"
	"encoding/binary"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net/http"
	"net/http/httptest"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"testing"
	"time"
)

const fid = "00000000-0000-4000-8000-000000000001"
const actor = "00000000-0000-4000-8000-000000000002"

func TestPollMailboxBinding(t *testing.T) {
	raw, err := os.ReadFile("../../../contracts/fixtures/group/poll.json")
	if err != nil {
		t.Fatal(err)
	}
	var f struct{ Source, Create, Created, VoteEvent, Count, Counted json.RawMessage }
	if err = json.Unmarshal(raw, &f); err != nil {
		t.Fatal(err)
	}
	claim := func(name string, event json.RawMessage, want bool) {
		t.Helper()
		frame := []byte(fmt.Sprintf(`{"module":"AGFzbQEAAAA=",%q:%s}`, name, event))
		_, body, _, poll, e := decodeClaim(frame)
		if (e == nil) != want || want && (!bytes.Equal(body, event) || !poll) {
			t.Fatalf("claim %s %v", name, e)
		}
	}
	claim("pollEvent", f.Source, true)
	claim("pollEvent", f.VoteEvent, true)
	claim("event", f.VoteEvent, false)
	tampered := func(buf []byte, key string, v any) []byte {
		t.Helper()
		var o map[string]any
		if err := json.Unmarshal(buf, &o); err != nil {
			t.Fatal(err)
		}
		o[key] = v
		b, e := json.Marshal(o)
		if e != nil {
			t.Fatal(e)
		}
		return b
	}
	claim("pollEvent", tampered(f.VoteEvent, "payload", map[string]any{"messageId": fid, "choice": 2}), false)
	if err := validBridgeReply(f.Create, f.Created, f.Source, false, true); err != nil {
		t.Fatal(err)
	}
	if err := validBridgeReply(f.Count, f.Counted, f.VoteEvent, false, true); err != nil {
		t.Fatal(err)
	}
	forged := tampered(f.Count, "args", map[string]any{"messageId": fid, "choice": 1})
	if validBridgeReply(f.Count, f.Counted, f.VoteEvent, false, false) == nil ||
		validBridgeReply(f.Count, f.Counted, f.Source, false, true) == nil ||
		validBridgeReply(forged, f.Counted, f.VoteEvent, false, true) == nil ||
		validBridgeReply(f.Create, f.Created, f.VoteEvent, false, true) == nil ||
		validBridgeReply(f.Create, tampered(f.Created, "extra", true), f.Source, false, true) == nil {
		t.Fatal("accepted a forged bridge reply")
	}
	if !sameChoice(json.Number("1.000e0"), json.Number("1")) || sameChoice(json.Number("1.0000000000000000001"), json.Number("1")) {
		t.Fatal("rounded vote")
	}
}

func TestWasmHostValidatesClaimBeforeStartingWorker(t *testing.T) {
	// On a valid claim the attempted launch must fail with 503. Every rejected
	// claim must return 502 before reaching that same launch.
	t.Setenv("IM_WASM_WORKER", filepath.Join(t.TempDir(), "missing-worker"))
	raw, err := os.ReadFile("../../../contracts/fixtures/wasm-guest-v1/golden.json")
	if err != nil {
		t.Fatal(err)
	}
	var fixture struct{ Events []json.RawMessage }
	if err := json.Unmarshal(raw, &fixture); err != nil || len(fixture.Events) < 3 {
		t.Fatal("missing ABI events", err)
	}
	claim := func(event string) string { return `{"module":"AGFzbQEAAAA=","event":` + event + `}` }
	check := func(t *testing.T, body string, want int) {
		t.Helper()
		core := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
			if r.URL.Path != "/__wasm/claim" || r.Header.Get("Authorization") != "Bearer "+fid {
				t.Error("unexpected Core request", r.URL.Path)
			}
			fmt.Fprint(w, body)
		}))
		defer core.Close()
		host := newWorkerHost()
		host.coreURL = core.URL
		rec := httptest.NewRecorder()
		host.run(rec, httptest.NewRequest("POST", "/__wasm/run", strings.NewReader(`{"token":"`+fid+`"}`)))
		if rec.Code != want {
			t.Fatalf("HTTP %d, want %d", rec.Code, want)
		}
	}
	events := make([]string, len(fixture.Events))
	for i, event := range fixture.Events {
		var compact bytes.Buffer
		if err := json.Compact(&compact, event); err != nil {
			t.Fatal(err)
		}
		events[i] = compact.String()
		check(t, claim(events[i]), 503)
	}
	check(t, claim(strings.Replace(events[0], "你好 🌍", `\ud83c\udf0d`, 1)), 503)
	check(t, claim(strings.Replace(events[0], "你好 🌍", strings.Repeat("🌍", 4096), 1)), 503)
	stamp := "2026-12-02T01:00:00Z"
	if !strings.Contains(events[0], stamp) {
		t.Fatal("missing fixture timestamp")
	}
	for _, timestamp := range []string{"2026-12-02T01:00:00.1234567891Z", "2024-02-29t23:59:59.1234567891-23:59"} {
		check(t, claim(strings.Replace(events[0], stamp, timestamp, 1)), 503)
	}
	for _, tc := range []struct {
		name     string
		index    int
		from, to string
	}{
		{"duplicate module", 0, `"module":`, `"module":"QQ==","module":`},
		{"module is array", 0, `"AGFzbQEAAAA="`, `[1]`},
		{"unexpected claim field", 0, `"module":`, `"extra":0,"module":`},
		{"duplicate event", 0, `"event":{`, `"event":null,"event":{`},
		{"unexpected event field", 0, `"actorId":`, `"extra":null,"actorId":`},
		{"case folded field", 0, `"actorId":`, `"ActorId":`},
		{"unknown kind", 0, "message.created", "other"},
		{"wrong actor ID", 0, `"actorId":"0`, `"actorId":"x`},
		{"wrong version type", 0, `"version":"1.0.0"`, `"version":1`},
		{"wrong sender", 0, `"senderId":"0`, `"senderId":"1`},
		{"wrong conversation", 0, `"payload":{"conversationId":"0`, `"payload":{"conversationId":"1`},
		{"missing request ID", 0, `"requestId":`, `"x":`},
		{"wrong sequence", 0, `"seq":1`, `"seq":0`},
		{"wrong message kind", 0, "TEXT", "OTHER"},
		{"wrong timestamp", 0, "2026-12-02", "2026-02-31"},
		{"signed extended year", 0, "2026-12-02", "+12026-12-02"},
		{"zero year", 0, "2026-12-02", "0000-12-02"},
		{"end of day", 0, "01:00:00Z", "24:00:00Z"},
		{"lowercase UTC suffix", 0, "01:00:00Z", "01:00:00z"},
		{"invalid offset", 0, "01:00:00Z", "01:00:00+23:60"},
		{"duplicate nested key", 0, `"text":`, `"t\u0065xt":0,"text":`},
		{"empty text", 0, "你好 🌍", ""},
		{"oversized text", 0, "你好 🌍", strings.Repeat("🌍", 4097)},
		{"unpaired surrogate", 0, "你好 🌍", `\ud800`},
		{"invalid UTF-8", 0, "你好 🌍", string([]byte{0xff})},
		{"wrong member payload", 1, "memberId", "userId"},
		{"bad lifecycle status", 2, "ENABLED", "OTHER"},
		{"bad affected plugin", 2, `"payload":{"pluginId":"0`, `"payload":{"pluginId":"x`},
	} {
		t.Run(tc.name, func(t *testing.T) {
			body := claim(events[tc.index])
			if !strings.Contains(body, tc.from) {
				t.Fatal("source fixture missing field")
			}
			check(t, strings.Replace(body, tc.from, tc.to, 1), 502)
		})
	}
	check(t, claim(events[0])+" {}", 502)

	preflight := fmt.Sprintf(`{"module":"QQ==","preflight":{"operationId":%q,"conversationId":%q,"pluginId":%q,"version":"2.0.1-rc2"}}`, actor, fid, actor)
	check(t, preflight, 503)
	for _, invalid := range []string{
		strings.Replace(preflight, `"module":`, `"event":`+events[0]+`,"module":`, 1),
		strings.Replace(preflight, `"preflight":`, `"preflight":null,"preflight":`, 1),
		strings.Replace(preflight, `"version":`, `"version":"1.0.0","version":`, 1),
		strings.Replace(preflight, `"operationId":`, `"eventId":`, 1),
		strings.Replace(preflight, `"operationId":"0`, `"operationId":"A`, 1),
		strings.Replace(preflight, `"conversationId":"0`, `"conversationId":"X`, 1),
		strings.Replace(preflight, `"pluginId":"0`, `"pluginId":"A`, 1),
		strings.Replace(preflight, `"version":`, `"actorId":null,"version":`, 1),
		strings.Replace(preflight, "2.0.1-rc2", "2.0.1-RC2", 1),
		strings.Replace(preflight, "2.0.1-rc2", "1.0.0-"+strings.Repeat("a", 59), 1),
	} {
		check(t, invalid, 502)
	}
}

type frameBuffer struct{ bytes.Buffer }

func (*frameBuffer) Close() error { return nil }

func TestWasmPreflightFrames(t *testing.T) {
	core := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		t.Error("preflight forwarded a bridge request", r.URL.Path)
	}))
	defer core.Close()
	host := newWorkerHost()
	host.coreURL = core.URL
	for _, tc := range []struct {
		tag  byte
		want string
	}{
		{'S', "success"}, {'T', "timeout"}, {'V', "limit"}, {'P', "panic"},
		{'B', "invalid"}, {'I', "incompatible"}, {'Q', ""}, {'X', ""},
	} {
		var sent, reply frameBuffer
		wantFrames := []byte{'M', 0, 0, 0, 1, 'm'}
		if tc.tag != 'I' {
			reply.Write([]byte{'R', 0, 0, 0, 0})
			wantFrames = append(wantFrames, 'H', 0, 0, 0, 0)
		}
		if tc.tag == 'Q' {
			reply.Write([]byte{'Q', 0, 0, 0, 2, '{', '}'})
		} else {
			reply.Write([]byte{tc.tag, 0, 0, 0, 0})
		}
		p := &workerProcess{in: &sent, out: &reply}
		got, err := host.execute(context.Background(), p, fid, []byte{'m'}, nil, false)
		if got != tc.want || (err != nil) != (tc.want == "") || !bytes.Equal(sent.Bytes(), wantFrames) {
			t.Fatalf("%c: outcome %q, error %v, sent %v", tc.tag, got, err, sent.Bytes())
		}
	}
}

func TestWasmBridgeReplyAndFrame(t *testing.T) {
	source := []byte(fmt.Sprintf(`{"actorId":%q,"pluginId":%q,"version":"1","conversationId":%q}`, actor, fid, fid))
	q := []byte(fmt.Sprintf(`{"type":"query","apiVersion":"1.0","pluginId":%q,"version":"1","conversationId":%q,"query":"members","pageSize":1,"pageToken":""}`, fid, fid))
	page := fmt.Sprintf(`{"type":"query.page","apiVersion":"1.0","pluginId":%q,"version":"1","conversationId":%q,"query":"members","requestPageToken":"","items":[{"userId":%q}],"hasMore":false,"nextPageToken":"","sideEffects":0}`, fid, fid, actor)
	if err := validBridgeReply(q, []byte(page), source, false, false); err != nil {
		t.Fatal(err)
	}
	for _, bad := range []string{strings.Replace(page, actor, "invalid", 1), strings.Replace(page, `"hasMore":false`, `"hasMore":null`, 1), strings.Replace(page, `"userId":`, `"userId":null,"userId":`, 1), strings.Replace(page, `"hasMore":false`, `"hasMore":true`, 1), `{"type":"rejected","reason":"bad\uD800"}`} {
		if validBridgeReply(q, []byte(bad), source, false, false) == nil {
			t.Fatal("accepted malformed Core reply")
		}
	}
	srv := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if r.URL.Path != "/__wasm/call" || r.Header.Get("Authorization") != "Bearer local" {
			t.Error("wrong callback binding")
		}
		w.Header().Set("X-Wasm-Violation", "1")
		fmt.Fprint(w, `{"type":"rejected","reason":"limit"}`)
	}))
	defer srv.Close()
	host := newWorkerHost()
	host.coreURL = srv.URL
	ir, iw := io.Pipe()
	or, ow := io.Pipe()
	defer ir.Close()
	defer iw.Close()
	defer or.Close()
	defer ow.Close()
	p := &workerProcess{in: iw, out: or}
	done := make(chan error, 1)
	go func() {
		read := func(want byte) error {
			var h [5]byte
			if _, err := io.ReadFull(ir, h[:]); err != nil {
				return err
			}
			if h[0] != want {
				return fmt.Errorf("frame %c; want %c", h[0], want)
			}
			_, err := io.CopyN(io.Discard, ir, int64(binary.BigEndian.Uint32(h[1:])))
			return err
		}
		write := func(tag byte, b []byte) error {
			h := []byte{tag, 0, 0, 0, 0}
			binary.BigEndian.PutUint32(h[1:], uint32(len(b)))
			_, err := ow.Write(append(h, b...))
			return err
		}
		err := read('M')
		if err == nil {
			err = write('R', nil)
		}
		if err == nil {
			err = read('E')
		}
		if err == nil {
			err = write('Q', q)
		}
		if err == nil {
			err = read('L')
		}
		if err == nil {
			err = write('V', nil)
		}
		done <- err
	}()
	result, err := host.execute(context.Background(), p, "local", []byte("module"), source, false)
	if err != nil || result != "limit" {
		t.Fatal(result, err)
	}
	if err = <-done; err != nil {
		t.Fatal(err)
	}
}

func TestWasmBridgeTrustedResults(t *testing.T) {
	raw, err := os.ReadFile("../../../contracts/fixtures/wasm-guest-v1/golden.json")
	if err != nil {
		t.Fatal(err)
	}
	var fixture struct {
		Events    []json.RawMessage
		Exchanges []struct {
			Request, Result json.RawMessage
			SourceEvent     int
		}
	}
	if err = json.Unmarshal(raw, &fixture); err != nil {
		t.Fatal(err)
	}
	check := func(name string, q, b, source json.RawMessage, flag, want bool) {
		t.Helper()
		if err := validBridgeReply(q, b, source, flag, false); (err == nil) != want {
			t.Fatalf("%s: flag=%t, want valid=%t, got %v", name, flag, want, err)
		}
	}
	denied := json.RawMessage(`{"type":"rejected","reason":"denied"}`)
	limit := json.RawMessage(`{"type":"rejected","reason":"limit"}`)
	for _, exchange := range fixture.Exchanges {
		q, b := exchange.Request, exchange.Result
		event := fixture.Events[exchange.SourceEvent]
		var result struct{ Type, Reason, Query string }
		if err := json.Unmarshal(b, &result); err != nil {
			t.Fatal(err)
		}
		check("frozen exchange", q, b, event, result.Reason == "limit", true)
		if result.Type == "rejected" {
			continue
		}
		check("success with violation", q, b, event, true, false)
		var request struct {
			Call struct{ Action string }
			Args struct{ Op string }
		}
		if err := json.Unmarshal(q, &request); err != nil {
			t.Fatal(err)
		}
		for reason, want := range map[string]bool{
			"conflict":         request.Call.Action != "",
			"unavailable_slot": request.Call.Action == "ui",
			"limit":            result.Query != "" || request.Call.Action == "plugin_state" && request.Args.Op == "put",
		} {
			reply := []byte(fmt.Sprintf(`{"type":"rejected","reason":%q}`, reason))
			check("operation "+reason, q, reply, event, reason == "limit", want)
		}
		var source map[string]json.RawMessage
		if err := json.Unmarshal(event, &source); err != nil {
			t.Fatal(err)
		}
		for _, key := range []string{"version", "conversationId", "pluginId"} {
			original := source[key]
			source[key] = source["actorId"]
			other, err := json.Marshal(source)
			if err != nil {
				t.Fatal(err)
			}
			check("wrong "+key, q, b, other, false, false)
			check("denied "+key, q, denied, other, false, true)
			for _, reason := range []string{"invalid", "limit", "conflict", "unavailable_slot"} {
				reply := []byte(fmt.Sprintf(`{"type":"rejected","reason":%q}`, reason))
				check("mismatched "+key+" "+reason, q, reply, other, reason == "limit", false)
			}
			source[key] = original
		}
		if result.Query == "friendship" {
			var reply map[string]json.RawMessage
			if err := json.Unmarshal(b, &reply); err != nil {
				t.Fatal(err)
			}
			reply["items"] = json.RawMessage(`[{"peerUserId":` + string(source["actorId"]) + `}]`)
			self, err := json.Marshal(reply)
			if err != nil {
				t.Fatal(err)
			}
			check("friendship with actor", q, self, event, false, false)
		}
	}
	q := fixture.Exchanges[0].Request
	event := fixture.Events[0]
	check("denied", q, denied, event, false, true)
	check("denied with violation", q, denied, event, true, false)
	check("limit", q, limit, event, true, true)
	check("limit without violation", q, limit, event, false, false)
	invalid := json.RawMessage(`{"type":"rejected","reason":"invalid"}`)
	var query map[string]any
	if err := json.Unmarshal(q, &query); err != nil {
		t.Fatal(err)
	}
	for _, token := range []string{"", "unknown"} {
		query["pageToken"] = token
		page, err := json.Marshal(query)
		if err != nil {
			t.Fatal(err)
		}
		check("invalid continuation", page, invalid, event, false, token != "")
	}

	raw, err = os.ReadFile("../../../contracts/fixtures/wasm-guest-v1/action-storage.json")
	if err != nil {
		t.Fatal(err)
	}
	var storage struct {
		Inputs map[string]struct{ Action, ArgsJSON, SQLState, StorageAs string }
	}
	if err = json.Unmarshal(raw, &storage); err != nil {
		t.Fatal(err)
	}
	for name, input := range storage.Inputs {
		exchange := fixture.Exchanges[2]
		if input.Action == "send_message" {
			exchange = fixture.Exchanges[1]
		}
		var envelope map[string]json.RawMessage
		if err := json.Unmarshal(exchange.Request, &envelope); err != nil {
			t.Fatal(err)
		}
		envelope["args"] = json.RawMessage(input.ArgsJSON)
		q, err := json.Marshal(envelope)
		if err != nil {
			t.Fatal(err)
		}
		storable := input.SQLState == "" || input.StorageAs != ""
		var stateOp struct{ Op string }
		if err := json.Unmarshal([]byte(input.ArgsJSON), &stateOp); err != nil {
			t.Fatal(err)
		}
		check(name+" committed", q, exchange.Result, event, false, storable)
		for _, reason := range []string{"invalid", "denied", "limit", "conflict", "unavailable_slot", "unknown"} {
			reply := json.RawMessage(fmt.Sprintf(`{"type":"rejected","reason":"%s"}`, reason))
			valid := reason == "denied" || reason == "invalid" && !storable ||
				storable && (reason == "conflict" || reason == "limit" && input.Action == "plugin_state" && stateOp.Op == "put")
			check(name+" "+reason, q, reply, event, reason == "limit", valid)
			check(name+" incorrect marker", q, reply, event, reason != "limit", false)
		}
	}
	state := fixture.Exchanges[2]
	var envelope map[string]json.RawMessage
	if err := json.Unmarshal(state.Request, &envelope); err != nil {
		t.Fatal(err)
	}
	nested := func(leaf string) []byte {
		return []byte(`{"args":{"op":"put","key":"x","value":` + strings.Repeat("[", 10001) + leaf + strings.Repeat("]", 10001) + `},"call":` + string(envelope["call"]) + "}")
	}
	check("nested storable argument", nested("1"), state.Result, event, false, true)
	check("nested unstorable argument", nested(`"\u0000"`), state.Result, event, false, false)
	check("nested argument denied", nested(`"\u0000"`), denied, event, false, true)

}

func TestWasmWorkerSupervision(t *testing.T) {
	primary := errors.New("Core exchange failed")
	kill := errors.New("kill failed")
	for _, tc := range []struct {
		primary, signal error
		cancel          bool
	}{
		{primary, nil, false}, {nil, nil, true}, {primary, kill, true},
	} {
		ctx, cancel := context.WithCancel(context.Background())
		interrupted := make(chan struct{})
		result, err := supervise(ctx, func() error { close(interrupted); return tc.signal }, func() (string, error) {
			if tc.cancel {
				cancel()
				<-interrupted
			}
			return "success", tc.primary
		})
		cancel()
		if result != "" || err == nil || errors.Is(err, context.Canceled) != tc.cancel ||
			errors.Is(err, primary) != (tc.primary != nil) || errors.Is(err, kill) != (tc.signal != nil) {
			t.Fatalf("lost supervision cause: %q, %v", result, err)
		}
	}
}

func TestWasmWorkerReap(t *testing.T) {
	// The child stays alive until the parent closes its pipe.
	if os.Getenv("IM_TEST_WAIT_FOR_STDIN") == "1" {
		_, err := io.Copy(io.Discard, os.Stdin)
		if err != nil {
			t.Fatal(err)
		}
		return
	}
	for _, delayed := range []bool{false, true} {
		h := newWorkerHost()
		slot, _ := h.reserve("instance")
		cmd := exec.Command(os.Args[0], "-test.run=^TestWasmWorkerReap$")
		cmd.Env = append(os.Environ(), "IM_TEST_WAIT_FOR_STDIN=1")
		in, err := cmd.StdinPipe()
		if err != nil {
			t.Fatal(err)
		}
		if err := cmd.Start(); err != nil {
			t.Fatal(err)
		}
		t.Cleanup(func() { in.Close() })
		h.processes[slot] = &workerProcess{cmd: cmd}
		if delayed {
			if err := h.reap(slot, "instance", 10*time.Millisecond); err == nil {
				t.Fatal("unconfirmed termination reported as success")
			}
			if _, reused := h.reserve("instance"); reused {
				t.Fatal("unconfirmed instance reused")
			}
			if other, ok := h.reserve("other"); !ok || other == slot {
				t.Fatal("wrong slot retained")
			}
			if _, ok := h.reserve("third"); ok {
				t.Fatal("unconfirmed slot reused")
			}
		}
		if err := in.Close(); err != nil {
			t.Fatal(err)
		}
		if !delayed {
			if err := h.reap(slot, "instance", 5*time.Second); err != nil {
				t.Fatal(err)
			}
			// Fresh closers isolate the already-reaped process signal result.
			r, w := io.Pipe()
			exited := &workerProcess{cmd: cmd, in: w, out: r}
			if err := exited.interrupt(); err != nil {
				t.Fatalf("already exited child: %v", err)
			}
		}
		deadline := time.Now().Add(5 * time.Second)
		for {
			if acquired, ok := h.reserve("instance"); ok {
				if acquired != slot || h.processes[slot] != nil {
					t.Fatal("reaped child still reserved")
				}
				break
			}
			if time.Now().After(deadline) {
				t.Fatal("confirmed exit did not release the slot")
			}
			time.Sleep(5 * time.Millisecond)
		}
	}
}

func TestWasmHostSlots(t *testing.T) {
	h := newWorkerHost()
	if _, ok := h.reserve("one"); !ok {
		t.Fatal("first slot unavailable")
	}
	if _, ok := h.reserve("one"); ok {
		t.Fatal("accepted duplicate instance")
	}
	if _, ok := h.reserve("two"); !ok {
		t.Fatal("second slot unavailable")
	}
	if _, ok := h.reserve("three"); ok {
		t.Fatal("accepted a third instance")
	}
}
