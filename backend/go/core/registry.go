package core

import (
	"bytes"
	"context"
	"encoding/base64"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"log"
	"mime"
	"net/http"
	"net/url"
	"os"
	"slices"

	"github.com/jackc/pgx/v5"
)

func regDenied() error { return fail(403, "AUTHORIZATION_DENIED", "Access denied") }
func regConflict() error {
	return fail(409, "REGISTRY_CONFLICT", "Registry version or request conflicts.")
}
func writesEnabled(format string) (bool, error) {
	var key string
	switch format {
	case "2.0":
		key = "IM_REGISTRY_WRITES"
	case "2.1":
		key = "IM_REGISTRY_21_WRITES"
	case "2.2":
		key = "IM_REGISTRY_22_WRITES"
	default:
		return false, fmt.Errorf("unsupported registry format %q", format)
	}
	switch os.Getenv(key) {
	case "", "false":
		return false, nil
	case "true":
		return true, nil
	default:
		return false, fmt.Errorf("invalid registry write configuration for %s", key)
	}
}
func (s *authService) registryHTTP(w http.ResponseWriter, r *http.Request) {
	w.Header().Set("Cache-Control", "no-store")
	id, err := uuid()
	if err != nil {
		panic(err)
	}
	result, status, err := s.registryRequest(r, &id)
	registryResponse(w, "Registry", id, result, status, err)
}

func registryResponse(w http.ResponseWriter, operation, id string, result any, status int, err error) {
	if err == nil {
		groupJSON(w, status, result)
		return
	}
	if e, ok := err.(apiError); ok {
		groupJSON(w, e.Status, regObject{"requestId": id, "error": regObject{"code": e.Code, "message": e.Message}})
		return
	}
	log.Printf("%s %s failed: %v", operation, id, err)
	w.Header().Set("Content-Type", "text/plain; charset=utf-8")
	w.WriteHeader(500)
	if _, err = io.WriteString(w, "Internal Server Error"); err != nil {
		panic(err)
	}
}
func (s *authService) registryRequest(r *http.Request, id *string) (any, int, error) {
	ctx := r.Context()
	post := r.Method == "POST"
	var obj regObject
	var q url.Values
	schemas, err := registrySchemas()
	if err != nil {
		return nil, 0, err
	}
	if post {
		b, err := io.ReadAll(io.LimitReader(r.Body, registryBodyLimit+1))
		if err != nil {
			return nil, 0, err
		}
		if len(b) > registryBodyLimit {
			return nil, 0, regInvalid()
		}
		v, err := registryJSON(b)
		if err != nil {
			return nil, 0, err
		}
		obj, _ = v.(regObject)
		if supplied, ok := obj["requestId"].(string); ok && groupID.MatchString(supplied) {
			*id = supplied
		}
		media, _, mediaErr := mime.ParseMediaType(r.Header.Get("Content-Type"))
		if mediaErr != nil || media != "application/json" || r.URL.RawQuery != "" || r.URL.ForceQuery || !schemas.validRegistration(obj) {
			return nil, 0, regInvalid()
		}
	} else {
		q, err = url.ParseQuery(r.URL.RawQuery)
		if ids := q["requestId"]; len(ids) == 1 && groupID.MatchString(ids[0]) {
			*id = ids[0]
		}
		if err != nil {
			return nil, 0, regInvalid()
		}
		for k, vs := range q {
			if len(vs) != 1 || vs[0] == "" || k != "requestId" && k != "purpose" && k != "expectedHash" {
				return nil, 0, regInvalid()
			}
		}
		b, err := io.ReadAll(io.LimitReader(r.Body, 1))
		if err != nil {
			return nil, 0, err
		}
		if len(b) != 0 || !groupID.MatchString(q.Get("requestId")) || !schemas.valid("Purpose", q.Get("purpose")) || !groupID.MatchString(r.PathValue("conversation")) || !groupID.MatchString(r.PathValue("plugin")) || r.PathValue("version") == "" {
			return nil, 0, regInvalid()
		}
	}
	if len(r.Header.Values("Cookie")) != 0 {
		return nil, 0, regInvalid()
	}
	if len(r.Header.Values("Authorization")) > 1 {
		return nil, 0, regInvalid()
	}
	token, err := bearer(r)
	if err != nil {
		return nil, 0, err
	}
	c, err := s.authenticate(ctx, token)
	if err != nil {
		return nil, 0, err
	}
	if post {
		out, err := s.regRegister(ctx, token, c, obj, schemas)
		return out, 201, err
	}
	out, err := s.regFetch(ctx, token, c, *id, r.PathValue("conversation"), r.PathValue("plugin"), r.PathValue("version"), q, schemas)
	return out, 200, err
}
func regBinding(ctx context.Context, tx pgx.Tx, actor, plugin string, key []byte) error {
	var active bool
	err := tx.QueryRow(ctx, `SELECT true FROM registry_publishers p JOIN registry_keys k USING(public_key)
 WHERE p.publisher_id=$1 AND p.plugin_id=$2 AND p.public_key=$3 AND p.active AND NOT k.revoked FOR SHARE OF p,k`, actor, plugin, key).Scan(&active)
	if errors.Is(err, pgx.ErrNoRows) {
		return regDenied()
	}
	return err
}
func (s *authService) regRegister(ctx context.Context, token string, c claims, obj regObject, schemas regSchemas) (_ any, err error) {
	tx, err := s.db.Begin(ctx)
	if err != nil {
		return nil, err
	}
	defer groupRollback(ctx, tx, &err)
	if err = s.groupSession(ctx, tx, token, c); err != nil {
		return nil, err
	}
	m := obj["package"].(regObject)["manifest"].(regObject)
	key, ok := regBase64(m["signerKey"])
	if !ok {
		return nil, regInvalid()
	}
	if err = regBinding(ctx, tx, c.UserID, m["pluginId"].(string), key); err != nil {
		return nil, err
	}
	p, err := verifyRegistry(obj, schemas)
	if err != nil {
		return nil, err
	}
	// Separate lock namespaces and fixed acquisition order serialize both immutable keys.
	for i, identity := range []string{c.UserID + "/" + p.id, p.plugin + "/" + p.version} {
		if _, err = tx.Exec(ctx, "SELECT pg_advisory_xact_lock($1::integer,hashtext($2))", 30401+i, identity); err != nil {
			return nil, err
		}
	}
	var rp, rv string
	err = tx.QueryRow(ctx, "SELECT plugin_id,version FROM registry_receipts WHERE actor_id=$1 AND request_id=$2", c.UserID, p.id).Scan(&rp, &rv)
	replay := err == nil
	if err != nil && !errors.Is(err, pgx.ErrNoRows) {
		return nil, err
	}
	if replay && (rp != p.plugin || rv != p.version) {
		return nil, regConflict()
	}
	var hash string
	var publisher *string
	err = tx.QueryRow(ctx, "SELECT package_hash,publisher_id::text FROM plugin_artifacts WHERE plugin_id=$1 AND version=$2 FOR SHARE", p.plugin, p.version).Scan(&hash, &publisher)
	exists := err == nil
	if err != nil && !errors.Is(err, pgx.ErrNoRows) {
		return nil, err
	}
	if replay && !exists {
		return nil, errors.New("registry receipt missing its version")
	}
	if !replay {
		enabled, err := writesEnabled(p.format)
		if err != nil {
			return nil, err
		}
		if !enabled {
			return nil, fail(503, "REGISTRY_WRITES_DISABLED", "New registrations are disabled.")
		}
	}
	if exists {
		if hash != p.hash || publisher == nil || *publisher != c.UserID {
			return nil, regConflict()
		}
		if _, err = registryRead(hash); err != nil {
			return nil, err
		}
	} else {
		if err = registryPublish(p.hash, p.raw); err != nil {
			return nil, err
		}
		_, err = tx.Exec(ctx, `INSERT INTO plugin_artifacts(plugin_id,version,package_hash,backend_hash,renderer_hash,manifest,status,registry_format,execution_type,publisher_id,signer_key,validator_version)
   VALUES($1,$2,$3,$4,$5,$6::jsonb,'VERIFIED',$7,$8,$9,$10,$11)`, p.plugin, p.version, p.hash, p.backend, p.renderer, string(regCanonical(p.m)), p.format, p.kind, c.UserID, key, p.validator)
		if err != nil {
			return nil, err
		}
	}
	if !replay {
		_, err = tx.Exec(ctx, "INSERT INTO registry_receipts(actor_id,request_id,plugin_id,version) VALUES($1,$2,$3,$4)", c.UserID, p.id, p.plugin, p.version)
		if err != nil {
			return nil, err
		}
	}
	if err = s.groupSession(ctx, tx, token, c); err != nil {
		return nil, err
	}
	if err = tx.Commit(ctx); err != nil {
		return nil, err
	}
	return p.receipt(), nil
}

const regReadSQL = `SELECT a.registry_format,a.package_hash,a.backend_hash,a.renderer_hash,a.manifest
 FROM plugin_artifacts a JOIN conversation_members m ON m.conversation_id=$2 AND m.user_id=$1 AND m.left_at IS NULL
 JOIN registry_grants g ON g.actor_id=m.user_id AND g.conversation_id=m.conversation_id AND (g.plugin_id,g.version)=(a.plugin_id,a.version) AND g.purpose=$5 AND g.granted
 LEFT JOIN registry_version_access v ON (v.plugin_id,v.version)=(a.plugin_id,a.version)
 WHERE a.plugin_id=$3 AND a.version=$4 AND a.status='VERIFIED'
 AND ((a.registry_format='1.0' AND v.publisher_id IS NOT NULL) OR (a.registry_format IN ('2.0','2.1','2.2') AND EXISTS
 (SELECT 1 FROM registry_publishers p JOIN registry_keys k USING(public_key) WHERE p.plugin_id=a.plugin_id AND p.publisher_id=a.publisher_id AND p.public_key=a.signer_key AND p.active AND NOT k.revoked)))
 AND (($5='TEST' AND g.invited AND g.consented) OR ($5='PREVIEW' AND COALESCE(a.publisher_id,v.publisher_id)=$1
 AND EXISTS (SELECT 1 FROM registry_preview_spaces s WHERE s.conversation_id=$2 AND s.owner_id=$1))
 OR ($5='PUBLIC' AND v.publisher_id=COALESCE(a.publisher_id,v.publisher_id) AND v.approved_by<>v.publisher_id))`

func (s *authService) regFetch(ctx context.Context, token string, c claims, id, conversation, plugin, version string, q url.Values, schemas regSchemas) (_ any, err error) {
	tx, err := s.db.Begin(ctx)
	if err != nil {
		return nil, err
	}
	defer groupRollback(ctx, tx, &err)
	if err = s.groupSession(ctx, tx, token, c); err != nil {
		return nil, err
	}
	var format, hash, renderer string
	var backend *string
	var manifest []byte
	err = tx.QueryRow(ctx, regReadSQL, c.UserID, conversation, plugin, version, q.Get("purpose")).Scan(&format, &hash, &backend, &renderer, &manifest)
	if errors.Is(err, pgx.ErrNoRows) {
		return nil, regDenied()
	}
	if err != nil {
		return nil, err
	}
	if expect := q.Get("expectedHash"); expect != "" && expect != hash {
		return nil, regConflict()
	}
	b, err := registryRead(hash)
	if err != nil {
		return nil, err
	}
	var out regObject
	switch format {
	case "2.0", "2.1", "2.2":
		out = regObject{"requestId": id, "packageHash": hash, "package": json.RawMessage(b)}
	case "1.0":
		var m any
		if err = json.Unmarshal(manifest, &m); err != nil {
			return nil, err
		}
		out = regObject{"requestId": id, "apiVersion": "1.0", "pluginId": plugin, "version": version, "packageHash": hash, "backendHash": "", "rendererHash": renderer, "manifest": m, "packageBase64": base64.StdEncoding.EncodeToString(b)}
		if backend != nil {
			out["backendHash"] = *backend
		}
		if !schemas.valid("GetLegacy", out) {
			return nil, fmt.Errorf("invalid stored legacy metadata for %s/%s", plugin, version)
		}
	default:
		return nil, fmt.Errorf("invalid stored registry format %q", format)
	}
	if err = tx.Commit(ctx); err != nil {
		return nil, err
	}
	return out, nil
}

type instanceAccess struct {
	hash, purpose, format, renderer string
	backend                         *string
	rawManifest                     regObject
	manifest                        struct {
		ExecutionType                    string
		Permissions, Capabilities, Slots []string
	}
	granted map[string]bool
}

func (a *instanceAccess) permitsSlot(slot string) bool {
	return (slot != "conversation_surface" || a.format == "2.1" || a.format == "2.2") && a.granted["ui."+slot] && slices.Contains(a.manifest.Slots, slot) && slices.Contains(a.manifest.Capabilities, "ui")
}

func wasmGrant(ctx context.Context, tx pgx.Tx, b wasmBinding, capability, permission, slot string) (*instanceAccess, error) {
	// Lock before resolving the current gate. Only managed installations may
	// use format 2 or 3 for execution. Legacy retries have no subscription boundary.
	var format string
	err := tx.QueryRow(ctx, `SELECT coalesce(grants->>'grantFormat','') FROM plugin_instances
	WHERE conversation_id=$1 AND plugin_id=$2 AND status='ENABLED' AND active_version=$3 FOR UPDATE`, b.conversation, b.plugin, b.version).Scan(&format)
	if errors.Is(err, pgx.ErrNoRows) {
		return nil, nil
	}
	if err != nil {
		return nil, err
	}
	var eligible bool
	err = tx.QueryRow(ctx, `SELECT EXISTS (
	   SELECT 1 FROM plugin_subscriptions p JOIN wasm_event_sources s USING(conversation_id)
	   JOIN outbox_events e USING(event_id) WHERE p.conversation_id=$1 AND p.plugin_id=$2
	   AND s.event_id=$3 AND s.actor_id=$4 AND p.event_type=$5 AND e.event_type=p.event_type AND s.source_order>p.after_order
	  ) AND (CASE WHEN $6='events' THEN NOT pending AND claim_event IS NULL
	     ELSE claim_event=$3 AND claim_version=$7 AND ($6='queries' OR NOT pending) END) IS TRUE
	  FROM plugin_lifecycle WHERE conversation_id=$1 AND plugin_id=$2`,
		b.conversation, b.plugin, b.event, b.actor, b.kind, capability, b.version).Scan(&eligible)
	managed := !errors.Is(err, pgx.ErrNoRows)
	if managed && err != nil {
		return nil, err
	}
	if managed && !eligible || !managed && format != "1" || registryFormat(format) == "" {
		return nil, nil
	}
	a, err := readInstanceAccess(ctx, tx, b.actor, b.conversation, b.plugin, b.version, true)
	if err != nil || a == nil {
		return nil, err
	}
	if a.manifest.ExecutionType != "BUSINESS" || !slices.Contains(a.manifest.Capabilities, capability) ||
		!a.granted[permission] || !a.granted["event."+b.kind] || !slices.Contains(a.manifest.Capabilities, "events") ||
		(slot != "" && !a.permitsSlot(slot)) {
		return nil, nil
	}
	if b.hash != "" && a.hash != b.hash || (a.format == "2.2") != (b.format == "2.2") {
		return nil, nil
	}
	if a.format == "2.2" {
		if !a.permitsPollEvent(b.kind) || capability == "queries" {
			return nil, nil
		}
		valid, err := validBusinessSource(ctx, tx, b)
		if err != nil || !valid {
			return nil, err
		}
	}
	if managed && capability != "events" {
		if _, err = a.verifiedPackage(b.plugin, b.version, b.event); err != nil {
			return nil, err
		}
	}
	return a, nil
}

// Read-only projections use a repeatable snapshot. Writers also lock the
// instance, grant, original publisher and purpose-specific authority to commit.
func readInstanceAccess(ctx context.Context, tx pgx.Tx, actor, conversation, plugin, version string, lock bool) (*instanceAccess, error) {
	instanceSQL := `SELECT grants FROM plugin_instances WHERE conversation_id=$1 AND plugin_id=$2 AND active_version=$3 AND status='ENABLED'`
	readSQL := regReadSQL + " AND a.registry_format=$6"
	if lock {
		instanceSQL += " FOR UPDATE"
		readSQL += " FOR SHARE OF a,m,g"
	}
	var raw []byte
	err := tx.QueryRow(ctx, instanceSQL, conversation, plugin, version).Scan(&raw)
	if errors.Is(err, pgx.ErrNoRows) {
		return nil, nil
	}
	if err != nil {
		return nil, err
	}
	var stored any
	d := json.NewDecoder(bytes.NewReader(raw))
	d.UseNumber()
	if err = d.Decode(&stored); err != nil {
		return nil, err
	}
	grant, ok := stored.(regObject)
	format := registryFormat(wasmString(grant, "grantFormat"))
	if !ok || len(grant) != 4 || format == "" || grant["pluginVersion"] != version {
		return nil, nil
	}
	purpose, ok := grant["purpose"].(string)
	if !ok || (purpose != "PUBLIC" && purpose != "TEST" && purpose != "PREVIEW") {
		return nil, nil
	}
	gp, ok := grant["permissions"].([]any)
	if !ok {
		return nil, nil
	}
	a := &instanceAccess{purpose: purpose, granted: map[string]bool{}}
	a.format = format
	err = tx.QueryRow(ctx, readSQL, actor, conversation, plugin, version, purpose, format).Scan(nil, &a.hash, &a.backend, &a.renderer, &a.rawManifest)
	if errors.Is(err, pgx.ErrNoRows) {
		return nil, nil
	}
	if err != nil {
		return nil, err
	}
	if err = json.Unmarshal(regCanonical(a.rawManifest), &a.manifest); err != nil {
		return nil, err
	}
	if a.format == "2.2" {
		var managed bool
		if err = tx.QueryRow(ctx, "SELECT EXISTS (SELECT FROM plugin_lifecycle WHERE conversation_id=$1 AND plugin_id=$2)", conversation, plugin).Scan(&managed); err != nil {
			return nil, err
		}
		if !managed || a.manifest.ExecutionType != "BUSINESS" {
			return nil, nil
		}
	}
	for _, p := range gp {
		perm, ok := p.(string)
		if !ok || a.granted[perm] || !slices.Contains(a.manifest.Permissions, perm) {
			return nil, nil
		}
		a.granted[perm] = true
	}
	if !lock {
		return a, nil
	}
	allowed, err := lockRegistryAuthority(ctx, tx, actor, conversation, plugin, version, purpose)
	if !allowed || err != nil {
		return nil, err
	}
	return a, nil
}

// Check both halves against the same immutable row. Only the UI subset
// may subsequently be released to the isolated renderer.
func (a *instanceAccess) verifiedPackage(plugin, version, request string) (regObject, error) {
	p, pkg, err := loadPackage(a.hash, request)
	if err != nil {
		return nil, err
	}
	if p.plugin != plugin || p.version != version || p.format != a.format ||
		p.renderer != a.renderer || (a.backend == nil) != (p.backend == nil) || a.backend != nil && *a.backend != *p.backend ||
		!bytes.Equal(regCanonical(p.m), regCanonical(a.rawManifest)) {
		return nil, regDamaged()
	}
	return pkg, nil
}

func lockRegistryAuthority(ctx context.Context, tx pgx.Tx, actor, conversation, plugin, version, purpose string) (bool, error) {
	var publisher string
	var key []byte
	err := tx.QueryRow(ctx, `SELECT publisher_id,signer_key FROM plugin_artifacts WHERE plugin_id=$1 AND version=$2`, plugin, version).Scan(&publisher, &key)
	if err != nil {
		return false, err
	}
	if err = regBinding(ctx, tx, publisher, plugin, key); err != nil {
		if refusal, ok := err.(apiError); ok && refusal.Code == "AUTHORIZATION_DENIED" {
			return false, nil
		}
		return false, err
	}
	var locked bool
	switch purpose {
	case "PUBLIC":
		err = tx.QueryRow(ctx, `SELECT true FROM registry_version_access WHERE plugin_id=$1 AND version=$2 AND publisher_id=$3 AND approved_by<>publisher_id FOR SHARE`, plugin, version, publisher).Scan(&locked)
	case "PREVIEW":
		err = tx.QueryRow(ctx, `SELECT true FROM registry_preview_spaces WHERE conversation_id=$1 AND owner_id=$2 FOR SHARE`, conversation, actor).Scan(&locked)
	}
	if errors.Is(err, pgx.ErrNoRows) {
		return false, nil
	}
	if err != nil {
		return false, err
	}
	return true, nil
}

// A stored package is untrusted until the volume digest, signed manifest and
// actual payloads have passed the same checks as registration.
func loadPackage(hash, request string) (regPackage, regObject, error) {
	raw, err := registryRead(hash)
	if err != nil {
		return regPackage{}, nil, err
	}
	v, err := registryJSON(raw)
	if err != nil {
		return regPackage{}, nil, storedPackageError(err)
	}
	pkg, ok := v.(regObject)
	schemas, err := registrySchemas()
	if err != nil {
		return regPackage{}, nil, err
	}
	req := regObject{"requestId": request, "packageHash": hash, "package": pkg}
	if !ok || !schemas.validRegistration(req) {
		return regPackage{}, nil, regDamaged()
	}
	verified, err := verifyRegistry(req, schemas)
	if err != nil {
		return regPackage{}, nil, storedPackageError(err)
	}
	return verified, pkg, nil
}

func storedPackageError(err error) error {
	if e, ok := err.(apiError); ok && e.Code == "VALIDATION_FAILED" {
		return regDamaged()
	}
	return err
}

func wasmModule(hash string, b wasmBinding) ([]byte, error) {
	verified, pkg, err := loadPackage(hash, b.event)
	if err != nil {
		return nil, err
	}
	if verified.plugin != b.plugin || verified.version != b.version || verified.kind != "BUSINESS" || verified.backend == nil {
		return nil, regDamaged()
	}
	return backendModule(pkg, *verified.backend, verified.m["backendEntry"])
}

func backendModule(pkg regObject, hash string, entry any) ([]byte, error) {
	for _, v := range pkg["payloads"].([]any) {
		file := v.(regObject)
		if file["path"] == entry {
			data, ok := regBase64(file["base64"])
			if !ok || digest(data) != hash {
				return nil, regDamaged()
			}
			return data, nil
		}
	}
	return nil, regDamaged()
}
