package core

import (
	"bytes"
	"context"
	"crypto/rand"
	"crypto/subtle"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"log"
	"net/http"
	"os"
	"strconv"
	"strings"
	"sync"
	"time"
	"unicode/utf8"

	"github.com/jackc/pgx/v5"
)

// State belongs to this Core only. The table lock never spans a database or
// file operation. The per-load lock serializes boot, bind, release and reads.
type surfaceDelivery struct {
	auth     *authService
	mu       sync.Mutex
	loads    map[string]*surfaceLoad
	window   time.Time
	requests int
}

type surfaceLoad struct {
	until    time.Time // immutable monotonic deadline, including time spent waiting
	mu       sync.Mutex
	proof    string
	binding  *surfaceBinding
	consumed map[surfaceFile]bool
	retired  bool
}

type surfaceBinding struct {
	actor                                                    claims
	request, group, plugin, version, purpose, hash, renderer string
	revision                                                 uint64
}

type surfaceFile struct {
	digest, dest string
}

func (d *surfaceDelivery) allow() bool {
	d.mu.Lock()
	defer d.mu.Unlock()
	now := time.Now()
	if now.Sub(d.window) >= time.Second {
		d.window, d.requests = now, 0
	}
	if d.requests >= 512 {
		return false
	}
	d.requests++
	return true
}

func (d *surfaceDelivery) issue(id string) bool {
	d.mu.Lock()
	defer d.mu.Unlock()
	now := time.Now()
	for key, l := range d.loads {
		if !now.Before(l.until) {
			delete(d.loads, key)
		}
	}
	if len(d.loads) >= 4096 || d.loads[id] != nil {
		return false
	}
	d.loads[id] = &surfaceLoad{until: now.Add(time.Minute)}
	return true
}

// A caller already queued on an ID must see its retirement. Keep a tombstone
// until expiry rather than allowing a delayed bootstrap or bind to revive it.
func (d *surfaceDelivery) lock(id string) *surfaceLoad {
	d.mu.Lock()
	l := d.loads[id]
	d.mu.Unlock()
	if l != nil {
		l.mu.Lock()
		if l.retired || !time.Now().Before(l.until) {
			l.mu.Unlock()
			return nil
		}
	}
	return l
}

func (l *surfaceLoad) retire() {
	l.retired, l.proof, l.binding, l.consumed = true, "", nil, nil
}

func (d *surfaceDelivery) hostHTTP(w http.ResponseWriter, r *http.Request) {
	w.Header().Set("Cache-Control", "no-store")
	if !d.allow() {
		w.WriteHeader(http.StatusServiceUnavailable)
		return
	}
	id, err := uuid()
	if err != nil {
		panic(err)
	}
	result, err := d.host(r, &id)
	if err == nil && r.Method == "DELETE" {
		w.WriteHeader(http.StatusNoContent)
		return
	}
	registryResponse(w, "Surface load", id, result, http.StatusOK, err)
}

func (d *surfaceDelivery) host(r *http.Request, id *string) (regObject, error) {
	ctx := r.Context()
	obj, err := presentationInput(r, id)
	if err != nil {
		return nil, err
	}
	if len(r.Header.Values("Range")) != 0 {
		return nil, groupInvalid()
	}
	token, err := bearer(r)
	if err != nil {
		return nil, err
	}
	c, err := d.auth.authenticate(ctx, token)
	if err != nil {
		return nil, err
	}
	if c.ClientType != "WEB" {
		return nil, fail(401, "AUTH_CLIENT_TYPE_MISMATCH", "A Web session is required.")
	}
	group := r.PathValue("conversationId")
	if !groupID.MatchString(group) || r.URL.RawPath != "" {
		return nil, groupInvalid()
	}
	if r.Method == "DELETE" {
		key := r.PathValue("loadId")
		if !fullMatch("[0-9a-f]{64}", key) {
			return nil, groupInvalid()
		}
		l := d.lock(key)
		if l == nil {
			return nil, nil
		}
		defer l.mu.Unlock()
		// An in-flight bind may have held the lock through a session replacement.
		if _, err = d.auth.authenticate(ctx, token); err != nil {
			return nil, err
		}
		b := l.binding
		if b == nil || b.group == group && b.actor.UserID == c.UserID && b.actor.SessionID == c.SessionID && b.actor.SessionEpoch == c.SessionEpoch {
			l.retire()
		}
		return nil, nil
	}
	b := &surfaceBinding{actor: c, group: group}
	key, err := b.parse(obj)
	if err != nil {
		return nil, err
	}
	l := d.lock(key)
	if l == nil {
		return nil, conversationDenied()
	}
	defer l.mu.Unlock()
	if l.proof == "" || l.binding != nil {
		return nil, conversationDenied()
	}
	if _, err = d.check(ctx, b, token, nil); err != nil {
		l.retire()
		return nil, err
	}
	if !time.Now().Before(l.until) {
		l.retire()
		return nil, conversationDenied()
	}
	l.binding = b
	l.consumed = make(map[surfaceFile]bool)
	return regObject{"requestId": b.request, "loadId": key}, nil
}

func (b *surfaceBinding) parse(obj regObject) (string, error) {
	schemas, err := registrySchemas()
	if err != nil {
		return "", err
	}
	key, _ := obj["loadId"].(string)
	b.request, _ = obj["requestId"].(string)
	b.renderer, _ = obj["rendererHash"].(string)
	number, _ := obj["revision"].(json.Number)
	b.revision, err = strconv.ParseUint(number.String(), 10, 53)
	p, _ := obj["presentation"].(regObject)
	b.plugin, _ = p["pluginId"].(string)
	b.version, _ = p["version"].(string)
	b.purpose, _ = p["purpose"].(string)
	b.hash, _ = p["packageHash"].(string)
	perms, _ := p["permissions"].([]any)
	if err != nil || len(obj) != 5 || !groupID.MatchString(b.request) || !schemas.valid("Digest", key) ||
		!schemas.valid("Digest", b.renderer) || len(p) != 5 || !groupID.MatchString(b.plugin) ||
		!schemas.valid("Version", b.version) || !schemas.valid("Purpose", b.purpose) ||
		!schemas.valid("Digest", b.hash) || len(perms) != 1 || perms[0] != "ui.conversation_surface" {
		return "", groupInvalid()
	}
	return key, nil
}

// Bind checks the authenticated request again under lock. Subresources carry
// only an independent proof, never an account token. Keep all authorizing rows
// locked through validation of the signed bytes, checking expiry after waits.
func (d *surfaceDelivery) check(ctx context.Context, b *surfaceBinding, token string, file *surfaceFile) (_ []byte, err error) {
	s := d.auth
	tx, err := s.db.Begin(ctx)
	if err != nil {
		return nil, err
	}
	defer groupRollback(ctx, tx, &err)
	c := b.actor
	var expiry time.Time
	if token != "" {
		if err = s.groupSession(ctx, tx, token, c); err != nil {
			return nil, err
		}
	} else {
		err = tx.QueryRow(ctx, `SELECT expires_at FROM sessions WHERE user_id=$1 AND client_type='WEB'
			AND session_id=$2 AND session_epoch=$3 AND status='ACTIVE' FOR SHARE`, c.UserID, c.SessionID, c.SessionEpoch).Scan(&expiry)
		if errors.Is(err, pgx.ErrNoRows) {
			return nil, conversationDenied()
		}
		if err != nil {
			return nil, err
		}
		if !s.now().Before(expiry) || s.now().Unix() >= c.ExpiresAt {
			return nil, conversationDenied()
		}
	}
	var manifest regObject
	var key []byte
	err = tx.QueryRow(ctx, `SELECT a.manifest,a.signer_key FROM conversations c
		JOIN group_presentations p USING(conversation_id)
		JOIN plugin_artifacts a ON (a.plugin_id,a.version)=(p.plugin_id,p.version)
		WHERE c.conversation_id=$1 AND c.kind='GROUP' AND p.revision=$2
		AND p.plugin_id=$3 AND p.version=$4 AND p.purpose=$5 AND a.renderer_hash=$6
		AND a.execution_type='CUSTOM_UI' AND a.manifest->'platforms' ? 'WEB'
		FOR SHARE OF c,p`, b.group, b.revision, b.plugin, b.version, b.purpose, b.renderer).Scan(&manifest, &key)
	if errors.Is(err, pgx.ErrNoRows) {
		return nil, conversationDenied()
	}
	if err != nil {
		return nil, err
	}
	a, err := readInstanceAccess(ctx, tx, c.UserID, b.group, b.plugin, b.version, "2", "2.1", true)
	if err != nil {
		return nil, err
	}
	if a == nil || a.hash != b.hash || a.purpose != b.purpose || !a.permitsSlot("conversation_surface") {
		return nil, conversationDenied()
	}
	pkg, err := b.verifiedPackage(manifest, key)
	if err != nil {
		return nil, err
	}
	var data []byte
	if file != nil {
		data, err = file.read(pkg)
		if err != nil {
			return nil, err
		}
	}
	if token != "" {
		if _, err = s.syncAuthenticate(ctx, tx, token); err != nil {
			return nil, err
		}
	} else if !s.now().Before(expiry) || s.now().Unix() >= c.ExpiresAt {
		return nil, conversationDenied()
	}
	return data, tx.Commit(ctx)
}

func (b *surfaceBinding) verifiedPackage(manifest regObject, key []byte) (regObject, error) {
	raw, err := registryRead(b.hash)
	if err != nil {
		return nil, err
	}
	decoded, err := registryJSON(raw)
	if err != nil {
		return nil, fmt.Errorf("stored renderer JSON: %w", err)
	}
	schemas, err := registrySchemas()
	if err != nil {
		return nil, err
	}
	req := regObject{"requestId": b.request, "packageHash": b.hash, "package": decoded}
	if !schemas.validIn("2.1/", "Register", req) {
		return nil, regDamaged()
	}
	v, err := verifyRegistry(req, schemas)
	if err != nil {
		return nil, fmt.Errorf("stored renderer verification: %w", err)
	}
	if v.plugin != b.plugin || v.version != b.version || v.kind != "CUSTOM_UI" || v.renderer != b.renderer ||
		!bytes.Equal(v.key, key) || !bytes.Equal(regCanonical(manifest), regCanonical(v.m)) {
		return nil, regDamaged()
	}
	return decoded.(regObject), nil
}

func (f surfaceFile) read(pkg regObject) ([]byte, error) {
	for i, item := range pkg["files"].([]any) {
		row := item.(regObject)
		if row["sha256"] != f.digest {
			continue
		}
		path := row["path"].(string)
		if f.dest == "script" && path == "ui/render.bundle.js" ||
			f.dest == "style" && path == "ui/render.css" ||
			f.dest == "image" && strings.HasPrefix(path, "ui/assets/") && strings.HasSuffix(path, ".bmp") {
			payload := pkg["payloads"].([]any)[i].(regObject)
			raw, ok := regBase64(payload["base64"])
			if !ok || digest(raw) != f.digest {
				return nil, regDamaged()
			}
			return raw, nil
		}
	}
	// A valid proof for an unlisted file or destination grants no bytes.
	return nil, nil
}

func renderRandom() (string, error) {
	var data [32]byte
	if _, err := rand.Read(data[:]); err != nil {
		return "", err
	}
	return hex.EncodeToString(data[:]), nil
}

var errSurfaceFull = errors.New("surface load capacity exhausted")

func (d *surfaceDelivery) rendererHTTP(w http.ResponseWriter, r *http.Request) {
	w.Header().Set("Cache-Control", "no-store")
	if !d.allow() {
		w.WriteHeader(http.StatusServiceUnavailable)
		return
	}
	body, media, err := d.render(r, w.Header())
	if err != nil {
		if e, ok := err.(apiError); ok && e.Code == "AUTHORIZATION_DENIED" {
			w.WriteHeader(http.StatusForbidden)
		} else if err == errSurfaceFull {
			w.WriteHeader(http.StatusServiceUnavailable)
		} else {
			log.Printf("Surface file delivery failed: %v", err)
			w.WriteHeader(http.StatusInternalServerError)
		}
		return
	}
	w.Header().Set("X-Content-Type-Options", "nosniff")
	w.Header().Set("Referrer-Policy", "no-referrer")
	w.Header().Set("Content-Type", media)
	n, err := w.Write(body)
	if err != nil {
		panic(err)
	}
	if n != len(body) {
		panic(io.ErrShortWrite)
	}
}

func (d *surfaceDelivery) render(r *http.Request, h http.Header) ([]byte, string, error) {
	site := r.Header.Values("X-IM-Render-Site")
	mode, dest := r.Header.Values("Sec-Fetch-Mode"), r.Header.Values("Sec-Fetch-Dest")
	cookies := r.Header.Values("Cookie")
	path := r.URL.Path
	if len(site) != 1 || site[0] != "1" || r.Method != "GET" || r.RequestURI != path ||
		len(mode) != 1 || len(dest) != 1 || len(r.Header.Values("Authorization")) != 0 ||
		len(r.Header.Values("Range")) != 0 || r.ContentLength != 0 || len(r.TransferEncoding) != 0 {
		return nil, "", conversationDenied()
	}
	if path == "/frame" {
		if dest[0] != "iframe" || mode[0] != "navigate" || len(cookies) != 0 {
			return nil, "", conversationDenied()
		}
		return d.frame(h)
	}
	if mode[0] != "no-cors" {
		return nil, "", conversationDenied()
	}
	if fullMatch("/boot/[0-9a-f]{64}[.]js", path) && dest[0] == "script" && len(cookies) == 0 {
		return d.boot(path[len("/boot/"):len(path)-3], h)
	}
	if !fullMatch("/r/[0-9a-f]{64}/[0-9a-f]{64}", path) || len(cookies) != 1 {
		return nil, "", conversationDenied()
	}
	media := map[string]string{"script": "text/javascript", "style": "text/css", "image": "image/bmp"}[dest[0]]
	if media == "" {
		return nil, "", conversationDenied()
	}
	id, hash, _ := strings.Cut(path[len("/r/"):], "/")
	l := d.lock(id)
	if l == nil {
		return nil, "", conversationDenied()
	}
	defer l.mu.Unlock()
	if l.binding == nil || subtle.ConstantTimeCompare([]byte(cookies[0]), []byte("__Secure-im-render="+l.proof)) != 1 {
		return nil, "", conversationDenied()
	}
	file := surfaceFile{hash, dest[0]}
	data, err := d.check(r.Context(), l.binding, "", &file)
	if err != nil {
		l.retire()
		return nil, "", err
	}
	if data == nil || l.consumed[file] || !time.Now().Before(l.until) {
		return nil, "", conversationDenied()
	}
	l.consumed[file] = true
	return data, media, nil
}

func (d *surfaceDelivery) frame(h http.Header) ([]byte, string, error) {
	parent, set := os.LookupEnv("IM_RENDER_PARENT")
	if !set {
		parent = "https://localhost:8443"
	}
	if parent != "https://localhost" {
		port, ok := strings.CutPrefix(parent, "https://localhost:")
		n, err := strconv.ParseUint(port, 10, 16)
		if !ok || err != nil || n == 0 || n == 443 || strconv.FormatUint(n, 10) != port {
			return nil, "", errors.New("invalid IM_RENDER_PARENT")
		}
	}
	id, err := renderRandom()
	if err != nil {
		return nil, "", err
	}
	if !d.issue(id) {
		return nil, "", errSurfaceFull
	}
	h.Add("Content-Security-Policy", "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; connect-src 'none'; base-uri 'none'; form-action 'none'")
	h.Add("Content-Security-Policy", "worker-src 'none'; frame-src 'none'; object-src 'none'; frame-ancestors "+parent)
	body := `<!doctype html><meta charset="utf-8"><main id="view"></main><script src="/boot/` + id + `.js" data-parent="` + parent + `"></script>`
	return []byte(body), "text/html", nil
}

func (d *surfaceDelivery) boot(id string, h http.Header) ([]byte, string, error) {
	l := d.lock(id)
	if l == nil {
		return nil, "", conversationDenied()
	}
	defer l.mu.Unlock()
	if l.proof != "" {
		return nil, "", conversationDenied()
	}
	raw, err := os.ReadFile("/run/im-render/boot.js")
	if err != nil {
		return nil, "", err
	}
	if len(bytes.TrimSpace(raw)) == 0 || !utf8.Valid(raw) {
		return nil, "", errors.New("invalid trusted bootstrap")
	}
	proof, err := renderRandom()
	if err != nil {
		return nil, "", err
	}
	if !time.Now().Before(l.until) {
		return nil, "", conversationDenied()
	}
	l.proof = proof
	h.Set("Set-Cookie", "__Secure-im-render="+proof+"; Secure; HttpOnly; SameSite=None; Partitioned; Path=/r/"+id+"/")
	return raw, "text/javascript", nil
}
