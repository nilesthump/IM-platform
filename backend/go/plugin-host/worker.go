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
func (p *workerProcess) interrupt() error {
	inErr, outErr := p.in.Close(), p.out.Close()
	if p.cmd.ProcessState != nil {
		return errors.Join(inErr, outErr)
	}
	killErr := p.cmd.Process.Kill()
	if errors.Is(killErr, os.ErrProcessDone) {
		killErr = nil // Wait still confirms the child's exit.
	}
	return errors.Join(inErr, outErr, killErr)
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
	module, rawEvent, binding, poll, err := decodeClaim(data)
	if err != nil {
		log.Printf("Wasm claim failed validation: %v", err)
		w.WriteHeader(502)
		return
	}
	key := resultString(binding, "conversationId") + "/" + resultString(binding, "pluginId")
	slot, ok := h.reserve(key)
	if !ok {
		w.WriteHeader(429)
		return
	}
	if h.processes[slot] == nil {
		h.processes[slot], err = startWorker()
		if err != nil {
			h.release(slot, key)
			log.Printf("Wasm worker startup failed: %v", err)
			w.WriteHeader(503)
			return
		}
	}
	p := h.processes[slot]
	outcome, err := supervise(ctx, p.interrupt, func() (string, error) {
		return h.execute(ctx, p, command.Token, module, rawEvent, poll)
	})
	if err != nil {
		waitErr := h.reap(slot, key, 2*time.Second)
		id := "eventId"
		if rawEvent == nil {
			id = "operationId"
		}
		log.Printf("Wasm worker failed for %s %s: %v (termination: %v)", id, resultString(binding, id), err, waitErr)
		w.WriteHeader(502)
		return
	}
	h.release(slot, key)
	w.Header().Set("Content-Type", "application/json")
	if err = json.NewEncoder(w).Encode(map[string]string{"outcome": outcome}); err != nil {
		log.Printf("Wasm result delivery failed (%T)", err)
	}
}

func supervise(ctx context.Context, interrupt func() error, exchange func() (string, error)) (string, error) {
	interrupted := make(chan error, 1)
	stop := context.AfterFunc(ctx, func() { interrupted <- interrupt() })
	outcome, err := exchange()
	if !stop() {
		return "", errors.Join(err, ctx.Err(), <-interrupted)
	}
	if err != nil || ctx.Err() != nil {
		return "", errors.Join(err, ctx.Err(), interrupt())
	}
	return outcome, nil
}

func (h *workerHost) release(slot int, key string) {
	h.mu.Lock()
	defer h.mu.Unlock()
	delete(h.instances, key)
	h.busy[slot] = false
}

// Wait once per failed child. A late exit releases both reservations only
// after the OS has confirmed termination, even if the HTTP request has ended.
func (h *workerHost) reap(slot int, key string, timeout time.Duration) error {
	p := h.processes[slot]
	done := make(chan error)
	deadline := make(chan struct{})
	go func() {
		err := p.cmd.Wait()
		if p.cmd.ProcessState != nil {
			h.processes[slot] = nil
			h.release(slot, key)
		} else {
			log.Printf("Cannot confirm Wasm worker termination for %s: %v", key, err)
		}
		select {
		case done <- err:
		case <-deadline:
			log.Printf("Late Wasm worker reap for %s: %v", key, err)
		}
	}()
	select {
	case err := <-done:
		return err
	case <-time.After(timeout):
		close(deadline)
		return errors.New("Wasm worker termination not confirmed before deadline")
	}
}
func (h *workerHost) execute(ctx context.Context, p *workerProcess, token string, module, event []byte, poll bool) (string, error) {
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
	mode := byte('E')
	if event == nil {
		mode = 'H'
	}
	if err = p.send(mode, event); err != nil {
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
			if event == nil {
				return "", errors.New("unexpected bridge request during Wasm preflight")
			}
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
				if err = validBridgeReply(q, b, event, violation, poll); err != nil {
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
// duplicate or case-folded names cannot select a different module or binding.
// Only a validated preflight has a nil event and may send an empty H frame.
func decodeClaim(raw []byte) ([]byte, json.RawMessage, map[string]any, bool, error) {
	bad := errors.New("invalid Wasm claim")
	d := json.NewDecoder(bytes.NewReader(raw))
	if token, err := d.Token(); err != nil || token != json.Delim('{') {
		return nil, nil, nil, false, bad
	}
	var rawBinding json.RawMessage
	var preflight, poll bool
	var module []byte
	for d.More() {
		name, err := d.Token()
		if err != nil {
			return nil, nil, nil, false, err
		}
		switch name {
		case "event", "preflight", "pollEvent":
			poll = name == "pollEvent"
			preflight = name == "preflight"
			if rawBinding != nil || d.Decode(&rawBinding) != nil || len(rawBinding) > mailboxSize {
				return nil, nil, nil, false, bad
			}
		case "module":
			var encoded string
			if module != nil || d.Decode(&encoded) != nil {
				return nil, nil, nil, false, bad
			}
			module, err = base64.StdEncoding.DecodeString(encoded)
			if err != nil || len(module) == 0 || len(module) > moduleLimit {
				return nil, nil, nil, false, bad
			}
		default:
			return nil, nil, nil, false, bad
		}
	}
	if token, err := d.Token(); err != nil || token != json.Delim('}') || module == nil {
		return nil, nil, nil, false, bad
	}
	if _, err := d.Token(); err != io.EOF {
		return nil, nil, nil, false, bad
	}
	binding, err := wireObject(rawBinding)
	if err != nil {
		return nil, nil, nil, false, err
	}
	if preflight {
		if !validPreflight(binding) {
			return nil, nil, nil, false, bad
		}
		return module, nil, binding, false, nil
	}
	if !validEvent(binding, poll) {
		return nil, nil, nil, false, bad
	}
	return module, rawBinding, binding, poll, nil
}

var registryVersion = regexp.MustCompile("^[0-9]+[.][0-9]+[.][0-9]+(-[a-z0-9-]+)?$")

func validPreflight(binding map[string]any) bool {
	for _, field := range []string{"conversationId", "pluginId", "operationId"} {
		id := resultString(binding, field)
		if !wireID.MatchString(id) || id != strings.ToLower(id) {
			return false
		}
	}
	version := resultString(binding, "version")
	return len(binding) == 4 && len(version) <= 64 && registryVersion.MatchString(version)
}

func validEvent(event map[string]any, poll bool) bool {
	id := func(obj map[string]any, name string) bool { return wireID.MatchString(resultString(obj, name)) }
	if len(event) != 7 || !id(event, "eventId") || !id(event, "conversationId") ||
		!id(event, "actorId") || !id(event, "pluginId") || resultString(event, "version") == "" {
		return false
	}
	p, ok := event["payload"].(map[string]any)
	if !ok {
		return false
	}
	if poll {
		v := resultString(event, "version")
		if len(v) > 64 || !registryVersion.MatchString(v) {
			return false
		}
		for _, field := range []string{"eventId", "conversationId", "actorId", "pluginId"} {
			if s := resultString(event, field); s != strings.ToLower(s) {
				return false
			}
		}
		if event["event"] == "poll.vote" {
			id := resultString(p, "messageId")
			return len(p) == 2 && wireID.MatchString(id) && id == strings.ToLower(id) &&
				(p["choice"] == json.Number("0") || p["choice"] == json.Number("1"))
		}
		if event["event"] != "message.created" {
			return false
		}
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
type replyArgs struct {
	op       string
	storable bool
}

func bridgeRequestFields(raw []byte, args *replyArgs) (map[string]json.RawMessage, error) {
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
			err = args.read(d)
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

func (args *replyArgs) read(d *json.Decoder) error {
	if tok, err := d.Token(); err != nil || tok != json.Delim('{') {
		return errors.New("invalid Wasm Action args")
	}
	args.storable = true
	for d.More() {
		key, err := d.Token()
		if err != nil {
			return err
		}
		if key == "op" {
			if err := d.Decode(&args.op); err != nil {
				return err
			}
		} else if err := args.readValue(d); err != nil {
			return err
		}
	}
	_, err := d.Token()
	return err
}

func (args *replyArgs) readValue(d *json.Decoder) error {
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
				args.storable = false
			}
		case json.Number:
			if !storableNumber(v.String()) {
				args.storable = false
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

// Compare ballot integers exactly. Different JSON spellings of 0 or 1 are
// permitted, but a rounded decimal cannot stand in for the bound choice.
func sameChoice(raw any, want any) bool {
	n, ok := raw.(json.Number)
	if !ok {
		return false
	}
	mantissa, exp, hasExp := strings.Cut(strings.ToLower(n.String()), "e")
	whole, fraction, _ := strings.Cut(strings.TrimPrefix(mantissa, "-"), ".")
	digits := strings.TrimLeft(whole+fraction, "0")
	if digits == "" {
		return want == json.Number("0")
	}
	if want != json.Number("1") || strings.HasPrefix(mantissa, "-") || strings.TrimRight(digits, "0") != "1" {
		return false
	}
	var power int64
	if hasExp {
		var err error
		power, err = strconv.ParseInt(exp, 10, 32)
		if err != nil {
			return false
		}
	}
	return int64(len(digits)-1-len(fraction))+power == 0
}

func validPollReply(q, event []byte, result map[string]any) error {
	bad := errors.New("invalid poll bridge reply")
	e, err := wireObject(event)
	if err != nil {
		return err
	}
	obj, err := wireObject(q)
	if err != nil {
		return err
	}
	call, _ := obj["call"].(map[string]any)
	args, _ := obj["args"].(map[string]any)
	if len(obj) != 2 || len(call) != 7 || call["apiVersion"] != "1.1" || call["type"] != "action" || args == nil {
		return bad
	}
	if result["type"] == "rejected" && result["reason"] == "denied" {
		return nil
	}
	if call["pluginId"] != e["pluginId"] || call["version"] != e["version"] || call["conversationId"] != e["conversationId"] || call["requestId"] != e["eventId"] {
		return bad
	}
	committed := result["type"] == "action.committed" && result["requestId"] == e["eventId"]
	refused := result["type"] == "rejected"
	if e["event"] == "poll.vote" && call["action"] == "record_vote" {
		ballot, _ := e["payload"].(map[string]any)
		if refused && result["reason"] == "conflict" {
			return nil
		}
		if len(args) != 2 || args["messageId"] != ballot["messageId"] || !sameChoice(args["choice"], ballot["choice"]) {
			return bad
		}
		if committed && len(result) == 2 || refused && result["reason"] == "limit" {
			return nil
		}
	}
	if e["event"] == "message.created" && call["action"] == "send_plugin_message" {
		options, _ := args["options"].([]any)
		if len(args) != 3 || len(options) != 2 || utf8.RuneCountInString(resultString(args, "question")) > 256 ||
			utf8.RuneCountInString(resultString(args, "fallbackText")) > 4096 {
			return bad
		}
		storable := true
		for _, v := range []any{options[0], options[1], args["question"], args["fallbackText"]} {
			s, ok := v.(string)
			if !ok || s == "" {
				return bad
			}
			if strings.IndexByte(s, 0) >= 0 {
				storable = false
			}
		}
		if options[0] == options[1] || utf8.RuneCountInString(options[0].(string)) > 128 || utf8.RuneCountInString(options[1].(string)) > 128 {
			return bad
		}
		if !storable {
			if refused && result["reason"] == "invalid" {
				return nil
			}
			return bad
		}
		if refused && result["reason"] == "conflict" || committed && len(result) == 4 && wireID.MatchString(resultString(result, "messageId")) && resultSeq(result["seq"]) {
			return nil
		}
	}
	return bad
}

func validBridgeReply(q, b, event []byte, violation, poll bool) error {
	bad := errors.New("invalid Core bridge reply")
	result, err := wireObject(b)
	if err != nil {
		return err
	}
	if violation != (result["type"] == "rejected" && result["reason"] == "limit") {
		return errors.New("inconsistent resource violation")
	}
	rejected := result["type"] == "rejected"
	if rejected && len(result) != 2 {
		return bad
	}
	if poll {
		return validPollReply(q, event, result)
	}
	var args replyArgs
	envelope, err := bridgeRequestFields(q, &args)
	if err != nil {
		return err
	}
	callBytes, action := envelope["call"]
	if action {
		if _, hasArgs := envelope["args"]; len(envelope) != 2 || !hasArgs {
			return bad
		}
	} else {
		callBytes = q
	}
	call, err := wireObject(callBytes)
	if err != nil {
		return err
	}
	var source struct{ ActorID, ConversationID, PluginID, Version string }
	if json.Unmarshal(event, &source) != nil || call["apiVersion"] != "1.0" || resultString(call, "version") == "" ||
		!wireID.MatchString(resultString(call, "pluginId")) || !wireID.MatchString(resultString(call, "conversationId")) {
		return bad
	}
	var size float64
	pageToken, tokenOK := call["pageToken"].(string)
	if action {
		if len(call) != 7 || call["type"] != "action" || !wireID.MatchString(resultString(call, "requestId")) {
			return bad
		}
		switch call["action"] {
		case "plugin_state":
			if args.op != "put" && args.op != "delete" {
				return bad
			}
		case "send_message", "ui":
		default:
			return bad
		}
	} else {
		pageSize, ok := call["pageSize"].(json.Number)
		if len(call) != 8 || call["type"] != "query" || !tokenOK || !ok {
			return bad
		}
		size, err = pageSize.Float64()
		if err != nil || size < 1 || size > 100 || size != float64(int(size)) {
			return bad
		}
		switch call["query"] {
		case "conversation", "friendship", "messages", "members":
		default:
			return bad
		}
	}
	if rejected && result["reason"] == "denied" {
		return nil
	}
	if call["pluginId"] != source.PluginID || call["conversationId"] != source.ConversationID || call["version"] != source.Version {
		return bad
	}
	if action && !args.storable {
		if rejected && result["reason"] == "invalid" {
			return nil
		}
		return bad
	}
	if rejected {
		switch result["reason"] {
		case "invalid":
			if !action && pageToken != "" {
				return nil
			}
		case "conflict":
			if action {
				return nil
			}
		case "limit":
			if !action || call["action"] == "plugin_state" && args.op == "put" {
				return nil
			}
		case "unavailable_slot":
			if action && call["action"] == "ui" {
				return nil
			}
		}
		return bad
	}
	switch result["type"] {
	case "query.page":
		query := resultString(call, "query")
		if len(result) != 11 || action ||
			result["apiVersion"] != "1.0" || result["query"] != query || result["pluginId"] != source.PluginID || result["conversationId"] != source.ConversationID || result["version"] != source.Version ||
			result["requestPageToken"] != pageToken || result["sideEffects"] != json.Number("0") {
			return bad
		}
		items, ok := result["items"].([]any)
		if !ok || float64(len(items)) > size {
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
		if !action || result["requestId"] != resultString(call, "requestId") {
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
