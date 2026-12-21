package core

import (
	"context"
	"errors"
	"fmt"

	"github.com/jackc/pgx/v5"
)

type wasmBinding struct {
	event, conversation, actor, plugin, version, kind, hash, format string
}

func bindWasmSource(ctx context.Context, tx pgx.Tx, event, conversation, actor string) error {
	_, err := tx.Exec(ctx, `INSERT INTO wasm_event_sources(event_id,conversation_id,actor_id) VALUES($1,$2,$3)`, event, conversation, actor)
	return err
}

func recordMemberJoined(ctx context.Context, tx pgx.Tx, conversation, actor, member string) error {
	event, err := uuid()
	if err != nil {
		return err
	}
	_, err = tx.Exec(ctx, `INSERT INTO outbox_events(event_id,aggregate_type,aggregate_id,event_type,conversation_id,payload)
 VALUES($1,'conversation',$2,'member.joined',$2,jsonb_build_object('memberId',$3::uuid))`, event, conversation, member)
	if err != nil {
		return err
	}
	return bindWasmSource(ctx, tx, event, conversation, actor)
}

func (s *authService) recordWasmResult(ctx context.Context, b wasmBinding, outcome string) (err error) {
	switch outcome {
	case "success", "limit", "timeout", "panic":
	default:
		return errors.New("unknown confirmed Wasm result")
	}
	for {
		err = s.finishWasm(ctx, b, outcome)
		if err != errPresentationMembersChanged {
			return err
		}
	}
}

// An explicit refusal before execution, or a confirmed terminal invalid
// invocation, has no breaker result. Transport errors never take this path.
func (s *authService) releaseWasmClaim(ctx context.Context, b wasmBinding) (err error) {
	tx, err := s.db.Begin(ctx)
	if err != nil {
		return err
	}
	defer groupRollback(ctx, tx, &err)
	if _, err = tx.Exec(ctx, `SELECT 1 FROM plugin_instances WHERE conversation_id=$1 AND plugin_id=$2 FOR UPDATE`, b.conversation, b.plugin); err != nil {
		return err
	}
	if _, err = clearWasmClaim(ctx, tx, b); err != nil {
		return err
	}
	return tx.Commit(ctx)
}

func clearWasmClaim(ctx context.Context, tx pgx.Tx, b wasmBinding) (bool, error) {
	var match bool
	err := tx.QueryRow(ctx, `SELECT (claim_event=$3 AND claim_version=$4) IS TRUE FROM plugin_lifecycle
 WHERE conversation_id=$1 AND plugin_id=$2`, b.conversation, b.plugin, b.event, b.version).Scan(&match)
	if errors.Is(err, pgx.ErrNoRows) {
		return false, nil
	}
	if err != nil {
		return false, err
	}
	if !match {
		return false, errors.New("result does not match outstanding plugin claim")
	}
	_, err = tx.Exec(ctx, `UPDATE plugin_lifecycle SET claim_event=NULL,claim_version=NULL,claim_revision=NULL
 WHERE conversation_id=$1 AND plugin_id=$2`, b.conversation, b.plugin)
	return true, err
}

func (s *authService) finishWasm(ctx context.Context, b wasmBinding, outcome string) (err error) {
	tx, err := s.db.Begin(ctx)
	if err != nil {
		return err
	}
	defer groupRollback(ctx, tx, &err)
	var members []string
	if outcome != "success" {
		locked, e := lockGroupUsers(ctx, tx, b.conversation, b.actor)
		if e != nil {
			return e
		}
		if _, e = tx.Exec(ctx, `SELECT 1 FROM conversations WHERE conversation_id=$1 FOR UPDATE`, b.conversation); e != nil {
			return e
		}
		members, e = lockedGroupRecipients(ctx, tx, b.conversation, locked)
		if e != nil {
			return e
		}
	}
	var status, active string
	var count int
	err = tx.QueryRow(ctx, `SELECT status,COALESCE(active_version,''),consecutive_violations FROM plugin_instances
 WHERE conversation_id=$1 AND plugin_id=$2 FOR UPDATE`, b.conversation, b.plugin).Scan(&status, &active, &count)
	if err != nil {
		return err
	}
	var prior, version string
	err = tx.QueryRow(ctx, `SELECT version,outcome FROM wasm_execution_results WHERE conversation_id=$1 AND plugin_id=$2 AND event_id=$3`, b.conversation, b.plugin, b.event).Scan(&version, &prior)
	if err == nil {
		if version != b.version || outcome != prior {
			return errors.New("conflicting confirmed Wasm result")
		}
		return tx.Commit(ctx)
	}
	if !errors.Is(err, pgx.ErrNoRows) {
		return err
	}
	managed, err := clearWasmClaim(ctx, tx, b)
	if err != nil {
		return err
	}
	if status != "ENABLED" || active != b.version {
		return errors.New("Wasm result no longer matches enabled instance")
	}
	if _, err = tx.Exec(ctx, `INSERT INTO wasm_execution_results(conversation_id,plugin_id,version,event_id,outcome) VALUES($1,$2,$3,$4,$5)`, b.conversation, b.plugin, b.version, b.event, outcome); err != nil {
		return err
	}
	if outcome == "success" {
		count = 0
	} else {
		count++
	}
	if count > 3 {
		return fmt.Errorf("invalid Wasm consecutive violation count %d", count)
	}
	if count == 3 && managed {
		status = "AUTO_DISABLED"
		if _, err = tx.Exec(ctx, `UPDATE plugin_lifecycle SET revision=revision+1 WHERE conversation_id=$1 AND plugin_id=$2`, b.conversation, b.plugin); err != nil {
			return err
		}
		if _, err = tx.Exec(ctx, `DELETE FROM plugin_subscriptions WHERE conversation_id=$1 AND plugin_id=$2`, b.conversation, b.plugin); err != nil {
			return err
		}
		for _, user := range members {
			if err = writeUserStateEvent(ctx, tx, user, "plugin.changed", b.conversation, true); err != nil {
				return err
			}
		}
	} else if count == 3 {
		var owner string
		// Serialize the per-user cursor before allocating the notification.
		err = tx.QueryRow(ctx, `SELECT u.user_id FROM conversation_members m JOIN users u USING(user_id)
   WHERE m.conversation_id=$1 AND m.left_at IS NULL AND m.role='OWNER' FOR NO KEY UPDATE OF u`, b.conversation).Scan(&owner)
		if err != nil {
			return err
		}
		status = "AUTO_DISABLED"
		if err = writeUserStateEvent(ctx, tx, owner, "plugin.changed", b.conversation, true); err != nil {
			return err
		}
	}
	if _, err = tx.Exec(ctx, `UPDATE plugin_instances SET status=$3,consecutive_violations=$4,updated_at=now()
 WHERE conversation_id=$1 AND plugin_id=$2`, b.conversation, b.plugin, status, count); err != nil {
		return err
	}
	return tx.Commit(ctx)
}
