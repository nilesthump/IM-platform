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
	if flags := resp.Header.Values("X-Wasm-Violation"); len(flags) > 0 {
		if path != "/__wasm/call" || resp.StatusCode != http.StatusOK || len(flags) != 1 || flags[0] != "1" {
			return 0, nil, nil, errors.New("invalid resource violation header")
		}
	}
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
				violation := hdr.Get("X-Wasm-Violation") == "1"
				if err = validBridgeReply(q, b, event, violation); err != nil {
					return "", err
				}
				if violation {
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

var wireDateTime = regexp.MustCompile(`^[0-9]{4}-[0-9]{2}-[0-9]{2}[Tt]([01][0-9]|2[0-3]):[0-5][0-9]:[0-5][0-9](\.[0-9]+)?(Z|[+-]([01][0-9]|2[0-3]):[0-5][0-9])$`)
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
		stamp := resultString(p, "createdAt")
		if !wireDateTime.MatchString(stamp) || strings.HasPrefix(stamp, "0000") {
			return false
		}
		_, err := time.Parse(time.DateOnly, stamp[:10])
		return err == nil && length >= 1 && length <= 4096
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
		return len(row) == 1 && id("peerUserId") && !strings.EqualFold(resultString(row, "peerUserId"), actor)
	case "members":
		return len(row) == 1 && id("userId")
	case "messages":
		n := utf8.RuneCountInString(resultString(row, "text"))
		return len(row) == 4 && id("messageId") && id("senderId") && resultSeq(row["seq"]) && n >= 1 && n <= 4096
	}
	return false
}

// Core has validated the request shape. Keep its typed envelope fields for
// binding the reply and scan the arbitrary Action args without decoding a tree.
func bridgeRequestFields(raw []byte) (map[string]json.RawMessage, error) {
	d := json.NewDecoder(bytes.NewReader(raw))
	d.UseNumber()
	if tok, err := d.Token(); err != nil || tok != json.Delim('{') {
		return nil, errors.New("invalid Wasm request envelope")
	}
	fields := map[string]json.RawMessage{}
	for d.More() {
		token, err := d.Token()
		key, ok := token.(string)
		if err != nil || !ok {
			return nil, errors.New("invalid Wasm request field")
		}
		if _, exists := fields[key]; exists {
			return nil, errors.New("duplicate Wasm request field")
		}
		var value json.RawMessage
		if key == "args" {
			err = checkStorableArgs(d)
		} else {
			err = d.Decode(&value)
		}
		if err != nil {
			return nil, err
		}
		fields[key] = value
	}
	if tok, err := d.Token(); err != nil || tok != json.Delim('}') {
		return nil, errors.New("incomplete Wasm request envelope")
	}
	if _, err := d.Token(); err != io.EOF {
		return nil, errors.New("trailing Wasm request data")
	}
	return fields, nil
}

func checkStorableArgs(d *json.Decoder) error {
	depth := 0
	for {
		token, err := d.Token()
		if err != nil {
			return err
		}
		switch v := token.(type) {
		case json.Delim:
			switch v {
			case '{', '[':
				depth++
			case '}', ']':
				depth--
			}
		case string:
			if strings.IndexByte(v, 0) >= 0 {
				return errors.New("Core reply requires storable Action strings")
			}
		case json.Number:
			if !storableNumber(v.String()) {
				return errors.New("Core reply requires storable Action numbers")
			}
		}
		if depth == 0 {
			return nil
		}
	}
}

func storableNumber(number string) bool {
	mantissa := strings.TrimPrefix(number, "-")
	exponent := ""
	if i := strings.IndexAny(mantissa, "eE"); i >= 0 {
		mantissa, exponent = mantissa[:i], mantissa[i+1:]
	}
	whole, fraction, _ := strings.Cut(mantissa, ".")
	digits := strings.TrimLeft(whole+fraction, "0")
	if digits == "" {
		return true
	}
	var power int64
	if exponent != "" {
		var err error
		power, err = strconv.ParseInt(exponent, 10, 32)
		if err != nil {
			return false
		}
	}
	power -= int64(len(fraction))
	integerDigits := int64(len(digits)) + power
	significantDigits := int64(len(strings.TrimRight(digits, "0")))
	return integerDigits <= 131072 && significantDigits-integerDigits <= 16383
}

func validBridgeReply(q, b, event []byte, violation bool) error {
	bad := errors.New("invalid Core bridge reply")
	result, err := wireObject(b)
	if err != nil {
		return err
	}
	if violation != (result["type"] == "rejected" && result["reason"] == "limit") {
		return errors.New("inconsistent resource violation")
	}
	rejected := result["type"] == "rejected"
	if rejected {
		if len(result) != 2 {
			return bad
		}
		switch result["reason"] {
		case "invalid", "denied":
			return nil
		case "limit", "unavailable_slot", "conflict":
		default:
			return bad
		}
	}
	envelope, err := bridgeRequestFields(q)
	if err != nil {
		return err
	}
	if rejected {
		return nil
	}
	callBytes := q
	if result["type"] == "action.committed" {
		if _, hasArgs := envelope["args"]; len(envelope) != 2 || !hasArgs {
			return bad
		}
		callBytes = envelope["call"]
	}
	call, err := wireObject(callBytes)
	if err != nil {
		return err
	}
	var source struct{ ActorID, ConversationID, PluginID, Version string }
	if json.Unmarshal(event, &source) != nil || call["apiVersion"] != "1.0" || call["pluginId"] != source.PluginID ||
		call["conversationId"] != source.ConversationID || call["version"] != source.Version {
		return bad
	}
	switch result["type"] {
	case "query.page":
		query := resultString(call, "query")
		switch query {
		case "conversation", "friendship", "messages", "members":
		default:
			return bad
		}
		pageToken, tokenOK := call["pageToken"].(string)
		if len(result) != 11 || call["type"] != "query" ||
			result["apiVersion"] != "1.0" || result["query"] != query || result["pluginId"] != source.PluginID || result["conversationId"] != source.ConversationID || result["version"] != source.Version ||
			!tokenOK || result["requestPageToken"] != pageToken || result["sideEffects"] != json.Number("0") {
			return bad
		}
		pageSize, ok := call["pageSize"].(json.Number)
		if !ok {
			return bad
		}
		size, err := pageSize.Float64()
		items, ok := result["items"].([]any)
		if err != nil || size < 1 || size > 100 || size != float64(int(size)) || !ok || float64(len(items)) > size {
			return bad
		}
		more, ok := result["hasMore"].(bool)
		if !ok {
			return bad
		}
		next, ok := result["nextPageToken"].(string)
		if !ok || more != (next != "") || more && (len(items) == 0 || next == pageToken) {
			return bad
		}
		if (query == "conversation" || query == "friendship") && (more || len(items) > 1) {
			return bad
		}
		for _, r := range items {
			if !validRow(query, source.ConversationID, source.ActorID, r) {
				return bad
			}
		}
		return nil
	case "action.committed":
		if call["type"] != "action" || !wireID.MatchString(resultString(call, "requestId")) || result["requestId"] != resultString(call, "requestId") {
			return bad
		}
		switch call["action"] {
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
