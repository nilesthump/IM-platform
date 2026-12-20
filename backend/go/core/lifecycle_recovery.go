package core

import (
	"context"
	"errors"
	"fmt"
	"log"
	"os"
	"strconv"
	"strings"
	"time"

	"github.com/jackc/pgx/v5"
)

// Keep JSONB in PostgreSQL: even nested values, large decimals and JSON null
// are distinct from missing keys. No migration or rollback writes private data.
const lifeSnapshot = `SELECT jsonb_build_object('version',i.active_version,'previous',i.previous_version,'grants',i.grants,
 'package',a.package_hash,'backend',a.backend_hash,'renderer',a.renderer_hash,
 'selection',(SELECT to_jsonb(p) FROM group_presentations p WHERE p.conversation_id=i.conversation_id AND p.plugin_id=i.plugin_id),
 'kv',coalesce((SELECT jsonb_object_agg(k.key,jsonb_build_object('schema',k.schema_version,'value',k.value))
   FROM plugin_kv k WHERE (k.conversation_id,k.plugin_id)=(i.conversation_id,i.plugin_id)),'{}'))
 FROM plugin_instances i JOIN plugin_artifacts a ON (a.plugin_id,a.version)=(i.plugin_id,i.active_version)
 WHERE i.conversation_id=$1 AND i.plugin_id=$2`

func (o *lifeOperation) unchanged(ctx context.Context, tx pgx.Tx, s lifeState) (bool, error) {
	if !s.snapshot {
		if !o.switching() {
			return true, nil
		}
		// Before the snapshot (e.g. drain timeout), only the last confirmed
		// activation can prove which version and grants may be reopened. A
		// missing snapshot after CHECKING is never evidence of a clean drain.
		var original bool
		err := tx.QueryRow(ctx, `SELECT NOT EXISTS(
		  SELECT 1 FROM plugin_operation_steps WHERE conversation_id=$1 AND plugin_id=$2 AND revision=$3 AND progress='CHECKING')
		  AND EXISTS (SELECT 1 FROM plugin_instances i JOIN plugin_artifacts a
		  ON (a.plugin_id,a.version)=(i.plugin_id,i.active_version)
		  CROSS JOIN (SELECT command->'target' AS t FROM plugin_operations p JOIN plugin_operation_steps j USING(conversation_id,plugin_id,revision)
		    WHERE p.conversation_id=$1 AND p.plugin_id=$2 AND p.revision<$3 AND j.progress='SUCCEEDED' AND p.command ? 'target'
		    ORDER BY p.revision DESC LIMIT 1) prior
		  WHERE i.conversation_id=$1 AND i.plugin_id=$2 AND i.active_version=t->>'version' AND a.package_hash=t->>'packageHash'
		    AND i.grants->'purpose'=t->'purpose' AND i.grants->'permissions'=t->'permissions')`, o.group, o.plugin, s.operation).Scan(&original)
		return original, err
	}
	var same bool
	// An independently committed presentation change belongs to its writer.
	// validate() checks the requested selection again before a successful switch.
	err := tx.QueryRow(ctx, `SELECT snapshot-'selection'=(`+lifeSnapshot+`)-'selection'
 FROM plugin_lifecycle WHERE conversation_id=$1 AND plugin_id=$2`, o.group, o.plugin).Scan(&same)
	return same, err
}

func (o *lifeOperation) current(ctx context.Context, tx pgx.Tx) (lifeState, error) {
	s, err := o.state(ctx, tx)
	if err != nil {
		return s, err
	}
	if !s.pending || s.operation != o.expected+1 {
		return s, errors.New("operation no longer pending")
	}
	return s, nil
}

func (o *lifeOperation) drain(ctx context.Context, start time.Time) (bool, error) {
	deadline := start.Add(5 * time.Second)
	if !time.Now().Before(deadline) {
		return false, nil
	}
	wait, cancel := context.WithDeadline(ctx, deadline)
	defer cancel()
	ticker := time.NewTicker(25 * time.Millisecond)
	defer ticker.Stop()
	for {
		var idle bool
		err := o.d.core.db.QueryRow(wait, `SELECT claim_event IS NULL FROM plugin_lifecycle
   WHERE conversation_id=$1 AND plugin_id=$2 AND pending AND operation_revision=$3`, o.group, o.plugin, o.expected+1).Scan(&idle)
		if err != nil {
			if errors.Is(err, context.DeadlineExceeded) && ctx.Err() == nil {
				return false, nil
			}
			return false, err
		}
		if idle {
			return time.Now().Before(deadline), nil
		}
		select {
		case <-wait.Done():
			return false, ctx.Err()
		case <-ticker.C:
		}
	}
}

// Preflight claims use the same one-use token but have no event and no bridge.
// Re-check the operation and exact package when the supervisor claims it.
func (o *lifeOperation) healthClaim(ctx context.Context, old bool) (regObject, error) {
	var out regObject
	err := o.transaction(ctx, func(tx pgx.Tx, _ []string) error {
		s, err := o.current(ctx, tx)
		if err != nil {
			return err
		}
		if s.claimed || s.status == "AUTO_DISABLED" && o.switching() {
			return invalidState
		}
		t := o.target
		if old {
			if !o.switching() || s.status != "ENABLED" {
				return invalidState
			}
			t = lifeTarget{Version: s.active, Purpose: s.purpose}
		}
		p, err := o.artifact(ctx, tx, t)
		if err != nil {
			return err
		}
		if p.kind != "BUSINESS" {
			return errors.New("preflight requires a business package")
		}
		module, err := wasmModule(p.hash, wasmBinding{event: o.id, plugin: o.plugin, version: t.Version})
		if err != nil {
			return err
		}
		out = regObject{"module": module, "preflight": regObject{"conversationId": o.group, "pluginId": o.plugin, "version": t.Version, "operationId": o.id}}
		return nil
	})
	return out, err
}

// Only a confirmed authorization refusal or damaged artifact can be
// projected to a refused preflight. Preserve internal and joined failures.
func lifecycleUnavailable(err error) bool {
	e, ok := err.(apiError)
	return ok && (e.Code == "AUTHORIZATION_DENIED" || e.Code == "REGISTRY_CONTENT_DAMAGED")
}

// runHost accepts only known outcomes or the local claim rejection code.
// Preserve this cause even if the subsequent recovery or audit cannot commit.
func (o *lifeOperation) preflight(ctx context.Context, old bool) (string, error) {
	outcome, err := o.d.runHost(ctx, &wasmInvocation{preflight: o, old: old})
	if err == nil && outcome != "success" {
		log.Printf("Plugin operation %s preflight old=%t: %s", o.id, old, outcome)
	}
	return outcome, err
}

// Session rotation or role loss can prevent even the regular pause
// transaction. Only mark this exact accepted operation for reconciliation.
// This cannot publish, switch, reopen the instance or clear a claim.
func (o *lifeOperation) authorityLost(ctx context.Context) error {
	_, err := o.d.core.db.Exec(ctx, `INSERT INTO plugin_operation_steps(conversation_id,plugin_id,revision,progress,reason)
 SELECT p.conversation_id,p.plugin_id,p.revision,'RECOVERY_REQUIRED','AUTHORITY_LOST'
 FROM plugin_operations p JOIN plugin_lifecycle l USING(conversation_id,plugin_id)
 WHERE p.actor_id=$1 AND p.conversation_id=$2 AND p.request_id=$3 AND p.plugin_id=$4
 AND p.revision=$5 AND l.operation_revision=p.revision AND l.pending FOR UPDATE OF l`,
		o.actor.UserID, o.group, o.id, o.plugin, o.expected+1)
	return err
}

func (o *lifeOperation) pause(ctx context.Context, reason string) error {
	return o.transaction(ctx, func(tx pgx.Tx, _ []string) error {
		if _, err := o.current(ctx, tx); err != nil {
			return err
		}
		return o.step(ctx, tx, "RECOVERY_REQUIRED", reason)
	})
}

func (o *lifeOperation) prepare(ctx context.Context, stage string, drainStart time.Time) (string, error) {
	if stage == "DRAINING" {
		drained, err := o.drain(ctx, drainStart)
		if err != nil {
			return "", err
		}
		if !drained {
			return o.restore(ctx, "DRAIN_TIMEOUT")
		}
	}
	var done bool
	err := o.transaction(ctx, func(tx pgx.Tx, members []string) error {
		s, err := o.current(ctx, tx)
		if err != nil {
			return err
		}
		if s.claimed || s.rev != s.operation {
			return invalidState
		}
		if o.op == "DISABLE" {
			done = true
			return o.apply(ctx, tx, members, s, regPackage{})
		}
		p, err := o.artifact(ctx, tx, o.target)
		if err != nil {
			return err
		}
		if err = o.validate(ctx, tx, s, p); err != nil {
			return err
		}
		if p.kind != "BUSINESS" {
			done = true
			return o.apply(ctx, tx, members, s, p)
		}
		if o.switching() {
			if _, err = tx.Exec(ctx, `UPDATE plugin_lifecycle SET snapshot=(`+lifeSnapshot+`)
    WHERE conversation_id=$1 AND plugin_id=$2`, o.group, o.plugin); err != nil {
				return err
			}
		}
		return o.step(ctx, tx, "CHECKING", "")
	})
	if err == nil && done {
		return "SUCCEEDED", nil
	}
	if err == nil {
		outcome, e := o.preflight(ctx, false)
		if e != nil {
			return "", errors.Join(e, o.pause(ctx, "PREFLIGHT_UNCONFIRMED"))
		}
		if outcome != "success" {
			return o.restore(ctx, "PREFLIGHT_"+strings.ToUpper(outcome))
		}
		err = o.transaction(ctx, func(tx pgx.Tx, members []string) error {
			s, err := o.current(ctx, tx)
			if err != nil {
				return err
			}
			if s.claimed || s.rev != s.operation || s.progress != "CHECKING" {
				return invalidState
			}
			same, err := o.unchanged(ctx, tx, s)
			if err != nil {
				return err
			}
			if !same {
				return incompatibleTarget
			}
			p, err := o.artifact(ctx, tx, o.target)
			if err != nil {
				return err
			}
			if err = o.validate(ctx, tx, s, p); err != nil {
				return err
			}
			return o.apply(ctx, tx, members, s, p)
		})
	}
	if err == nil {
		return "SUCCEEDED", nil
	}
	// A lost commit reply cannot trigger an old-version write. A known
	// rejection is a failed operation. Preserve internal failures even if
	// the original pair and its pause could be restored after rollback.
	switch e := err.(type) {
	case unconfirmedCommit:
		return "", err
	case lifeConflict:
		return o.restore(ctx, "STATE_CHANGED")
	case apiError:
		if e.Status == 401 {
			// Session loss prevents restoration. The caller audits this receipt.
			return "", e
		}
		if lifecycleUnavailable(e) {
			return o.restore(ctx, "TARGET_"+e.Code)
		}
	}
	_, recovery := o.restore(ctx, "TRANSACTION_FAILED")
	return "", errors.Join(err, recovery)
}

// A failed switch leaves the old pair and data in place. Prove that the
// unchanged pair still works before reopening, without holding locks at Host.
func (o *lifeOperation) restore(ctx context.Context, reason string) (string, error) {
	var verify bool
	var stage string
	err := o.transaction(ctx, func(tx pgx.Tx, members []string) error {
		s, err := o.current(ctx, tx)
		if err != nil {
			return err
		}
		if s.claimed {
			stage = "RECOVERY_REQUIRED"
			return o.step(ctx, tx, stage, "OUTSTANDING_CALL")
		}
		if o.op == "DISABLE" && s.status == "ENABLED" {
			// An accepted stop needs no artifact access. Once the original
			// call is settled it is safe to close the subscription.
			stage = "SUCCEEDED"
			return o.apply(ctx, tx, members, s, regPackage{})
		}
		if o.switching() && s.status == "ENABLED" {
			verify = true
			return nil
		}
		if o.op == "INSTALL" {
			if _, err = tx.Exec(ctx, `UPDATE plugin_instances SET status='INSTALL_FAILED',updated_at=now()
    WHERE conversation_id=$1 AND plugin_id=$2`, o.group, o.plugin); err != nil {
				return err
			}
			if err = o.notify(ctx, tx, members, "INSTALL_FAILED"); err != nil {
				return err
			}
		}
		stage = "FAILED"
		return o.step(ctx, tx, stage, reason)
	})
	if err != nil || !verify {
		return stage, err
	}
	outcome, err := o.preflight(ctx, true)
	if err != nil {
		return "", errors.Join(err, o.pause(ctx, reason+"+OLD_HEALTH_UNCONFIRMED"))
	}
	if outcome != "success" {
		return "RECOVERY_REQUIRED", o.pause(ctx, reason+"+OLD_HEALTH_"+strings.ToUpper(outcome))
	}
	stage = "FAILED"
	err = o.transaction(ctx, func(tx pgx.Tx, _ []string) error {
		s, err := o.current(ctx, tx)
		if err != nil {
			return err
		}
		same, err := o.unchanged(ctx, tx, s)
		if err != nil {
			return err
		}
		if !same || s.claimed || s.rev != s.operation {
			stage = "RECOVERY_REQUIRED"
			return o.step(ctx, tx, stage, reason+"+OLD_STATE_UNVERIFIED")
		}
		a, err := readInstanceAccess(ctx, tx, o.actor.UserID, o.group, o.plugin, s.active, s.format, registryFormat(s.format), true)
		if err != nil {
			return err
		}
		if a == nil {
			stage = "RECOVERY_REQUIRED"
			return o.step(ctx, tx, stage, reason+"+OLD_HEALTH_AUTHORIZATION_DENIED")
		}
		if _, err = o.artifact(ctx, tx, lifeTarget{Version: s.active, Purpose: s.purpose}); err != nil {
			// Access or content can change after the old Host check. Only
			// confirmed refusals can be audited as a failed recovery here.
			if e, ok := err.(apiError); ok && lifecycleUnavailable(e) {
				stage = "RECOVERY_REQUIRED"
				return o.step(ctx, tx, stage, reason+"+OLD_HEALTH_"+e.Code)
			}
			return err
		}
		return o.step(ctx, tx, stage, reason)
	})
	return stage, err
}

// Re-entry never restarts a drain budget. Called once at startup before the
// single active Core begins accepting commands. No operator input comes from
// HTTP. A configured reconciliation starts only after the listener is live.
func (d *wasmDispatcher) interrupted(ctx context.Context) error {
	_, err := d.core.db.Exec(ctx, `INSERT INTO plugin_operation_steps(conversation_id,plugin_id,revision,progress,reason)
 SELECT l.conversation_id,l.plugin_id,l.operation_revision,'RECOVERY_REQUIRED','CORE_RESTART'
 FROM plugin_lifecycle l JOIN plugin_instances i USING(conversation_id,plugin_id)
 WHERE l.pending AND (SELECT progress FROM plugin_operation_steps p
 WHERE (p.conversation_id,p.plugin_id,p.revision)=(l.conversation_id,l.plugin_id,l.operation_revision)
 ORDER BY step_id DESC LIMIT 1) IN ('PREPARING','CHECKING','DRAINING') FOR UPDATE OF i`)
	return err
}

type blockedRecovery string

func (e blockedRecovery) Error() string { return string(e) }

func (d *wasmDispatcher) operator(ctx context.Context, setting string) error {
	parts := strings.Split(setting, ",")
	if len(parts) != 3 && len(parts) != 6 || !groupID.MatchString(parts[0]) || !groupID.MatchString(parts[1]) || !groupID.MatchString(parts[2]) {
		return errors.New("invalid lifecycle recovery identity")
	}
	o := &lifeOperation{d: d, actor: claims{UserID: parts[0]}, group: parts[1], id: parts[2]}
	err := o.transaction(ctx, func(tx pgx.Tx, _ []string) error {
		var raw []byte
		var revision int64
		err := tx.QueryRow(ctx, `SELECT command,revision FROM plugin_operations WHERE actor_id=$1 AND conversation_id=$2 AND request_id=$3`,
			o.actor.UserID, o.group, o.id).Scan(&raw, &revision)
		if errors.Is(err, pgx.ErrNoRows) {
			return blockedRecovery("unknown operation identity")
		}
		if err != nil {
			return err
		}
		doc, err := registryJSON(raw)
		if err != nil {
			return err
		}
		obj, _ := doc.(regObject)
		if err = o.parse(obj); err != nil {
			return err
		}
		if revision != o.expected+1 || o.id != parts[2] {
			return errors.New("inconsistent lifecycle receipt")
		}
		s, err := o.state(ctx, tx)
		if err != nil {
			return err
		}
		if !s.pending || s.operation != revision || s.progress != "RECOVERY_REQUIRED" || s.claimed != (len(parts) == 6) {
			return blockedRecovery("recovery evidence does not match pending operation")
		}
		if !s.claimed {
			return nil
		}
		prior, err := strconv.ParseInt(parts[5], 10, 64)
		if err != nil {
			return err
		}
		if prior != o.expected || parts[4] != s.active || !groupID.MatchString(parts[3]) {
			return blockedRecovery("unexpected recovery claim")
		}
		// The operator attests termination of this exact call. Reconcile all
		// positive Action outcomes with immutable receipts before releasing it.
		var verified bool
		err = tx.QueryRow(ctx, `SELECT EXISTS (
    SELECT 1 FROM plugin_lifecycle l JOIN wasm_event_sources s ON s.event_id=l.claim_event AND s.conversation_id=l.conversation_id
    JOIN outbox_events e ON e.event_id=s.event_id JOIN plugin_subscriptions p ON
     (p.conversation_id,p.plugin_id,p.event_type)=(l.conversation_id,l.plugin_id,e.event_type)
    WHERE l.conversation_id=$1 AND l.plugin_id=$2 AND l.claim_event=$3 AND l.claim_version=$4 AND l.claim_revision=$5
    AND s.source_order>p.after_order)
    AND NOT EXISTS (SELECT FROM wasm_execution_results WHERE conversation_id=$1 AND plugin_id=$2 AND event_id=$3)
    AND NOT EXISTS (SELECT FROM wasm_action_attempts a WHERE a.conversation_id=$1 AND a.plugin_id=$2 AND a.event_id=$3
      AND a.outcome IN ('committed','replayed') AND NOT EXISTS (SELECT FROM wasm_action_receipts r
       WHERE r.conversation_id=$1 AND r.plugin_id=$2 AND r.request_id=a.request_id AND r.action=a.action))
    AND NOT EXISTS (SELECT FROM wasm_action_receipts r WHERE r.conversation_id=$1 AND r.plugin_id=$2 AND r.event_id=$3
      AND NOT EXISTS (SELECT FROM wasm_action_attempts a WHERE a.conversation_id=$1 AND a.plugin_id=$2 AND a.event_id=$3
       AND a.request_id=r.request_id AND a.action=r.action AND a.outcome='committed'))`, o.group, o.plugin, parts[3], parts[4], prior).Scan(&verified)
		if err != nil {
			return err
		}
		if !verified {
			return blockedRecovery("outstanding claim or Action not reconciled")
		}
		if _, err = clearWasmClaim(ctx, tx, wasmBinding{conversation: o.group, plugin: o.plugin, event: parts[3], version: parts[4]}); err != nil {
			return err
		}
		return o.step(ctx, tx, "RECOVERY_REQUIRED", "OPERATOR_CONFIRMED_TERMINATION_"+parts[3])
	})
	if err != nil {
		return err
	}
	stage, err := o.restore(ctx, "OPERATOR_VERIFIED")
	if err != nil {
		return err
	}
	if stage != "FAILED" && stage != "SUCCEEDED" {
		return blockedRecovery("recovery remains " + stage)
	}
	return nil
}

func (d *wasmDispatcher) recoverOnStart(ctx context.Context) {
	if setting := os.Getenv("IM_LIFECYCLE_RECOVERY"); setting != "" {
		if err := d.operator(ctx, setting); err != nil {
			// A confirmed evidence mismatch or unsuccessful health check
			// leaves the audited pause in place for the next operator.
			if _, ok := err.(blockedRecovery); ok || lifecycleUnavailable(err) {
				log.Printf("Plugin operator recovery refused: %v", err)
				return
			}
			panic(fmt.Errorf("plugin operator recovery failed: %w", err))
		}
	}
}
