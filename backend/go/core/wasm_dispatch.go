package core

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"log"
	"net/http"
	"os"
	"slices"
	"strings"
	"sync"
	"time"
)

type wasmInvocation struct {
	binding         wasmBinding
	preflight       *lifeOperation
	old             bool
	refusal         string
	mu              sync.Mutex
	claimed, closed bool
}
type wasmDispatcher struct {
	core     *authService
	mu       sync.Mutex
	tokens   map[string]*wasmInvocation
	running  map[string]bool
	rejected []wasmBinding
	hostURL  string
	client   *http.Client
}

func newWasmDispatcher(s *authService) *wasmDispatcher {
	url := os.Getenv("IM_WASM_HOST_URL")
	if url == "" {
		url = "http://plugin-host-go:8080"
	}
	return &wasmDispatcher{core: s, tokens: make(map[string]*wasmInvocation), running: make(map[string]bool),
		hostURL: strings.TrimRight(url, "/"), client: &http.Client{Timeout: 15 * time.Second, CheckRedirect: func(*http.Request, []*http.Request) error { return http.ErrUseLastResponse }}}
}

// Poll committed sources separately from IM ACK and Outbox fan-out. Scan in
// bounded pages even when an older source has no currently authorized actor.
func (d *wasmDispatcher) loop(ctx context.Context) {
	ticker := time.NewTicker(200 * time.Millisecond)
	defer ticker.Stop()
	var cursorEvent, cursorPlugin string
	for {
		select {
		case <-ctx.Done():
			return
		case <-ticker.C:
		}
		cursorEvent, cursorPlugin = d.scan(ctx, cursorEvent, cursorPlugin)
	}
}

func (d *wasmDispatcher) scan(ctx context.Context, cursorEvent, cursorPlugin string) (string, string) {
	d.mu.Lock()
	full := len(d.running) >= 2
	d.mu.Unlock()
	if full {
		return cursorEvent, cursorPlugin
	}
	rows, err := d.core.db.Query(ctx, `SELECT s.event_id,s.conversation_id,s.actor_id,i.plugin_id,i.active_version,o.event_type,a.package_hash,a.registry_format
   FROM wasm_event_sources s JOIN outbox_events o USING(event_id)
   JOIN plugin_instances i ON i.conversation_id=s.conversation_id AND i.status='ENABLED'
   JOIN plugin_artifacts a ON a.plugin_id=i.plugin_id AND a.version=i.active_version AND a.execution_type='BUSINESS'
   LEFT JOIN plugin_lifecycle l ON (l.conversation_id,l.plugin_id)=(i.conversation_id,i.plugin_id)
   LEFT JOIN plugin_subscriptions p ON (p.conversation_id,p.plugin_id,p.event_type)=(i.conversation_id,i.plugin_id,o.event_type)
   WHERE (s.event_id::text,i.plugin_id)>($1,$2)
   AND (l.revision IS NULL OR (NOT l.pending AND l.claim_event IS NULL AND s.source_order>p.after_order))
   AND (o.event_type IN ('message.created','member.joined','plugin.lifecycle')
		OR (o.event_type='poll.vote' AND a.registry_format='2.2' AND EXISTS
		 (SELECT FROM poll_votes v WHERE v.event_id=s.event_id AND v.conversation_id=i.conversation_id
		 AND v.plugin_id=i.plugin_id AND v.version=i.active_version AND v.actor_id=s.actor_id)))
   AND (a.registry_format<>'2.2' OR NOT EXISTS (SELECT FROM wasm_action_receipts r WHERE r.message_id=o.message_id))
   AND i.grants->>'pluginVersion'=i.active_version AND i.grants->'permissions' ? ('event.'||o.event_type)
   AND NOT EXISTS (SELECT 1 FROM wasm_execution_results r WHERE (r.event_id,r.conversation_id,r.plugin_id)=(s.event_id,s.conversation_id,i.plugin_id))
   ORDER BY s.event_id::text,i.plugin_id LIMIT 16`, cursorEvent, cursorPlugin)
	if err != nil {
		log.Printf("Wasm source scan failed: %v", err)
		return cursorEvent, cursorPlugin
	}
	count := 0
	var candidates []wasmBinding
	for rows.Next() {
		var b wasmBinding
		if err = rows.Scan(&b.event, &b.conversation, &b.actor, &b.plugin, &b.version, &b.kind, &b.hash, &b.format); err != nil {
			break
		}
		candidates = append(candidates, b)
		count++
	}
	rows.Close()
	if err == nil {
		err = rows.Err()
	}
	if err != nil {
		log.Printf("Wasm source scan failed: %v", err)
		return cursorEvent, cursorPlugin
	}
	for _, b := range candidates {
		key := b.conversation + "/" + b.plugin
		d.mu.Lock()
		if len(d.running) >= 2 {
			d.mu.Unlock()
			break
		}
		cursorEvent, cursorPlugin = b.event, b.plugin
		if d.running[key] || slices.Contains(d.rejected, b) || slices.Contains(d.rejected, wasmBinding{hash: b.hash}) {
			d.mu.Unlock()
			continue
		}
		d.running[key] = true
		d.mu.Unlock()
		go func() {
			defer func() { d.mu.Lock(); delete(d.running, key); d.mu.Unlock() }()
			if err := d.deliver(ctx, b); err != nil {
				log.Printf("Wasm delivery for event %s plugin %s failed: %v", b.event, b.plugin, err)
			}
		}()
	}
	if count == 0 {
		cursorEvent, cursorPlugin = "", ""
	}
	return cursorEvent, cursorPlugin
}

func (s *authService) canDispatch(ctx context.Context, b wasmBinding) (allowed bool, err error) {
	tx, err := s.db.Begin(ctx)
	if err != nil {
		return false, err
	}
	defer groupRollback(ctx, tx, &err)
	access, err := wasmGrant(ctx, tx, b, "events", "event."+b.kind, "")
	if err != nil {
		return false, err
	}
	return access != nil, tx.Commit(ctx)
}

func (d *wasmDispatcher) deliver(ctx context.Context, b wasmBinding) error {
	allowed, err := d.core.canDispatch(ctx, b)
	if err != nil || !allowed {
		return err
	}
	outcome, err := d.runHost(ctx, &wasmInvocation{binding: b})
	if err != nil {
		return err
	}
	switch outcome {
	case "refused":
		return nil
	case "busy":
		return d.core.releaseWasmClaim(ctx, b)
	case "incompatible", "invalid":
		if err := d.core.releaseWasmClaim(ctx, b); err != nil {
			return err
		}
		log.Printf("Wasm guest %s for event %s plugin %s", outcome, b.event, b.plugin)
		if outcome == "incompatible" {
			b = wasmBinding{hash: b.hash}
		}
		d.mu.Lock()
		// Keep the same bounded, process-local failure history as the Java scanner.
		if !slices.Contains(d.rejected, b) {
			if len(d.rejected) == 256 {
				d.rejected = slices.Delete(d.rejected, 0, 1)
			}
			d.rejected = append(d.rejected, b)
		}
		d.mu.Unlock()
		return nil
	default:
		return d.core.recordWasmResult(ctx, b, outcome)
	}
}

func (d *wasmDispatcher) runHost(ctx context.Context, inv *wasmInvocation) (string, error) {
	token, err := uuid()
	if err != nil {
		return "", err
	}
	d.mu.Lock()
	d.tokens[token] = inv
	d.mu.Unlock()
	defer func() {
		d.mu.Lock()
		delete(d.tokens, token)
		d.mu.Unlock()
		inv.mu.Lock()
		inv.closed = true
		inv.mu.Unlock()
	}()
	body := regCanonical(regObject{"token": token})
	req, err := http.NewRequestWithContext(ctx, http.MethodPost, d.hostURL+"/__wasm/run", bytes.NewReader(body))
	if err != nil {
		return "", err
	}
	req.Header.Set("Content-Type", "application/json")
	resp, err := d.client.Do(req)
	if err != nil {
		return "", err
	}
	defer resp.Body.Close()
	inv.mu.Lock()
	defer inv.mu.Unlock()
	inv.closed = true
	switch resp.StatusCode {
	case 204:
		if inv.claimed {
			return "", errors.New("claimed invocation cannot be refused")
		}
		if inv.refusal != "" {
			return inv.refusal, nil
		}
		return "refused", nil
	case 429:
		if !inv.claimed {
			return "", errors.New("unclaimed busy invocation")
		}
		return "busy", nil
	case 200:
	default:
		return "", fmt.Errorf("Plugin Host returned HTTP %d", resp.StatusCode)
	}
	raw, err := io.ReadAll(io.LimitReader(resp.Body, 257))
	if err != nil {
		return "", err
	}
	doc, ok := wasmObject(raw)
	if len(raw) > 256 || !ok || !wasmKeys(doc, "outcome") {
		return "", errors.New("invalid Plugin Host reply")
	}
	if !inv.claimed {
		return "", errors.New("unclaimed Wasm execution result")
	}
	outcome := wasmString(doc, "outcome")
	switch outcome {
	case "incompatible", "invalid", "success", "panic", "timeout", "limit":
		return outcome, nil
	default:
		return "", errors.New("unknown Plugin Host outcome")
	}
}

func (d *wasmDispatcher) endpoint(w http.ResponseWriter, r *http.Request) {
	token, ok := strings.CutPrefix(r.Header.Get("Authorization"), "Bearer ")
	if !ok || len(token) != 36 {
		w.WriteHeader(403)
		return
	}
	d.mu.Lock()
	inv := d.tokens[token]
	d.mu.Unlock()
	if inv == nil {
		w.WriteHeader(403)
		return
	}
	inv.mu.Lock()
	defer inv.mu.Unlock()
	if inv.closed {
		w.WriteHeader(403)
		return
	}
	ctx, cancel := context.WithTimeout(r.Context(), 2*time.Second)
	defer cancel()
	if r.URL.Path == "/__wasm/claim" {
		if inv.claimed {
			w.WriteHeader(403)
			return
		}
		var claim regObject
		var allowed bool
		var err error
		if inv.preflight != nil {
			claim, err = inv.preflight.healthClaim(ctx, inv.old)
			if e, ok := err.(apiError); ok && (e.Status == 401 || lifecycleUnavailable(e)) {
				// A revoked session, grant or signed pair cannot authorize preflight.
				// Keep the cause in Core. No module or reason crosses the 204 boundary.
				inv.refusal = e.Code
				w.WriteHeader(http.StatusNoContent)
				return
			}
			allowed = err == nil
		} else {
			claim, allowed, err = d.core.wasmClaim(ctx, inv.binding)
		}
		if err != nil {
			log.Printf("Wasm claim for event %s failed: %v", inv.binding.event, err)
			w.WriteHeader(503)
			return
		}
		if !allowed {
			w.WriteHeader(204)
			return
		}
		inv.claimed = true
		writeJSON(w, 200, claim)
		return
	}
	if !inv.claimed || inv.preflight != nil {
		w.WriteHeader(403)
		return
	}
	data, err := io.ReadAll(io.LimitReader(r.Body, 65537))
	if err != nil {
		w.WriteHeader(503)
		return
	}
	schemas, err := registrySchemas()
	if err != nil {
		log.Printf("Wasm contract loading failed: %v", err)
		w.WriteHeader(503)
		return
	}
	var call guestCall
	var valid bool
	if inv.binding.format == "2.2" {
		call, valid = parsePollCall(data, schemas)
	} else {
		call, valid = parseGuestCall(data, schemas)
	}
	if !valid {
		w.WriteHeader(400)
		return
	}
	result, violation, err := d.core.wasmCall(ctx, inv.binding, call)
	if err != nil {
		log.Printf("Wasm operation for event %s failed (%T)", inv.binding.event, err)
		w.WriteHeader(503)
		return
	}
	if violation {
		w.Header().Set("X-Wasm-Violation", "1")
	}
	w.Header().Set("Content-Type", "application/json")
	if _, err = w.Write(regCanonical(result)); err != nil {
		log.Printf("Wasm reply delivery unconfirmed (%T)", err)
	}
}

func (s *authService) wasmClaim(ctx context.Context, b wasmBinding) (reply regObject, allowed bool, err error) {
	tx, err := s.db.Begin(ctx)
	if err != nil {
		return nil, false, err
	}
	defer groupRollback(ctx, tx, &err)
	access, err := wasmGrant(ctx, tx, b, "events", "event."+b.kind, "")
	if err != nil || access == nil {
		return nil, false, err
	}
	// The scan can see an eligible event just before another delivery records
	// its result. Under the instance lock, a confirmed event is already complete.
	var complete bool
	err = tx.QueryRow(ctx, `SELECT EXISTS (SELECT 1 FROM wasm_execution_results
		WHERE conversation_id=$1 AND plugin_id=$2 AND event_id=$3)`, b.conversation, b.plugin, b.event).Scan(&complete)
	if err != nil || complete {
		return nil, false, err
	}
	var payload json.RawMessage
	if b.kind == "message.created" {
		var m storedMessage
		err = tx.QueryRow(ctx, `SELECT m.conversation_id,m.seq,m.server_message_id,m.sender_id,m.request_id,m.created_at,m.text_body
   FROM outbox_events o JOIN messages m ON m.server_message_id=o.message_id WHERE o.event_id=$1 AND m.sender_id=$2 AND m.conversation_id=$3 AND m.kind='TEXT'`, b.event, b.actor, b.conversation).
			Scan(&m.ConversationID, &m.Seq, &m.MessageID, &m.SenderID, &m.RequestID, &m.CreatedAt, &m.Content.Text)
		if err != nil {
			return nil, false, err
		}
		m.Content.Kind = "TEXT"
		payload = regCanonical(m)
	} else if b.kind == "poll.vote" {
		err = tx.QueryRow(ctx, `SELECT jsonb_build_object('messageId',message_id,'choice',choice) FROM poll_votes
			WHERE event_id=$1 AND conversation_id=$2 AND plugin_id=$3 AND version=$4 AND actor_id=$5`,
			b.event, b.conversation, b.plugin, b.version, b.actor).Scan(&payload)
		if err != nil {
			return nil, false, err
		}
	} else {
		err = tx.QueryRow(ctx, `SELECT payload FROM outbox_events WHERE event_id=$1 AND event_type=$2`, b.event, b.kind).Scan(&payload)
		if err != nil {
			return nil, false, err
		}
		var p regObject
		if err = json.Unmarshal(payload, &p); err != nil {
			return nil, false, err
		}
		if b.kind == "member.joined" && (!wasmKeys(p, "memberId") || !groupID.MatchString(wasmString(p, "memberId"))) {
			return nil, false, errors.New("invalid authoritative member addition")
		}
		if b.kind == "plugin.lifecycle" {
			if !wasmKeys(p, "pluginId", "status") || !groupID.MatchString(wasmString(p, "pluginId")) {
				return nil, false, errors.New("invalid authoritative plugin transition")
			}
			switch wasmString(p, "status") {
			case "INSTALLING", "ENABLED", "DISABLED", "INSTALL_FAILED", "AUTO_DISABLED", "UNINSTALLED", "RETAINED", "PURGED":
			default:
				return nil, false, errors.New("invalid lifecycle status")
			}
		}
	}
	pkg, err := access.verifiedPackage(b.plugin, b.version, b.event)
	if err != nil {
		return nil, false, err
	}
	module, err := backendModule(pkg, *access.backend, access.rawManifest["backendEntry"])
	if err != nil {
		return nil, false, err
	}
	event := regObject{"event": b.kind, "eventId": b.event, "actorId": b.actor, "pluginId": b.plugin, "version": b.version, "conversationId": b.conversation, "payload": payload}
	if len(regCanonical(event)) > 65536 {
		return nil, false, errors.New("authoritative event exceeds Wasm mailbox")
	}
	// The gate check and this reservation are serialized by the same
	// instance lock. A legacy instance has no row to reserve.
	_, err = tx.Exec(ctx, `UPDATE plugin_lifecycle SET claim_event=$3,claim_version=$4,claim_revision=revision
	WHERE conversation_id=$1 AND plugin_id=$2`, b.conversation, b.plugin, b.event, b.version)
	if err != nil {
		return nil, false, err
	}
	if err = tx.Commit(ctx); err != nil {
		return nil, false, err
	}
	if b.format == "2.2" {
		// Only Core can select the restricted mailbox. The event sent to
		// Wasm remains the unmodified canonical document.
		return regObject{"pollEvent": event, "module": module}, true, nil
	}
	return regObject{"event": event, "module": module}, true, nil
}
