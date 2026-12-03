package core

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"slices"
	"strconv"
	"strings"
	"unicode/utf8"

	"github.com/jackc/pgx/v5"
)

// encoding/json accepts duplicate names and replaces isolated surrogate escapes.
// The ABI requires rejecting either before a bridge operation is dispatched.
func wasmObject(raw []byte) (regObject, bool) {
	if len(raw) == 0 || len(raw) > 65536 || !utf8.Valid(raw) || !json.Valid(raw) {
		return nil, false
	}
	for i := 0; i < len(raw); i++ {
		if raw[i] != '\\' {
			continue
		}
		i++
		if raw[i] != 'u' {
			continue
		}
		code, _ := strconv.ParseUint(string(raw[i+1:i+5]), 16, 16)
		i += 4
		if code >= 0xdc00 && code <= 0xdfff {
			return nil, false
		}
		if code >= 0xd800 && code <= 0xdbff {
			if i+6 >= len(raw) || raw[i+1] != '\\' || raw[i+2] != 'u' {
				return nil, false
			}
			low, _ := strconv.ParseUint(string(raw[i+3:i+7]), 16, 16)
			if low < 0xdc00 || low > 0xdfff {
				return nil, false
			}
			i += 6
		}
	}
	type level struct {
		names    map[string]bool
		wantName bool
	}
	d := json.NewDecoder(bytes.NewReader(raw))
	d.UseNumber()
	var stack []level
	for {
		token, err := d.Token()
		if errors.Is(err, io.EOF) {
			break
		}
		if err != nil {
			return nil, false
		}
		delim, _ := token.(json.Delim)
		if delim == '}' || delim == ']' {
			stack = stack[:len(stack)-1]
			continue
		}
		if len(stack) > 0 {
			head := &stack[len(stack)-1]
			if head.names != nil {
				if head.wantName {
					k, ok := token.(string)
					if !ok || head.names[k] {
						return nil, false
					}
					head.names[k] = true
				}
				head.wantName = !head.wantName
			}
		}
		switch delim {
		case '{':
			stack = append(stack, level{map[string]bool{}, true})
		case '[':
			stack = append(stack, level{})
		}
	}
	var obj regObject
	d = json.NewDecoder(bytes.NewReader(raw))
	d.UseNumber()
	if d.Decode(&obj) != nil || obj == nil {
		return nil, false
	}
	return obj, true
}

func wasmNumeric(n json.Number) (json.Number, bool) {
	m := syncNumber.FindStringSubmatch(n.String())
	if m == nil {
		return "", false
	}
	digits := strings.TrimLeft(m[2]+m[3], "0")
	if digits == "" {
		return json.Number("0"), true
	}
	var exp int64
	if m[4] != "" {
		e, err := strconv.ParseInt(m[4], 10, 32)
		if err != nil {
			return "", false
		}
		exp = e
	}
	coefficient := strings.TrimRight(digits, "0")
	power := exp - int64(len(m[3])) + int64(len(digits)-len(coefficient))
	if power < -16383 || int64(len(coefficient))+power > 131072 {
		return "", false
	}
	return json.Number(m[1] + coefficient + "e" + strconv.FormatInt(power, 10)), true
}

// Normalize numbers losslessly and visit nested keys as well as values.
// PostgreSQL can reject an unnormalized spelling of a representable number.
func storageJSON(args regObject) ([]byte, bool) {
	pending := []any{args}
	for len(pending) > 0 {
		i := len(pending) - 1
		item := pending[i]
		pending = pending[:i]
		switch v := item.(type) {
		case regObject:
			for k, entry := range v {
				if strings.IndexByte(k, 0) >= 0 {
					return nil, false
				}
				if n, ok := entry.(json.Number); ok {
					n, ok = wasmNumeric(n)
					if !ok {
						return nil, false
					}
					v[k] = n
				} else {
					pending = append(pending, entry)
				}
			}
		case []any:
			for index, entry := range v {
				if n, ok := entry.(json.Number); ok {
					n, ok = wasmNumeric(n)
					if !ok {
						return nil, false
					}
					v[index] = n
				} else {
					pending = append(pending, entry)
				}
			}
		case string:
			if strings.IndexByte(v, 0) >= 0 {
				return nil, false
			}
		}
	}
	return regCanonical(args), true
}

type guestCall struct {
	doc, args                      regObject
	action, query, slot, id, token string
	size                           int
}

func wasmString(m regObject, key string) string { s, _ := m[key].(string); return s }
func wasmKeys(m regObject, keys ...string) bool {
	if len(m) != len(keys) {
		return false
	}
	for _, k := range keys {
		if _, ok := m[k]; !ok {
			return false
		}
	}
	return true
}
func parseGuestCall(raw []byte, schemas regSchemas) (guestCall, bool) {
	var c guestCall
	obj, ok := wasmObject(raw)
	if !ok {
		return c, false
	}
	if obj["type"] == "query" {
		c.doc = obj
		c.query = wasmString(obj, "query")
		if !wasmKeys(obj, "apiVersion", "type", "pluginId", "version", "conversationId", "query", "pageSize", "pageToken") || obj["apiVersion"] != "1.0" || !groupID.MatchString(strings.ToLower(wasmString(obj, "conversationId"))) || !groupID.MatchString(strings.ToLower(wasmString(obj, "pluginId"))) || wasmString(obj, "version") == "" {
			return c, false
		}
		switch c.query {
		case "conversation", "members", "messages", "friendship":
		default:
			return c, false
		}
		c.token, ok = obj["pageToken"].(string)
		if !ok {
			return c, false
		}
		n, ok := obj["pageSize"].(json.Number)
		if !ok {
			return c, false
		}
		size, ok := syncInteger(json.RawMessage(n.String()), 101)
		if !ok || size < 1 || size > 100 {
			return c, false
		}
		c.size = int(size)
		return c, true
	}
	c.doc, ok = obj["call"].(regObject)
	if !ok || !wasmKeys(obj, "call", "args") || !schemas.matches(c.doc, schemas["v1/Action"], "v1/") {
		return c, false
	}
	c.args, ok = obj["args"].(regObject)
	if !ok {
		return c, false
	}
	// PostgreSQL compares the UUID key by value; the ABI echoes its wire spelling.
	c.id = wasmString(c.doc, "requestId")
	c.action = wasmString(c.doc, "action")
	switch c.action {
	case "send_message":
		n := utf8.RuneCountInString(wasmString(c.args, "text"))
		return c, wasmKeys(c.args, "text") && n >= 1 && n <= 4096
	case "plugin_state":
		if wasmString(c.args, "key") == "" {
			return c, false
		}
		switch c.args["op"] {
		case "delete":
			return c, wasmKeys(c.args, "op", "key")
		case "put":
			return c, wasmKeys(c.args, "op", "key", "value")
		}
	case "ui":
		c.slot = wasmString(c.args, "slot")
		return c, wasmKeys(c.args, "slot") && slices.Contains([]string{"page", "modal", "panel", "menu", "form", "toolbar", "message_renderer"}, c.slot)
	}
	return c, false
}
func rejected(reason string) regObject { return regObject{"type": "rejected", "reason": reason} }

func (s *authService) wasmCall(ctx context.Context, b wasmBinding, c guestCall) (result regObject, violation bool, err error) {
	tx, err := s.db.Begin(ctx)
	if err != nil {
		return nil, false, err
	}
	defer groupRollback(ctx, tx, &err)
	capability, perm := "actions", "action."+c.action
	if c.query != "" {
		capability, perm = "queries", "query."+c.query
	}
	_, authorized, err := wasmGrant(ctx, tx, b, capability, perm, c.slot)
	if err != nil {
		return nil, false, err
	}
	authorized = authorized && c.doc["pluginId"] == b.plugin && c.doc["conversationId"] == b.conversation && c.doc["version"] == b.version
	result = rejected("denied")
	if c.query != "" {
		if authorized {
			result, err = wasmQuery(ctx, tx, b, c)
			violation = result["type"] == "rejected" && result["reason"] == "limit"
		}
	} else {
		outcome := "denied"
		if authorized {
			result, outcome, err = wasmAction(ctx, tx, b, c)
		}
		if err == nil {
			_, err = tx.Exec(ctx, `INSERT INTO wasm_action_attempts(conversation_id,plugin_id,version,event_id,request_id,action,outcome) VALUES($1,$2,$3,$4,$5,$6,$7)`, b.conversation, b.plugin, b.version, b.event, c.id, c.action, outcome)
		}
		violation = outcome == "limit"
	}
	if err != nil {
		return nil, false, err
	}
	if err = tx.Commit(ctx); err != nil {
		return nil, false, fmt.Errorf("Wasm bridge commit unconfirmed: %w", err)
	}
	return result, violation, nil
}

func wasmQuery(ctx context.Context, tx pgx.Tx, b wasmBinding, c guestCall) (regObject, error) {
	var query string
	args := []any{b.conversation}
	switch c.query {
	case "conversation":
		if c.token != "" {
			return rejected("invalid"), nil
		}
		query = `SELECT jsonb_build_object('conversationId',conversation_id,'kind',kind),'' FROM conversations WHERE conversation_id=$1`
	case "friendship":
		if c.token != "" {
			return rejected("invalid"), nil
		}
		query = `SELECT jsonb_build_object('peerUserId',CASE WHEN user_low_id=$2 THEN user_high_id ELSE user_low_id END),''
   FROM friendships WHERE direct_conversation_id=$1 AND (user_low_id=$2 OR user_high_id=$2)`
		args = append(args, b.actor)
	case "members":
		if c.token != "" && !groupID.MatchString(c.token) {
			return rejected("invalid"), nil
		}
		query = `SELECT jsonb_build_object('userId',user_id),user_id::text FROM conversation_members
   WHERE conversation_id=$1 AND left_at IS NULL AND (NULLIF($2,'') IS NULL OR user_id>NULLIF($2,'')::uuid)
   ORDER BY user_id LIMIT $3`
		args = append(args, c.token, c.size+1)
	case "messages":
		var after int64
		if c.token != "" {
			n, e := strconv.ParseInt(c.token, 10, 64)
			if e != nil || n < 1 || strconv.FormatInt(n, 10) != c.token {
				return rejected("invalid"), nil
			}
			after = n
		}
		query = `SELECT jsonb_build_object('messageId',server_message_id,'seq',seq,'senderId',sender_id,'text',text_body),seq::text
   FROM messages WHERE conversation_id=$1 AND kind='TEXT' AND seq>$2 ORDER BY seq LIMIT $3`
		args = append(args, after, c.size+1)
	}
	rows, err := tx.Query(ctx, query, args...)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	var records []json.RawMessage
	var cursors []string
	for rows.Next() {
		var data []byte
		var cursor string
		if err = rows.Scan(&data, &cursor); err != nil {
			return nil, err
		}
		records = append(records, json.RawMessage(data))
		cursors = append(cursors, cursor)
	}
	if err = rows.Err(); err != nil {
		return nil, err
	}
	if records == nil {
		records = []json.RawMessage{}
	}
	page := regObject{"apiVersion": "1.0", "type": "query.page", "pluginId": b.plugin, "version": b.version,
		"conversationId": b.conversation, "query": c.query, "requestPageToken": c.token, "sideEffects": 0}
	for n := min(c.size, len(records)); n >= 0; n-- {
		more := n < len(records)
		if n == 0 && more {
			return rejected("limit"), nil
		}
		next := ""
		if more {
			next = cursors[n-1]
		}
		page["items"], page["hasMore"], page["nextPageToken"] = records[:n], more, next
		if len(regCanonical(page)) <= 65536 {
			return page, nil
		}
	}
	return rejected("limit"), nil
}

const wasmStateBytes = `CASE WHEN getdatabaseencoding()='UTF8'
  THEN octet_length(key)::bigint + octet_length(value::text)
  ELSE octet_length(convert_to(key,'UTF8'))::bigint + octet_length(convert_to(value::text,'UTF8')) END`

// A non-growing replacement is always allowed, including for an old instance
// already over quota. Only growth needs the sum of the other keys.
const wasmExceedsQuota = `WITH input(conversation_id,plugin_id,key,value) AS (VALUES ($1::uuid,$2::text,$3::text,$4::jsonb)),
proposed AS (SELECT input.*, ` + wasmStateBytes + ` AS bytes FROM input)
SELECT CASE WHEN p.bytes <= (SELECT ` + wasmStateBytes + ` FROM plugin_kv k
         WHERE (k.conversation_id,k.plugin_id,k.key)=(p.conversation_id,p.plugin_id,p.key))
  THEN false
  ELSE p.bytes + (SELECT COALESCE(sum(` + wasmStateBytes + `),0) FROM plugin_kv k
         WHERE (k.conversation_id,k.plugin_id)=(p.conversation_id,p.plugin_id) AND k.key<>p.key) > 4194304
  END FROM proposed p`

func wasmAction(ctx context.Context, tx pgx.Tx, b wasmBinding, c guestCall) (regObject, string, error) {
	args, ok := storageJSON(c.args)
	if !ok {
		return rejected("invalid"), "invalid", nil
	}
	committed := regObject{"type": "action.committed", "requestId": c.id}
	var matches bool
	var messageID *string
	var seq *int64
	err := tx.QueryRow(ctx, `SELECT (s.actor_id=$4 AND r.action=$5 AND r.arguments=$6::jsonb),r.message_id,m.seq
 FROM wasm_action_receipts r JOIN wasm_event_sources s USING(event_id,conversation_id)
 LEFT JOIN messages m ON m.server_message_id=r.message_id
 WHERE r.conversation_id=$1 AND r.plugin_id=$2 AND r.request_id=$3`, b.conversation, b.plugin, c.id, b.actor, c.action, string(args)).Scan(&matches, &messageID, &seq)
	if err == nil {
		if !matches {
			return rejected("conflict"), "conflict", nil
		}
		if messageID != nil {
			committed["messageId"], committed["seq"] = *messageID, *seq
		}
		return committed, "replayed", nil
	}
	if !errors.Is(err, pgx.ErrNoRows) {
		return nil, "", err
	}
	switch c.action {
	case "send_message":
		request, err := uuid()
		if err != nil {
			return nil, "", err
		}
		var next int64
		if err = tx.QueryRow(ctx, `SELECT next_seq FROM conversations WHERE conversation_id=$1 FOR UPDATE`, b.conversation).Scan(&next); err != nil {
			return nil, "", err
		}
		m, err := insertTextMessage(ctx, tx, b.conversation, b.actor, request, next, textContent{Kind: "TEXT", Text: wasmString(c.args, "text")})
		if err != nil {
			return nil, "", err
		}
		messageID = &m.MessageID
		committed["messageId"], committed["seq"] = m.MessageID, m.Seq
	case "plugin_state":
		key := wasmString(c.args, "key")
		if c.args["op"] == "delete" {
			_, err = tx.Exec(ctx, `DELETE FROM plugin_kv WHERE conversation_id=$1 AND plugin_id=$2 AND key=$3`, b.conversation, b.plugin, key)
		} else {
			value := string(regCanonical(c.args["value"]))
			var exceeds bool
			err = tx.QueryRow(ctx, wasmExceedsQuota, b.conversation, b.plugin, key, value).Scan(&exceeds)
			if err != nil {
				return nil, "", err
			}
			if exceeds {
				return rejected("limit"), "limit", nil
			}
			_, err = tx.Exec(ctx, `INSERT INTO plugin_kv(conversation_id,plugin_id,key,value,schema_version) VALUES($1,$2,$3,$4::jsonb,1)
    ON CONFLICT(conversation_id,plugin_id,key) DO UPDATE SET value=EXCLUDED.value`, b.conversation, b.plugin, key, value)
		}
		if err != nil {
			return nil, "", err
		}
	case "ui":
		// A client-side authorized slot consumer is introduced by the UI task.
		return rejected("unavailable_slot"), "unavailable_slot", nil
	default:
		return nil, "", errors.New("unsupported validated action")
	}
	_, err = tx.Exec(ctx, `INSERT INTO wasm_action_receipts(conversation_id,plugin_id,request_id,version,event_id,action,arguments,message_id)
 VALUES($1,$2,$3,$4,$5,$6,$7::jsonb,$8)`, b.conversation, b.plugin, c.id, b.version, b.event, c.action, string(args), messageID)
	return committed, "committed", err
}
