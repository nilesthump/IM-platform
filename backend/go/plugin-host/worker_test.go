package pluginhost

import (
	"bytes"
	"context"
	"encoding/binary"
	"encoding/json"
	"fmt"
	"io"
	"net/http"
	"net/http/httptest"
	"os"
	"path/filepath"
	"strings"
	"testing"
)

const fid = "00000000-0000-4000-8000-000000000001"
const actor = "00000000-0000-4000-8000-000000000002"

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
}

func TestWasmBridgeReplyAndFrame(t *testing.T) {
	source := []byte(fmt.Sprintf(`{"actorId":%q,"pluginId":%q,"version":"1","conversationId":%q}`, actor, fid, fid))
	q := []byte(fmt.Sprintf(`{"type":"query","apiVersion":"1.0","pluginId":%q,"version":"1","conversationId":%q,"query":"members","pageSize":1,"pageToken":""}`, fid, fid))
	page := fmt.Sprintf(`{"type":"query.page","apiVersion":"1.0","pluginId":%q,"version":"1","conversationId":%q,"query":"members","requestPageToken":"","items":[{"userId":%q}],"hasMore":false,"nextPageToken":"","sideEffects":0}`, fid, fid, actor)
	if err := validBridgeReply(q, []byte(page), source, false); err != nil {
		t.Fatal(err)
	}
	for _, bad := range []string{strings.Replace(page, actor, "invalid", 1), strings.Replace(page, `"hasMore":false`, `"hasMore":null`, 1), strings.Replace(page, `"userId":`, `"userId":null,"userId":`, 1), strings.Replace(page, `"hasMore":false`, `"hasMore":true`, 1), `{"type":"rejected","reason":"bad\uD800"}`} {
		if validBridgeReply(q, []byte(bad), source, false) == nil {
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
	result, err := host.execute(context.Background(), p, "local", []byte("module"), source)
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
		if err := validBridgeReply(q, b, source, flag); (err == nil) != want {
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
		check(name+" committed", q, exchange.Result, event, false, storable)
		for _, reason := range []string{"invalid", "denied", "limit", "conflict", "unavailable_slot", "unknown"} {
			reply := json.RawMessage(fmt.Sprintf(`{"type":"rejected","reason":"%s"}`, reason))
			valid := reason != "unknown" && (storable || reason == "invalid" || reason == "denied")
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
