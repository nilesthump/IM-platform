package core

import (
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

	"github.com/jackc/pgx/v5"
)

func regDenied() error { return fail(403, "AUTHORIZATION_DENIED", "Access denied") }
func regConflict() error {
	return fail(409, "REGISTRY_CONFLICT", "Registry version or request conflicts.")
}
func writesEnabled() (bool, error) {
	switch os.Getenv("IM_REGISTRY_WRITES") {
	case "", "false":
		return false, nil
	case "true":
		return true, nil
	default:
		return false, fmt.Errorf("invalid registry write configuration")
	}
}
func (s *authService) registryHTTP(w http.ResponseWriter, r *http.Request) {
	w.Header().Set("Cache-Control", "no-store")
	id, err := uuid()
	if err != nil {
		panic(err)
	}
	result, status, err := s.registryRequest(r, &id)
	if err == nil {
		groupJSON(w, status, result)
		return
	}
	if e, ok := err.(apiError); ok {
		groupJSON(w, e.Status, regObject{"requestId": id, "error": regObject{"code": e.Code, "message": e.Message}})
		return
	}
	log.Printf("Registry %s failed: %v", id, err)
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
		if mediaErr != nil || media != "application/json" || r.URL.RawQuery != "" || r.URL.ForceQuery || !schemas.valid("Register", obj) {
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
		enabled, err := writesEnabled()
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
   VALUES($1,$2,$3,$4,$5,$6::jsonb,'VERIFIED','2.0',$7,$8,$9,'registry-2.0.0')`, p.plugin, p.version, p.hash, p.backend, p.renderer, string(regCanonical(p.m)), p.kind, c.UserID, key)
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
 AND ((a.registry_format='1.0' AND v.publisher_id IS NOT NULL) OR (a.registry_format='2.0' AND EXISTS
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
	if format == "2.0" {
		out = regObject{"requestId": id, "packageHash": hash, "package": json.RawMessage(b)}
	} else {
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
	}
	if err = tx.Commit(ctx); err != nil {
		return nil, err
	}
	return out, nil
}
