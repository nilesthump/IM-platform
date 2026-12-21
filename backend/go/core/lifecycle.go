package core

import (
	"bytes"
	"context"
	"errors"
	"io"
	"slices"
	"strings"
	"time"

	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgconn"
)

type lifeState struct {
	status, active, previous, purpose, retained string
	rev, operation                              int64
	pending, claimed, snapshot                  bool
	progress                                    string
	selected                                    bool
	presentation                                int64
}

func registryFormat(grant string) string {
	switch grant {
	case "1":
		return "2.0"
	case "2":
		return "2.1"
	case "3":
		return "2.2"
	}
	return ""
}

func (o *lifeOperation) authorize(ctx context.Context, tx pgx.Tx) error {
	if o.token != "" {
		if err := o.d.core.groupSession(ctx, tx, o.token, o.actor); err != nil {
			return err
		}
	}
	var owner bool
	err := tx.QueryRow(ctx, `SELECT true FROM conversations c JOIN conversation_members m USING(conversation_id)
  WHERE c.conversation_id=$1 AND c.kind='GROUP' AND m.user_id=$2 AND m.left_at IS NULL AND m.role='OWNER'
  FOR UPDATE OF c FOR SHARE OF m`, o.group, o.actor.UserID).Scan(&owner)
	if errors.Is(err, pgx.ErrNoRows) {
		return regDenied()
	}
	return err
}

// Group serialization covers first installation and presentation changes.
// All other writers, including callbacks, serialize on the instance before
// inspecting lifecycle state in a fresh READ COMMITTED statement.
func (o *lifeOperation) state(ctx context.Context, tx pgx.Tx) (s lifeState, err error) {
	err = tx.QueryRow(ctx, `SELECT status,coalesce(active_version,''),coalesce(previous_version,''),
 coalesce(grants->>'purpose','') FROM plugin_instances
 WHERE conversation_id=$1 AND plugin_id=$2 FOR UPDATE`, o.group, o.plugin).Scan(&s.status, &s.active, &s.previous, &s.purpose)
	if errors.Is(err, pgx.ErrNoRows) {
		return lifeState{status: "ABSENT"}, nil
	}
	if err != nil {
		return s, err
	}
	err = tx.QueryRow(ctx, `SELECT revision,operation_revision,pending,coalesce(retained_purpose,''),claim_event IS NOT NULL,snapshot IS NOT NULL,
 (SELECT progress FROM plugin_operation_steps p WHERE (p.conversation_id,p.plugin_id,p.revision)=(l.conversation_id,l.plugin_id,l.operation_revision) ORDER BY step_id DESC LIMIT 1)
 FROM plugin_lifecycle l WHERE conversation_id=$1 AND plugin_id=$2 FOR UPDATE`, o.group, o.plugin).
		Scan(&s.rev, &s.operation, &s.pending, &s.retained, &s.claimed, &s.snapshot, &s.progress)
	if errors.Is(err, pgx.ErrNoRows) {
		return s, regDenied()
	}
	if err != nil {
		return s, err
	}
	if s.pending == (s.progress == "SUCCEEDED" || s.progress == "FAILED") {
		return s, errors.New("inconsistent lifecycle progress")
	}
	err = tx.QueryRow(ctx, `SELECT revision,plugin_id IS NOT DISTINCT FROM $2 FROM group_presentations
 WHERE conversation_id=$1 FOR UPDATE`, o.group, o.plugin).Scan(&s.presentation, &s.selected)
	if errors.Is(err, pgx.ErrNoRows) {
		err = nil
	}
	return s, err
}

func (o *lifeOperation) transaction(ctx context.Context, fn func(pgx.Tx, []string) error) error {
	for {
		err := o.attempt(ctx, fn)
		if err != errPresentationMembersChanged {
			return err
		}
		// As for presentation, only retry a membership expansion before any write.
	}
}

func (o *lifeOperation) attempt(ctx context.Context, fn func(pgx.Tx, []string) error) (err error) {
	tx, err := o.d.core.db.Begin(ctx)
	if err != nil {
		return err
	}
	defer groupRollback(ctx, tx, &err)
	locked, err := lockGroupUsers(ctx, tx, o.group, o.actor.UserID)
	if err != nil {
		return err
	}
	if err = o.authorize(ctx, tx); err != nil {
		return err
	}
	members, err := lockedGroupRecipients(ctx, tx, o.group, locked)
	if err != nil {
		return err
	}
	if err = fn(tx, members); err != nil {
		return err
	}
	if o.token != "" {
		if err = o.d.core.groupSession(ctx, tx, o.token, o.actor); err != nil {
			return err
		}
	}
	err = tx.Commit(ctx)
	// Deferred constraint errors are definite failures, even though they surface
	// from Commit. Only a lost transport can hide the server's actual decision.
	if uncertainCommit(err) {
		return unconfirmedCommit{err}
	}
	return err
}

func uncertainCommit(err error) bool {
	var server *pgconn.PgError
	return err != nil && !errors.As(err, &server) && !errors.Is(err, pgx.ErrTxCommitRollback) && (outboxTransportFailure(err) || errors.Is(err, io.EOF) || errors.Is(err, io.ErrUnexpectedEOF))
}

// This is the same exact-actor, scope and purpose test as Registry fetch.
// Do not touch the volume, or compare the expected digest, until it passes.
func (o *lifeOperation) artifact(ctx context.Context, tx pgx.Tx, t lifeTarget) (regPackage, error) {
	var format, hash, renderer string
	var backend *string
	var manifest regObject
	var empty regPackage
	err := tx.QueryRow(ctx, regReadSQL+` AND a.registry_format IN ('2.0','2.1','2.2') FOR SHARE OF a,m,g`,
		o.actor.UserID, o.group, o.plugin, t.Version, t.Purpose).Scan(&format, &hash, &backend, &renderer, &manifest)
	if errors.Is(err, pgx.ErrNoRows) {
		return empty, regDenied()
	}
	if err != nil {
		return empty, err
	}
	ok, err := lockRegistryAuthority(ctx, tx, o.actor.UserID, o.group, o.plugin, t.Version, t.Purpose)
	if err != nil {
		return empty, err
	}
	if !ok {
		return empty, regDenied()
	}
	if t.PackageHash != "" && t.PackageHash != hash {
		return empty, incompatibleTarget
	}
	p, _, err := loadPackage(hash, o.id)
	if err != nil {
		return empty, err
	}
	var metadata bool
	err = tx.QueryRow(ctx, `SELECT signer_key=$3 AND execution_type=$4 AND validator_version=$5 FROM plugin_artifacts WHERE plugin_id=$1 AND version=$2`,
		o.plugin, t.Version, p.key, p.kind, p.validator).Scan(&metadata)
	if err != nil {
		return empty, err
	}
	if !metadata || p.plugin != o.plugin || p.version != t.Version || p.format != format || !bytes.Equal(regCanonical(manifest), regCanonical(p.m)) ||
		p.renderer != renderer || (backend == nil) != (p.backend == nil) || (backend != nil && *backend != *p.backend) {
		return empty, regDamaged()
	}
	for _, permission := range t.Permissions {
		if !slices.Contains(p.m["permissions"].([]any), any(permission)) {
			return empty, regDenied()
		}
	}
	return p, nil
}

func (o *lifeOperation) switching() bool { return o.op == "UPGRADE" || o.op == "ROLLBACK" }

func (o *lifeOperation) validate(ctx context.Context, tx pgx.Tx, s lifeState, p regPackage) error {
	if o.switching() {
		if s.selected != (o.selection != nil) || o.selection != nil && *o.selection != s.presentation {
			return revisionConflict("expectedPresentationRevision", s.presentation)
		}
		if s.selected && (p.format != "2.1" && p.format != "2.2" || !slices.Contains(o.target.Permissions, "ui.conversation_surface")) {
			return incompatibleTarget
		}
		if s.selected && s.presentation == 1<<53-1 {
			return invalidState
		}
		if p.version == s.active || o.op == "ROLLBACK" && p.version != s.previous {
			return incompatibleTarget
		}
	}
	if o.op == "ENABLE" && p.version != s.active {
		return incompatibleTarget
	}
	baseline, purpose := s.active, s.purpose
	if o.op == "INSTALL" {
		if o.retained != (s.retained != "") {
			return invalidState
		}
		if !o.retained {
			return nil
		}
		baseline, purpose = s.previous, s.retained
	}
	if o.target.Purpose != purpose {
		return incompatibleTarget
	}
	var kind string
	var hash *string
	err := tx.QueryRow(ctx, `SELECT execution_type,backend_hash FROM plugin_artifacts WHERE plugin_id=$1 AND version=$2`, o.plugin, baseline).Scan(&kind, &hash)
	if err != nil {
		return err
	}
	if kind != p.kind {
		return incompatibleTarget
	}
	if kind == "BUSINESS" && o.op != "ENABLE" {
		var compatible bool
		err = tx.QueryRow(ctx, `SELECT NOT EXISTS (SELECT 1 FROM plugin_kv WHERE conversation_id=$1 AND plugin_id=$2
   AND (schema_version<>1 OR $3::text IS DISTINCT FROM $4::text))`, o.group, o.plugin, hash, p.backend).Scan(&compatible)
		if err != nil {
			return err
		}
		if !compatible {
			return incompatibleTarget
		}
	}
	return nil
}

func (o *lifeOperation) grants(p regPackage) string {
	format := "1"
	if p.format == "2.1" {
		format = "2"
	} else if p.format == "2.2" {
		format = "3"
	}
	return string(regCanonical(regObject{"grantFormat": format, "pluginVersion": p.version, "purpose": o.target.Purpose, "permissions": o.target.Permissions}))
}

func (o *lifeOperation) allowed(s lifeState) bool {
	if s.pending || s.rev == 1<<53-1 {
		return false
	}
	switch o.op {
	case "INSTALL":
		return s.status == "ABSENT" || s.status == "RETAINED" || s.status == "INSTALL_FAILED"
	case "ENABLE":
		return s.status == "DISABLED" || s.status == "AUTO_DISABLED"
	case "DISABLE", "UPGRADE", "ROLLBACK":
		return s.status == "ENABLED"
	case "UNINSTALL":
		return !s.selected && (s.status == "DISABLED" || s.status == "AUTO_DISABLED" || s.status == "INSTALL_FAILED")
	}
	return false
}

func (o *lifeOperation) submit(ctx context.Context) (any, error) {
	var replay regObject
	var stage string
	var drainStart time.Time
	err := o.transaction(ctx, func(tx pgx.Tx, members []string) error {
		var err error
		replay, err = o.find(ctx, tx, o.id)
		if replay != nil || err != nil {
			return err
		}
		s, err := o.state(ctx, tx)
		if err != nil {
			return err
		}
		var p regPackage
		if o.target.Version != "" {
			p, err = o.artifact(ctx, tx, o.target)
			if err != nil {
				return err
			}
		}
		if s.rev != o.expected {
			return revisionConflict("expectedRevision", s.rev)
		}
		if !o.allowed(s) {
			return invalidState
		}
		if o.target.Version != "" {
			if err = o.validate(ctx, tx, s, p); err != nil {
				return err
			}
		}
		if s.status == "ABSENT" {
			_, err = tx.Exec(ctx, `INSERT INTO plugin_instances(conversation_id,plugin_id,status) VALUES($1,$2,'INSTALLING')`, o.group, o.plugin)
			if err != nil {
				return err
			}
		}
		_, err = tx.Exec(ctx, `INSERT INTO plugin_operations(actor_id,conversation_id,request_id,plugin_id,revision,command)
  VALUES($1,$2,$3,$4,$5,$6::jsonb)`, o.actor.UserID, o.group, o.id, o.plugin, s.rev+1, string(regCanonical(o.command)))
		if err != nil {
			return err
		}
		_, err = tx.Exec(ctx, `INSERT INTO plugin_lifecycle(conversation_id,plugin_id,revision,operation_revision,pending)
  VALUES($1,$2,$3,$3,true) ON CONFLICT (conversation_id,plugin_id) DO UPDATE SET revision=$3,operation_revision=$3,pending=true`,
			o.group, o.plugin, s.rev+1)
		if err != nil {
			return err
		}
		stage = "PREPARING"
		switch {
		case o.op == "INSTALL":
			_, err = tx.Exec(ctx, `UPDATE plugin_instances SET status='INSTALLING',desired_version=$3,grants=$4::jsonb,updated_at=now()
    WHERE conversation_id=$1 AND plugin_id=$2`, o.group, o.plugin, p.version, o.grants(p))
			if err != nil {
				return err
			}
			if err = o.notify(ctx, tx, members, "INSTALLING"); err != nil {
				return err
			}
		case o.switching() && p.kind == "BUSINESS" || o.op == "DISABLE" && s.claimed:
			stage = "DRAINING"
		case o.op == "DISABLE" || o.op == "UNINSTALL" || o.switching():
			stage = "SUCCEEDED"
			return o.apply(ctx, tx, members, s, p)
		}
		if err = o.step(ctx, tx, stage, ""); err != nil {
			return err
		}
		// The pause becomes visible at commit. A delayed COMMIT reply must
		// consume the same budget as any other time spent draining.
		if stage == "DRAINING" {
			drainStart = time.Now()
		}
		return nil
	})
	if err != nil {
		return nil, err
	}
	if replay != nil {
		return replay, nil
	}
	if stage != "SUCCEEDED" {
		// Finish a durably accepted operation even when its HTTP response is lost.
		work, cancel := context.WithTimeout(context.WithoutCancel(ctx), 45*time.Second)
		defer cancel()
		stage, err = o.prepare(work, stage, drainStart)
		if err != nil {
			var auth apiError
			if errors.As(err, &auth) && (auth.Status == 401 || auth.Status == 403) {
				if auditErr := o.authorityLost(work); auditErr != nil {
					return nil, errors.Join(err, auditErr)
				}
			}
			return nil, err
		}
	}
	return o.receipt(o.id, o.plugin, o.expected+1, stage), nil
}

func (o *lifeOperation) step(ctx context.Context, tx pgx.Tx, stage, reason string) error {
	if stage == "FAILED" || stage == "SUCCEEDED" {
		result, err := tx.Exec(ctx, `UPDATE plugin_lifecycle SET pending=false,snapshot=NULL
   WHERE conversation_id=$1 AND plugin_id=$2 AND operation_revision=$3 AND pending AND claim_event IS NULL`, o.group, o.plugin, o.expected+1)
		if err != nil {
			return err
		}
		if result.RowsAffected() != 1 {
			return errors.New("cannot complete a lifecycle operation with unresolved calls")
		}
	}
	_, err := tx.Exec(ctx, `INSERT INTO plugin_operation_steps(conversation_id,plugin_id,revision,progress,reason) VALUES($1,$2,$3,$4,NULLIF($5,''))`,
		o.group, o.plugin, o.expected+1, stage, reason)
	return err
}

func (o *lifeOperation) notify(ctx context.Context, tx pgx.Tx, members []string, status string) error {
	for _, user := range members {
		if err := writeUserStateEvent(ctx, tx, user, "plugin.changed", o.group, true); err != nil {
			return err
		}
	}
	if o.token == "" {
		return nil
	} // An operator cannot originate a member event.
	event, err := uuid()
	if err != nil {
		return err
	}
	_, err = tx.Exec(ctx, `INSERT INTO outbox_events(event_id,aggregate_type,aggregate_id,event_type,conversation_id,payload)
 VALUES($1,'conversation',$2,'plugin.lifecycle',$2,jsonb_build_object('pluginId',$3::text,'status',$4::text))`, event, o.group, o.plugin, status)
	if err != nil {
		return err
	}
	return bindWasmSource(ctx, tx, event, o.group, o.actor.UserID)
}

func (o *lifeOperation) apply(ctx context.Context, tx pgx.Tx, members []string, s lifeState, p regPackage) error {
	status := "ENABLED"
	var err error
	switch o.op {
	case "DISABLE":
		status = "DISABLED"
		_, err = tx.Exec(ctx, `UPDATE plugin_instances SET status='DISABLED',updated_at=now() WHERE conversation_id=$1 AND plugin_id=$2`, o.group, o.plugin)
	case "UNINSTALL":
		status = "RETAINED"
		_, err = tx.Exec(ctx, `UPDATE plugin_lifecycle SET retained_purpose=coalesce(retained_purpose,$3) WHERE conversation_id=$1 AND plugin_id=$2`, o.group, o.plugin, s.purpose)
		if err != nil {
			return err
		}
		_, err = tx.Exec(ctx, `UPDATE plugin_instances SET status='RETAINED',previous_version=coalesce(active_version,previous_version,desired_version),
   active_version=NULL,desired_version=NULL,grants='{}',updated_at=now() WHERE conversation_id=$1 AND plugin_id=$2`, o.group, o.plugin)
	default:
		if o.switching() && s.selected {
			result, e := tx.Exec(ctx, `UPDATE group_presentations SET version=$3,revision=revision+1
    WHERE conversation_id=$1 AND plugin_id=$2 AND revision=$4 AND version=$5 AND purpose=$6`, o.group, o.plugin, p.version, s.presentation, s.active, o.target.Purpose)
			if e != nil {
				return e
			}
			if result.RowsAffected() != 1 {
				return errors.New("inconsistent selected plugin")
			}
		}
		_, err = tx.Exec(ctx, `UPDATE plugin_instances SET status='ENABLED',active_version=$3,desired_version=NULL,grants=$4::jsonb,
    previous_version=CASE WHEN $5 THEN active_version WHEN $6 THEN NULL ELSE previous_version END,
    consecutive_violations=CASE WHEN $5 THEN consecutive_violations ELSE 0 END,updated_at=now() WHERE conversation_id=$1 AND plugin_id=$2`,
			o.group, o.plugin, p.version, o.grants(p), o.switching(), o.op == "INSTALL")
		if err != nil {
			return err
		}
		_, err = tx.Exec(ctx, `UPDATE plugin_lifecycle SET retained_purpose=NULL WHERE conversation_id=$1 AND plugin_id=$2`, o.group, o.plugin)
	}
	if err != nil {
		return err
	}
	if err = o.notify(ctx, tx, members, status); err != nil {
		return err
	}
	// A new subscription starts after the change which enabled it. Continuous
	// subscriptions keep their original boundary across a version change,
	// except poll.vote which is pinned to its original version and interval.
	if p.kind == "BUSINESS" || status != "ENABLED" {
		events := []string{}
		for _, permission := range o.target.Permissions {
			if e, ok := strings.CutPrefix(permission, "event."); ok {
				events = append(events, e)
			}
		}
		if _, err = tx.Exec(ctx, `DELETE FROM plugin_subscriptions WHERE conversation_id=$1 AND plugin_id=$2 AND (NOT(event_type=ANY($3::text[])) OR (event_type='poll.vote' AND $4))`, o.group, o.plugin, events, o.switching()); err != nil {
			return err
		}
		for _, event := range events {
			if _, err = tx.Exec(ctx, `INSERT INTO plugin_subscriptions(conversation_id,plugin_id,event_type) VALUES($1,$2,$3) ON CONFLICT DO NOTHING`, o.group, o.plugin, event); err != nil {
				return err
			}
		}
	}
	return o.step(ctx, tx, "SUCCEEDED", "")
}
