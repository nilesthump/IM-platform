package pluginhost

import (
	"bytes"
	"context"
	"encoding/base64"
	"encoding/binary"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"log"
	"net/http"
	"os"
	"os/exec"
	"regexp"
	"strconv"
	"strings"
	"sync"
	"time"
	"unicode/utf8"
)

const mailboxSize = 65536
const moduleLimit = 1 << 20

type workerProcess struct {
	cmd *exec.Cmd
	in  io.WriteCloser
	out io.ReadCloser
}

func startWorker() (*workerProcess, error) {
	path := os.Getenv("IM_WASM_WORKER")
	if path == "" {
		path = "/usr/local/bin/im-wasm-worker"
	}
	cmd := exec.Command(path)
	cmd.Env = []string{}
	cmd.Stderr = os.Stderr
	in, err := cmd.StdinPipe()
	if err != nil {
		return nil, err
	}
	out, err := cmd.StdoutPipe()
	if err != nil {
		in.Close()
		return nil, err
	}
	if err = cmd.Start(); err != nil {
		in.Close()
		out.Close()
		return nil, err
	}
	return &workerProcess{cmd, in, out}, nil
}
func (p *workerProcess) interrupt() {
	p.in.Close()
	p.out.Close()
	_ = p.cmd.Process.Kill()
}
func (p *workerProcess) send(tag byte, data []byte) error {
	var h [5]byte
	h[0] = tag
	binary.BigEndian.PutUint32(h[1:], uint32(len(data)))
	if _, err := p.in.Write(h[:]); err != nil {
		return err
	}
	if len(data) == 0 {
		return nil
	}
	_, err := p.in.Write(data)
	return err
}
func (p *workerProcess) receive() (byte, []byte, error) {
	var h [5]byte
	if _, err := io.ReadFull(p.out, h[:]); err != nil {
		return 0, nil, err
	}
	n := binary.BigEndian.Uint32(h[1:])
	if n > mailboxSize || (h[0] == 'Q') != (n > 0) {
		return 0, nil, errors.New("bad worker frame length")
	}
	data := make([]byte, int(n))
	_, err := io.ReadFull(p.out, data)
	return h[0], data, err
}

type workerHost struct {
	mu        sync.Mutex
	processes [2]*workerProcess
	busy      [2]bool
	instances map[string]bool
	coreURL   string
	client    *http.Client
}

func newWorkerHost() *workerHost {
	url := os.Getenv("IM_WASM_CORE_URL")
	if url == "" {
		url = "http://core-go:8080"
	}
	return &workerHost{instances: map[string]bool{}, coreURL: strings.TrimRight(url, "/"),
		client: &http.Client{CheckRedirect: func(*http.Request, []*http.Request) error { return http.ErrUseLastResponse }}}
}
func (h *workerHost) reserve(key string) (int, bool) {
	h.mu.Lock()
	defer h.mu.Unlock()
	if h.instances[key] {
		return 0, false
	}
	for i, used := range h.busy {
		if !used {
			h.busy[i] = true
			h.instances[key] = true
			return i, true
		}
	}
	return 0, false
}
func readBounded(r io.Reader, limit int64) ([]byte, error) {
	b, err := io.ReadAll(io.LimitReader(r, limit+1))
	if err == nil && int64(len(b)) > limit {
		err = errors.New("Wasm transfer too large")
	}
	return b, err
}
func (h *workerHost) post(ctx context.Context, token, path string, data []byte, limit int64) (int, []byte, http.Header, error) {
	req, err := http.NewRequestWithContext(ctx, http.MethodPost, h.coreURL+path, bytes.NewReader(data))
	if err != nil {
		return 0, nil, nil, err
	}
	req.Header.Set("Authorization", "Bearer "+token)
	req.Header.Set("Content-Type", "application/json")
	resp, err := h.client.Do(req)
	if err != nil {
		return 0, nil, nil, err
	}
	defer resp.Body.Close()
	body, err := readBounded(resp.Body, limit)
	return resp.StatusCode, body, resp.Header, err
}
func (h *workerHost) run(w http.ResponseWriter, r *http.Request) {
	body, err := readBounded(r.Body, 256)
	var command struct{ Token string }
	if err != nil || json.Unmarshal(body, &command) != nil || len(command.Token) != 36 {
		w.WriteHeader(400)
		return
	}
	ctx, cancel := context.WithTimeout(r.Context(), 10*time.Second)
	defer cancel()
	status, data, _, err := h.post(ctx, command.Token, "/__wasm/claim", nil, 2*moduleLimit)
	if err != nil {
		w.WriteHeader(502)
		return
	}
	if status == 204 {
		w.WriteHeader(204)
		return
	}
	if status != 200 {
		w.WriteHeader(502)
		return
	}
	module, rawEvent, event, err := decodeClaim(data)
	if err != nil {
		log.Printf("Wasm claim failed validation: %v", err)
		w.WriteHeader(502)
		return
	}
	key := resultString(event, "conversationId") + "/" + resultString(event, "pluginId")
	slot, ok := h.reserve(key)
	if !ok {
		w.WriteHeader(429)
		return
	}
	defer func() { h.mu.Lock(); delete(h.instances, key); h.busy[slot] = false; h.mu.Unlock() }()
	if h.processes[slot] == nil {
		h.processes[slot], err = startWorker()
		if err != nil {
			log.Printf("Wasm worker startup failed: %v", err)
			w.WriteHeader(503)
			return
		}
	}
	p := h.processes[slot]
	interrupted := make(chan struct{})
	stop := context.AfterFunc(ctx, func() { p.interrupt(); close(interrupted) })
	outcome, err := h.execute(ctx, p, command.Token, module, rawEvent)
	if !stop() {
		<-interrupted
		err = ctx.Err()
	}
	if err != nil {
		p.interrupt()
		waitErr := p.cmd.Wait()
		h.processes[slot] = nil
		log.Printf("Wasm worker failed for event %s: %v (termination: %v)", resultString(event, "eventId"), err, waitErr)
		w.WriteHeader(502)
		return
	}
	w.Header().Set("Content-Type", "application/json")
	if err = json.NewEncoder(w).Encode(map[string]string{"outcome": outcome}); err != nil {
		log.Printf("Wasm result delivery failed (%T)", err)
	}
}
func (h *workerHost) execute(ctx context.Context, p *workerProcess, token string, module, event []byte) (string, error) {
	if err := p.send('M', module); err != nil {
		return "", err
	}
	tag, _, err := p.receive()
	if err != nil {
		return "", err
	}
	switch tag {
	case 'I':
		return "incompatible", nil
	case 'R':
	default:
		return "", errors.New("bad compilation response")
	}
	if err = p.send('E', event); err != nil {
		return "", err
	}
	for {
		tag, q, err := p.receive()
		if err != nil {
			return "", err
		}
		switch tag {
		case 'S':
			return "success", nil
		case 'V':
			return "limit", nil
		case 'T':
			return "timeout", nil
		case 'P':
			return "panic", nil
		case 'B':
			return "invalid", nil
		case 'Q':
			status, b, hdr, err := h.post(ctx, token, "/__wasm/call", q, mailboxSize)
			if err != nil {
				return "", err
			}
			reply := byte('A')
			switch status {
			case 400:
				reply = 'B'
				b = nil
			case 200:
				if err = validBridgeReply(q, b, event); err != nil {
					return "", err
				}
				if v := hdr.Get("X-Wasm-Violation"); v != "" {
					var rejected struct{ Type, Reason string }
					if v != "1" || json.Unmarshal(b, &rejected) != nil || rejected.Type != "rejected" || rejected.Reason != "limit" {
						return "", errors.New("inconsistent resource violation")
					}
					reply = 'L'
				}
			default:
				return "", fmt.Errorf("Core bridge failed with HTTP %d", status)
			}
			if err = p.send(reply, b); err != nil {
				return "", err
			}
		default:
			return "", errors.New("bad worker result")
		}
	}
}

var wireID = regexp.MustCompile("(?i)^[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}$")

// time.Parse also accepts single-digit hours, comma fractions and overflowing offsets.
var wireDateTime = regexp.MustCompile(`^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(\.[0-9]+)?(Z|[+-]([01][0-9]|2[0-3]):[0-5][0-9])$`)
var surrogateEscape = regexp.MustCompile(`\\(?:\\|u[0-9a-fA-F]{4}|.)`)

func validWireStrings(raw []byte) bool {
	if !utf8.Valid(raw) {
		return false
	}
	previousHigh := -1
	for _, match := range surrogateEscape.FindAllIndex(raw, -1) {
		low, high := false, false
		if raw[match[0]+1] == 'u' {
			code, err := strconv.ParseUint(string(raw[match[0]+2:match[1]]), 16, 16)
			if err != nil {
				return false
			}
			low = code >= 0xdc00 && code <= 0xdfff
			high = code >= 0xd800 && code <= 0xdbff
		}
		if previousHigh >= 0 && (!low || match[0] != previousHigh) {
			return false
		}
		if low && previousHigh < 0 {
			return false
		}
		previousHigh = -1
		if high {
			previousHigh = match[1]
		}
	}
	return previousHigh < 0
}

// Events and bridge replies both have at most three levels below the root.
func decodeWireValue(d *json.Decoder, depth int) (any, error) {
	if depth > 3 {
		return nil, errors.New("unexpected nested result")
	}
	tok, err := d.Token()
	if err != nil {
		return nil, err
	}
	switch tok {
	case json.Delim('{'):
		obj := map[string]any{}
		for d.More() {
			k, err := d.Token()
			if err != nil {
				return nil, err
			}
			key, ok := k.(string)
			if !ok {
				return nil, errors.New("invalid result key")
			}
			if _, ok = obj[key]; ok {
				return nil, errors.New("duplicate result key")
			}
			obj[key], err = decodeWireValue(d, depth+1)
			if err != nil {
				return nil, err
			}
		}
		_, err = d.Token()
		return obj, err
	case json.Delim('['):
		arr := []any{}
		for d.More() {
			v, err := decodeWireValue(d, depth+1)
			if err != nil {
				return nil, err
			}
			arr = append(arr, v)
		}
		_, err = d.Token()
		return arr, err
	default:
		return tok, nil
	}
}
func wireObject(raw []byte) (map[string]any, error) {
	if !json.Valid(raw) || !validWireStrings(raw) {
		return nil, errors.New("invalid Wasm JSON")
	}
	d := json.NewDecoder(bytes.NewReader(raw))
	d.UseNumber()
	value, err := decodeWireValue(d, 0)
	if err != nil {
		return nil, err
	}
	obj, ok := value.(map[string]any)
	if !ok {
		return nil, errors.New("expected Wasm object")
	}
	return obj, nil
}

// Keep the exact event bytes for the mailbox. Read the outer fields once so
// duplicate or case-folded names cannot select a different module or event.
func decodeClaim(raw []byte) ([]byte, json.RawMessage, map[string]any, error) {
	bad := errors.New("invalid Wasm claim")
	d := json.NewDecoder(bytes.NewReader(raw))
	if token, err := d.Token(); err != nil || token != json.Delim('{') {
		return nil, nil, nil, bad
	}
	var rawEvent json.RawMessage
	var module []byte
	for d.More() {
		name, err := d.Token()
		if err != nil {
			return nil, nil, nil, err
		}
		switch name {
		case "event":
			if rawEvent != nil || d.Decode(&rawEvent) != nil || len(rawEvent) > mailboxSize {
				return nil, nil, nil, bad
			}
		case "module":
			var encoded string
			if module != nil || d.Decode(&encoded) != nil {
				return nil, nil, nil, bad
			}
			module, err = base64.StdEncoding.DecodeString(encoded)
			if err != nil || len(module) == 0 || len(module) > moduleLimit {
				return nil, nil, nil, bad
			}
		default:
			return nil, nil, nil, bad
		}
	}
	if token, err := d.Token(); err != nil || token != json.Delim('}') || module == nil {
		return nil, nil, nil, bad
	}
	if _, err := d.Token(); err != io.EOF {
		return nil, nil, nil, bad
	}
	event, err := wireObject(rawEvent)
	if err != nil {
		return nil, nil, nil, err
	}
	if !validEvent(event) {
		return nil, nil, nil, bad
	}
	return module, rawEvent, event, nil
}

func validEvent(event map[string]any) bool {
	id := func(obj map[string]any, name string) bool { return wireID.MatchString(resultString(obj, name)) }
	if len(event) != 7 || !id(event, "eventId") || !id(event, "conversationId") ||
		!id(event, "actorId") || !id(event, "pluginId") || resultString(event, "version") == "" {
		return false
	}
	p, ok := event["payload"].(map[string]any)
	if !ok {
		return false
	}
	switch event["event"] {
	case "message.created":
		if len(p) != 7 || p["senderId"] != event["actorId"] || p["conversationId"] != event["conversationId"] ||
			!id(p, "messageId") || !id(p, "requestId") || !resultSeq(p["seq"]) {
			return false
		}
		content, ok := p["content"].(map[string]any)
		if !ok || len(content) != 2 || content["kind"] != "TEXT" {
			return false
		}
		length := utf8.RuneCountInString(resultString(content, "text"))
		stamp := strings.ToUpper(resultString(p, "createdAt"))
		_, err := time.Parse(time.RFC3339Nano, stamp)
		return err == nil && wireDateTime.MatchString(stamp) && length >= 1 && length <= 4096
	case "member.joined":
		return len(p) == 1 && id(p, "memberId")
	case "plugin.lifecycle":
		if len(p) == 2 && id(p, "pluginId") {
			switch p["status"] {
			case "INSTALLING", "ENABLED", "DISABLED", "INSTALL_FAILED", "AUTO_DISABLED", "UNINSTALLED", "RETAINED", "PURGED":
				return true
			}
		}
	}
	return false
}
func resultString(obj map[string]any, key string) string { s, _ := obj[key].(string); return s }
func resultSeq(value any) bool {
	n, ok := value.(json.Number)
	if !ok {
		return false
	}
	i, err := n.Int64()
	return err == nil && i > 0
}
func validRow(query, conversation, actor string, v any) bool {
	row, ok := v.(map[string]any)
	if !ok {
		return false
	}
	id := func(key string) bool { return wireID.MatchString(resultString(row, key)) }
	switch query {
	case "conversation":
		return len(row) == 2 && row["conversationId"] == conversation && (row["kind"] == "DIRECT" || row["kind"] == "GROUP")
	case "friendship":
		return len(row) == 1 && id("peerUserId") && row["peerUserId"] != actor
	case "members":
		return len(row) == 1 && id("userId")
	case "messages":
		n := utf8.RuneCountInString(resultString(row, "text"))
		return len(row) == 4 && id("messageId") && id("senderId") && resultSeq(row["seq"]) && n >= 1 && n <= 4096
	}
	return false
}
func validBridgeReply(q, b, event []byte) error {
	bad := errors.New("invalid Core bridge reply")
	result, err := wireObject(b)
	if err != nil {
		return err
	}
	var request struct {
		Type, Query, PluginID, ConversationID, Version string
		PageToken                                      *string
		PageSize                                       float64
		Call                                           struct{ RequestID, Action, PluginID, Version, ConversationID string }
	}
	if json.Unmarshal(q, &request) != nil {
		return bad
	}
	var source struct{ ActorID, ConversationID, PluginID, Version string }
	if json.Unmarshal(event, &source) != nil {
		return bad
	}
	switch result["type"] {
	case "rejected":
		if len(result) == 2 {
			switch result["reason"] {
			case "invalid", "limit", "denied", "unavailable_slot", "conflict":
				return nil
			}
		}
	case "query.page":
		if len(result) != 11 || request.Type != "query" || request.PluginID != source.PluginID || request.ConversationID != source.ConversationID || request.Version != source.Version ||
			result["apiVersion"] != "1.0" || result["query"] != request.Query || result["pluginId"] != request.PluginID || result["conversationId"] != request.ConversationID || result["version"] != request.Version ||
			request.PageToken == nil || result["requestPageToken"] != *request.PageToken || result["sideEffects"] != json.Number("0") {
			return bad
		}
		items, ok := result["items"].([]any)
		if !ok || float64(len(items)) > request.PageSize || len(items) > 100 {
			return bad
		}
		more, ok := result["hasMore"].(bool)
		if !ok {
			return bad
		}
		next, ok := result["nextPageToken"].(string)
		if !ok || more != (next != "") || more && (len(items) == 0 || next == *request.PageToken) {
			return bad
		}
		if (request.Query == "conversation" || request.Query == "friendship") && (more || len(items) > 1) {
			return bad
		}
		for _, r := range items {
			if !validRow(request.Query, source.ConversationID, source.ActorID, r) {
				return bad
			}
		}
		return nil
	case "action.committed":
		if request.Call.PluginID != source.PluginID || request.Call.ConversationID != source.ConversationID || request.Call.Version != source.Version || !wireID.MatchString(request.Call.RequestID) || !strings.EqualFold(request.Call.RequestID, resultString(result, "requestId")) {
			return bad
		}
		switch request.Call.Action {
		case "send_message":
			if len(result) == 4 && wireID.MatchString(resultString(result, "messageId")) && resultSeq(result["seq"]) {
				return nil
			}
		case "plugin_state", "ui":
			if len(result) == 2 {
				return nil
			}
		}
	}
	return bad
}
