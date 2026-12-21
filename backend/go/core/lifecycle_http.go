package core

import (
	"context"
	"encoding/json"
	"errors"
	"log"
	"net/http"
	"slices"
	"strconv"

	"github.com/jackc/pgx/v5"
)

type lifeTarget struct {
	Version     string   `json:"version"`
	PackageHash string   `json:"packageHash"`
	Purpose     string   `json:"purpose"`
	Permissions []string `json:"permissions"`
}

type lifeOperation struct {
	d                            *wasmDispatcher
	actor                        claims
	token, group, id, plugin, op string
	command                      regObject
	target                       lifeTarget
	expected                     int64
	selection                    *int64
	retained                     bool
}

type lifeConflict struct{ field, reason string }

func (e lifeConflict) Error() string { return e.field + ": " + e.reason }

var invalidState = lifeConflict{"operation", "INVALID_STATE"}
var incompatibleTarget = lifeConflict{"target", "INCOMPATIBLE"}

type unconfirmedCommit struct{ error }

func (e unconfirmedCommit) Unwrap() error { return e.error }

func (d *wasmDispatcher) lifecycleHTTP(w http.ResponseWriter, r *http.Request) {
	w.Header().Set("Cache-Control", "no-store")
	id, err := uuid()
	if err != nil {
		panic(err)
	}
	output, err := d.lifecycleRequest(r, &id)
	switch e := err.(type) {
	case lifeConflict:
		violation := regObject{"field": e.field, "reason": e.reason}
		groupJSON(w, 409, regObject{"requestId": id, "error": regObject{"code": "LIFECYCLE_CONFLICT", "message": "Plugin operation conflicts.", "violations": []regObject{violation}}})
		return
	case unconfirmedCommit:
		log.Printf("Plugin operation %s commit unconfirmed: %v", id, e)
		err = fail(503, "LIFECYCLE_UNCONFIRMED", "Check the original operation.")
	}
	registryResponse(w, "Plugin operation", id, output, 200, err)
}

func lifeRevision(value any) (int64, bool) {
	n, ok := value.(json.Number)
	if !ok {
		return 0, false
	}
	v, ok := syncInteger(json.RawMessage(n), 1<<53)
	return int64(v), ok && v < 1<<53
}

// Store the parsed command, normalizing only the permission set and integer spelling.
func (o *lifeOperation) parse(obj regObject) error {
	o.id, o.plugin, o.op = wasmString(obj, "requestId"), wasmString(obj, "pluginId"), wasmString(obj, "operation")
	rev, ok := lifeRevision(obj["expectedRevision"])
	if !ok || !groupID.MatchString(o.id) || !groupID.MatchString(o.plugin) {
		return groupInvalid()
	}
	o.expected, o.command = rev, obj
	obj["expectedRevision"] = rev
	switch o.op {
	case "DISABLE", "UNINSTALL":
		if len(obj) != 4 {
			return groupInvalid()
		}
		return nil
	case "INSTALL":
		o.retained, ok = obj["confirmRetained"].(bool)
		if !ok || len(obj) != 6 {
			return groupInvalid()
		}
	case "ENABLE":
		if len(obj) != 5 {
			return groupInvalid()
		}
	case "UPGRADE", "ROLLBACK":
		v, exists := obj["expectedPresentationRevision"]
		if !exists || len(obj) != 6 {
			return groupInvalid()
		}
		if v != nil {
			rev, ok := lifeRevision(v)
			if !ok {
				return groupInvalid()
			}
			o.selection = &rev
			obj["expectedPresentationRevision"] = rev
		}
	default:
		return groupInvalid()
	}
	t, _ := obj["target"].(regObject)
	s, err := registrySchemas()
	if err != nil {
		return err
	}
	p, ok := t["permissions"].([]any)
	if len(t) != 4 || !ok || len(p) > 24 || !s.valid("Version", t["version"]) || !s.valid("Digest", t["packageHash"]) || !s.valid("Purpose", t["purpose"]) {
		return groupInvalid()
	}
	perms := make([]string, len(p))
	for i, k := range p {
		if !s.validIn("2.1/", "BusinessPermission", k) && !s.validIn("2.2/", "Permission", k) {
			return groupInvalid()
		}
		perms[i] = k.(string)
	}
	slices.Sort(perms)
	if len(slices.Compact(perms)) != len(perms) {
		return groupInvalid()
	}
	t["permissions"] = perms
	o.target = lifeTarget{t["version"].(string), t["packageHash"].(string), t["purpose"].(string), perms}
	return nil
}

func (d *wasmDispatcher) lifecycleRequest(r *http.Request, id *string) (any, error) {
	obj, err := presentationInput(r, id)
	if err != nil {
		return nil, err
	}
	o := &lifeOperation{d: d, group: r.PathValue("conversationId"), id: r.PathValue("operationId"), plugin: r.PathValue("pluginId")}
	if !groupID.MatchString(o.group) || r.URL.RawPath != "" {
		return nil, groupInvalid()
	}
	if r.Method == "POST" {
		if err = o.parse(obj); err != nil {
			return nil, err
		}
	} else if !groupID.MatchString(o.id) && !groupID.MatchString(o.plugin) {
		return nil, groupInvalid()
	}
	o.token, err = bearer(r)
	if err != nil {
		return nil, err
	}
	ctx := r.Context()
	o.actor, err = d.core.authenticate(ctx, o.token)
	if err != nil {
		return nil, err
	}
	if r.Method == "GET" {
		return o.lookup(ctx, *id)
	}
	return o.submit(ctx)
}

func (o *lifeOperation) receipt(request, plugin string, revision int64, progress string) regObject {
	return regObject{"requestId": request, "operationId": o.id, "pluginId": plugin, "conversationId": o.group, "revision": revision, "progress": progress}
}

func (o *lifeOperation) find(ctx context.Context, tx pgx.Tx, request string) (regObject, error) {
	var revision int64
	var plugin, progress string
	var matches bool
	err := tx.QueryRow(ctx, `SELECT plugin_id,revision,command=$4::jsonb,
  (SELECT progress FROM plugin_operation_steps s WHERE (s.conversation_id,s.plugin_id,s.revision)=(p.conversation_id,p.plugin_id,p.revision) ORDER BY step_id DESC LIMIT 1)
 FROM plugin_operations p WHERE actor_id=$1 AND conversation_id=$2 AND request_id=$3`,
		o.actor.UserID, o.group, o.id, string(regCanonical(o.command))).Scan(&plugin, &revision, &matches, &progress)
	if errors.Is(err, pgx.ErrNoRows) {
		return nil, nil
	}
	if err != nil {
		return nil, err
	}
	if o.command != nil && !matches {
		return nil, lifeConflict{"requestId", "DIFFERENT_INPUT"}
	}
	return o.receipt(request, plugin, revision, progress), nil
}

func (o *lifeOperation) lookup(ctx context.Context, request string) (_ any, err error) {
	tx, err := o.d.core.db.Begin(ctx)
	if err != nil {
		return nil, err
	}
	defer groupRollback(ctx, tx, &err)
	if err = o.authorize(ctx, tx); err != nil {
		return nil, err
	}
	var out regObject
	if o.id != "" {
		out, err = o.find(ctx, tx, request)
		if err != nil {
			return nil, err
		}
		if out == nil {
			return nil, regDenied()
		}
	} else {
		st, err := o.state(ctx, tx)
		if err != nil {
			return nil, err
		}
		var version, progress any
		if st.status == "ENABLED" {
			a, err := readInstanceAccess(ctx, tx, o.actor.UserID, o.group, o.plugin, st.active, true)
			if err != nil {
				return nil, err
			}
			if a != nil {
				version = st.active
			}
		}
		if st.progress != "" {
			progress = st.progress
		}
		out = regObject{"requestId": request, "conversationId": o.group, "pluginId": o.plugin, "revision": st.rev, "status": st.status, "activeVersion": version, "progress": progress}
	}
	if err = o.d.core.groupSession(ctx, tx, o.token, o.actor); err != nil {
		return nil, err
	}
	return out, tx.Commit(ctx)
}

func revisionConflict(field string, n int64) error {
	return lifeConflict{field, strconv.FormatInt(n, 10)}
}
