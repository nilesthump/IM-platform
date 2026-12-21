package core

import (
	"context"
	"encoding/json"
	"errors"
	"unicode/utf8"

	"github.com/jackc/pgx/v5"
)

// Only a verified Registry 2.2 invocation reaches this parser. In particular
// a guest cannot request the new Actions or opt back into v1 Queries.
func parsePollCall(raw []byte, schemas regSchemas) (guestCall, bool) {
	var c guestCall
	if len(raw) > 65536 {
		return c, false
	}
	value, err := registryJSON(raw)
	obj, ok := value.(regObject)
	if err != nil || !ok || !wasmKeys(obj, "call", "args") {
		return c, false
	}
	c.doc, _ = obj["call"].(regObject)
	c.args, _ = obj["args"].(regObject)
	if !wasmKeys(c.doc, "apiVersion", "type", "pluginId", "version", "conversationId", "requestId", "action") ||
		c.doc["apiVersion"] != "1.1" || c.doc["type"] != "action" || !schemas.valid("Version", c.doc["version"]) ||
		!groupID.MatchString(wasmString(c.doc, "pluginId")) || !groupID.MatchString(wasmString(c.doc, "conversationId")) {
		return c, false
	}
	c.id = wasmString(c.doc, "requestId")
	c.action = wasmString(c.doc, "action")
	if !groupID.MatchString(c.id) {
		return c, false
	}
	switch c.action {
	case "send_plugin_message":
		if !validCreation(c.args) {
			return c, false
		}
	case "record_vote":
		choice, ok := pollChoice(c.args["choice"])
		if !ok || !wasmKeys(c.args, "messageId", "choice") || !groupID.MatchString(wasmString(c.args, "messageId")) {
			return c, false
		}
		c.args["choice"] = choice
	default:
		return c, false
	}
	c.rawArgs = regCanonical(c.args)
	return c, true
}

func validCreation(args regObject) bool {
	bounded := func(s any, max int) bool {
		str, ok := s.(string)
		return ok && str != "" && utf8.RuneCountInString(str) <= max
	}
	options, _ := args["options"].([]any)
	return wasmKeys(args, "question", "options", "fallbackText") && bounded(args["question"], 256) &&
		bounded(args["fallbackText"], 4096) && len(options) == 2 && bounded(options[0], 128) && bounded(options[1], 128) && options[0] != options[1]
}

func pollChoice(v any) (int64, bool) {
	n, ok := v.(json.Number)
	if !ok {
		return 0, false
	}
	i, ok := syncInteger(json.RawMessage(n), 2)
	return i, ok && i < 2
}

func (a *instanceAccess) permitsPollEvent(event string) bool {
	if a.format != "2.2" || !a.granted["event."+event] {
		return false
	}
	switch event {
	case "message.created":
		return a.granted["action.send_plugin_message"]
	case "poll.vote":
		return a.granted["action.record_vote"] && a.permitsSlot("message_renderer")
	}
	return false
}

// Link the exact immutable creation and its original member. Historical
// PLUGIN rows without such a receipt never become a voting authority.
const pollCreation = ` FROM messages m JOIN conversations c USING(conversation_id)
 JOIN wasm_action_receipts r ON r.message_id=m.server_message_id AND r.conversation_id=m.conversation_id
  AND r.plugin_id=m.plugin_id AND r.version=m.plugin_version AND r.action='send_plugin_message'
 JOIN wasm_event_sources origin ON origin.conversation_id=r.conversation_id AND origin.event_id=r.event_id
  AND origin.actor_id=m.sender_id
 WHERE c.kind='GROUP' AND m.kind='PLUGIN' AND m.fallback_text=r.arguments->>'fallbackText'`

// Repeat the source check under the instance lock at claim and at each call.
// A v1 send_message cannot serve as an originating poll command.
func validBusinessSource(ctx context.Context, tx pgx.Tx, b wasmBinding) (bool, error) {
	var valid bool
	var err error
	if b.kind == "poll.vote" {
		err = tx.QueryRow(ctx, `SELECT EXISTS (SELECT 1 FROM poll_votes v
   JOIN outbox_events e USING(event_id,conversation_id)
   WHERE v.event_id=$1 AND v.conversation_id=$2 AND v.actor_id=$3 AND v.plugin_id=$4 AND v.version=$5
    AND e.aggregate_id=v.message_id AND e.event_type='poll.vote' AND e.payload='{}'
    AND EXISTS (SELECT 1`+pollCreation+` AND m.server_message_id=v.message_id
       AND m.conversation_id=v.conversation_id AND m.plugin_id=v.plugin_id AND m.plugin_version=v.version))`,
			b.event, b.conversation, b.actor, b.plugin, b.version).Scan(&valid)
	} else {
		err = tx.QueryRow(ctx, `SELECT EXISTS (SELECT FROM outbox_events o
   JOIN messages m ON m.server_message_id=o.message_id AND m.conversation_id=o.conversation_id
   JOIN conversations c ON c.conversation_id=m.conversation_id
   WHERE o.event_id=$1 AND m.conversation_id=$2 AND m.sender_id=$3 AND m.kind='TEXT'
   AND o.event_type='message.created' AND c.kind='GROUP'
   AND NOT EXISTS (SELECT FROM wasm_action_receipts r WHERE r.message_id=o.message_id))`,
			b.event, b.conversation, b.actor).Scan(&valid)
	}
	return valid, err
}

// The outer Action transaction owns the instance lock, receipt and audit.
// A pre-existing key without a matching receipt is never a successful retry.
func recordVote(ctx context.Context, tx pgx.Tx, b wasmBinding, args string, ballot regObject) (string, error) {
	key := "poll/" + wasmString(ballot, "messageId") + "/" + b.actor
	var matches, occupied bool
	err := tx.QueryRow(ctx, `SELECT jsonb_build_object('messageId',message_id,'choice',choice)=$4::jsonb,
  EXISTS(SELECT FROM plugin_kv WHERE conversation_id=$1 AND plugin_id=$2 AND key=$5)
  FROM poll_votes WHERE conversation_id=$1 AND plugin_id=$2 AND event_id=$3 AND actor_id=$6 AND version=$7`,
		b.conversation, b.plugin, b.event, args, key, b.actor, b.version).Scan(&matches, &occupied)
	if err != nil {
		return "", err
	}
	if !matches || occupied {
		return "conflict", nil
	}
	input := string(regCanonical(regObject{"value": ballot["choice"]}))
	var exceeded bool
	if err = tx.QueryRow(ctx, wasmExceedsQuota, b.conversation, b.plugin, key, input).Scan(&exceeded); err != nil {
		return "", err
	}
	if exceeded {
		return "limit", nil
	}
	_, err = tx.Exec(ctx, `INSERT INTO plugin_kv(conversation_id,plugin_id,key,value,schema_version) VALUES($1,$2,$3,$4::jsonb->'value',1)`,
		b.conversation, b.plugin, key, input)
	return "", err
}

type poll struct {
	group, message, plugin, version string
	revision                        int64
	paused, subscribed              bool
	creation                        regObject
	access                          *instanceAccess
}

// Serialize vote identity across messages in this group, then lock the
// instance before reading its current revision, subscription and grants.
func currentPoll(ctx context.Context, tx pgx.Tx, actor, group, message string, write bool) (*poll, error) {
	p := &poll{group: group, message: message}
	lock := " FOR SHARE OF c,m"
	if write {
		lock = " FOR UPDATE OF c FOR SHARE OF m"
	}
	err := tx.QueryRow(ctx, `SELECT m.plugin_id,m.plugin_version,r.arguments`+pollCreation+
		` AND c.conversation_id=$1 AND m.server_message_id=$2`+lock, group, message).Scan(&p.plugin, &p.version, &p.creation)
	if errors.Is(err, pgx.ErrNoRows) {
		return nil, regDenied()
	}
	if err != nil {
		return nil, err
	}
	a, err := readInstanceAccess(ctx, tx, actor, group, p.plugin, p.version, true)
	if err != nil {
		return nil, err
	}
	if a == nil || a.format != "2.2" || !a.permitsSlot("message_renderer") {
		return nil, regDenied()
	}
	p.access = a
	if !validCreation(p.creation) {
		return nil, errors.New("invalid stored poll creation")
	}
	err = tx.QueryRow(ctx, `SELECT revision,pending,EXISTS(SELECT FROM plugin_subscriptions
   WHERE conversation_id=$1 AND plugin_id=$2 AND event_type='poll.vote')
   FROM plugin_lifecycle WHERE conversation_id=$1 AND plugin_id=$2 FOR SHARE`, group, p.plugin).Scan(&p.revision, &p.paused, &p.subscribed)
	if err != nil {
		return nil, err
	}
	if write && (p.paused || !p.subscribed || !a.permitsPollEvent("poll.vote")) {
		return nil, regDenied()
	}
	return p, nil
}

func (p *poll) projection(ctx context.Context, tx pgx.Tx, actor, id string) (regObject, error) {
	var tally [2]int64
	var own string
	err := tx.QueryRow(ctx, `SELECT count(*) FILTER(WHERE r.event_id IS NOT NULL AND v.choice=0),
  count(*) FILTER(WHERE r.event_id IS NOT NULL AND v.choice=1),
  coalesce(max(CASE WHEN v.actor_id=$3 THEN
   CASE WHEN r.event_id IS NOT NULL THEN 'COUNTED'
   WHEN x.event_id IS NOT NULL OR (l.claim_event IS DISTINCT FROM v.event_id AND
     (sub.after_order IS NULL OR s.source_order<=sub.after_order)) THEN 'FAILED'
   ELSE 'ACCEPTED' END END),'NONE')
   FROM poll_votes v JOIN wasm_event_sources s USING(event_id,conversation_id)
   JOIN plugin_lifecycle l USING(conversation_id,plugin_id)
   LEFT JOIN plugin_subscriptions sub ON sub.conversation_id=v.conversation_id AND sub.plugin_id=v.plugin_id AND sub.event_type='poll.vote'
   LEFT JOIN wasm_action_receipts r ON r.conversation_id=v.conversation_id AND r.plugin_id=v.plugin_id AND r.version=v.version
    AND r.request_id=v.event_id AND r.event_id=v.event_id AND r.action='record_vote'
   LEFT JOIN wasm_execution_results x ON x.event_id=v.event_id AND x.conversation_id=v.conversation_id AND x.plugin_id=v.plugin_id AND x.version=v.version
   WHERE v.conversation_id=$1 AND v.message_id=$2 AND v.plugin_id=$4 AND v.version=$5`,
		p.group, p.message, actor, p.plugin, p.version).Scan(&tally[0], &tally[1], &own)
	if err != nil {
		return nil, err
	}
	return regObject{"requestId": id, "conversationId": p.group, "messageId": p.message, "pluginId": p.plugin,
		"version": p.version, "purpose": p.access.purpose, "revision": p.revision, "packageHash": p.access.hash,
		"rendererHash": p.access.renderer, "question": p.creation["question"], "options": p.creation["options"],
		"counts": tally, "ownVote": own, "canVote": own == "NONE" && p.subscribed && !p.paused && p.access.permitsPollEvent("poll.vote")}, nil
}

func (p *poll) accept(ctx context.Context, tx pgx.Tx, actor, id string, choice int64) (string, error) {
	var matches bool
	err := tx.QueryRow(ctx, `SELECT message_id=$4 AND choice=$5 FROM poll_votes WHERE actor_id=$1 AND conversation_id=$2 AND request_id=$3`,
		actor, p.group, id, p.message, choice).Scan(&matches)
	if err == nil {
		if matches {
			return "replayed", nil
		}
		return "conflict", nil
	}
	if !errors.Is(err, pgx.ErrNoRows) {
		return "", err
	}
	var voted bool
	if err = tx.QueryRow(ctx, "SELECT EXISTS(SELECT FROM poll_votes WHERE actor_id=$1 AND message_id=$2)", actor, p.message).Scan(&voted); err != nil {
		return "", err
	}
	if voted {
		return "conflict", nil
	}
	event, err := uuid()
	if err != nil {
		return "", err
	}
	if _, err = tx.Exec(ctx, `INSERT INTO outbox_events(event_id,aggregate_type,aggregate_id,event_type,conversation_id,payload)
  VALUES($1,'message',$2,'poll.vote',$3,'{}')`, event, p.message, p.group); err != nil {
		return "", err
	}
	if err = bindWasmSource(ctx, tx, event, p.group, actor); err != nil {
		return "", err
	}
	_, err = tx.Exec(ctx, `INSERT INTO poll_votes(conversation_id,message_id,plugin_id,version,actor_id,request_id,choice,event_id)
  VALUES($1,$2,$3,$4,$5,$6,$7,$8)`, p.group, p.message, p.plugin, p.version, actor, id, choice, event)
	return "accepted", err
}
