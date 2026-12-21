package core

import (
	"context"
	"encoding/json"
	"errors"
	"io"
	"mime"
	"net/http"
	"net/url"
	"slices"
	"strconv"
	"strings"

	"github.com/jackc/pgx/v5"
)

type presentationUpdate struct {
	expected        int64
	plugin, version *string
}

func presentationConflict() error {
	return fail(409, "PRESENTATION_CONFLICT", "Presentation revision or request conflicts.")
}

func (s *authService) presentationHTTP(w http.ResponseWriter, r *http.Request) {
	w.Header().Set("Cache-Control", "no-store")
	id, err := uuid()
	if err != nil {
		panic(err)
	}
	result, err := s.presentationRequest(r, &id)
	registryResponse(w, "Group presentation", id, result, 200, err)
}

func presentationInput(r *http.Request, id *string) (regObject, error) {
	var obj regObject
	switch r.Method {
	case "GET", "DELETE":
		q, err := url.ParseQuery(r.URL.RawQuery)
		values := q["requestId"]
		if len(values) == 1 && groupID.MatchString(values[0]) {
			*id = values[0]
		}
		if err != nil || len(q) != 1 || len(values) != 1 || !groupID.MatchString(values[0]) || strings.Contains(r.URL.RawQuery, "&") {
			return nil, groupInvalid()
		}
		body, err := io.ReadAll(io.LimitReader(r.Body, 1))
		if err != nil {
			return nil, err
		}
		if len(body) != 0 {
			return nil, groupInvalid()
		}
	case "PUT", "POST":
		limit := 16384
		if r.PathValue("messageId") != "" {
			limit = 4096
		}
		body, err := io.ReadAll(io.LimitReader(r.Body, int64(limit+1)))
		if err != nil {
			return nil, err
		}
		decoded, err := registryJSON(body)
		if err != nil {
			return nil, err
		}
		obj, _ = decoded.(regObject)
		if supplied, ok := obj["requestId"].(string); ok && groupID.MatchString(supplied) {
			*id = supplied
		}
		media, _, err := mime.ParseMediaType(r.Header.Get("Content-Type"))
		if err != nil || media != "application/json" || len(r.Header.Values("Content-Type")) != 1 ||
			len(body) > limit || r.URL.RawQuery != "" || r.URL.ForceQuery {
			return nil, groupInvalid()
		}
	default:
		return nil, groupInvalid()
	}
	if len(r.Header.Values("Cookie")) != 0 || len(r.Header.Values("Authorization")) > 1 {
		return nil, groupInvalid()
	}
	return obj, nil
}

func (s *authService) presentationRequest(r *http.Request, id *string) (any, error) {
	ctx := r.Context()
	obj, err := presentationInput(r, id)
	if err != nil {
		return nil, err
	}
	token, err := bearer(r)
	if err != nil {
		return nil, err
	}
	c, err := s.authenticate(ctx, token)
	if err != nil {
		return nil, err
	}
	conversation := r.PathValue("conversationId")
	if !groupID.MatchString(conversation) {
		return nil, groupInvalid()
	}
	if r.Method == "GET" {
		return s.presentationSnapshot(ctx, token, c, conversation, *id)
	}
	input, err := parsePresentationUpdate(obj)
	if err != nil {
		return nil, err
	}
	for {
		revision, err := s.updatePresentation(ctx, token, c, conversation, *id, input)
		if err == errPresentationMembersChanged {
			// No writes occurred. Reacquire the expanded user set in order.
			continue
		}
		if err != nil {
			return nil, err
		}
		return regObject{"requestId": *id, "conversationId": conversation, "revision": revision}, nil
	}
}

func parsePresentationUpdate(obj regObject) (presentationUpdate, error) {
	var input presentationUpdate
	id, _ := obj["requestId"].(string)
	selection, present := obj["selection"]
	number, _ := obj["expectedRevision"].(json.Number)
	revision, err := strconv.ParseUint(number.String(), 10, 53)
	if err != nil || len(obj) != 3 || !groupID.MatchString(id) || !present {
		return input, groupInvalid()
	}
	input.expected = int64(revision)
	if selection != nil {
		selected, _ := selection.(regObject)
		plugin, _ := selected["pluginId"].(string)
		version, _ := selected["version"].(string)
		if len(selected) != 2 || !groupID.MatchString(plugin) {
			return input, groupInvalid()
		}
		schemas, err := registrySchemas()
		if err != nil {
			return input, err
		}
		if !schemas.valid("Version", version) {
			return input, groupInvalid()
		}
		input.plugin, input.version = &plugin, &version
	}
	return input, nil
}

func (s *authService) presentationSnapshot(ctx context.Context, token string, c claims, conversation, id string) (_ any, err error) {
	tx, err := s.db.BeginTx(ctx, pgx.TxOptions{IsoLevel: pgx.RepeatableRead, AccessMode: pgx.ReadOnly})
	if err != nil {
		return nil, err
	}
	defer groupRollback(ctx, tx, &err)
	if _, err = s.syncAuthenticate(ctx, tx, token); err != nil {
		return nil, err
	}
	var revision int64
	var plugin, version, purpose *string
	err = tx.QueryRow(ctx, `SELECT COALESCE(p.revision,0),p.plugin_id,p.version,p.purpose
		FROM conversations c JOIN conversation_members m USING(conversation_id)
		LEFT JOIN group_presentations p USING(conversation_id)
		WHERE c.conversation_id=$1 AND c.kind='GROUP' AND m.user_id=$2 AND m.left_at IS NULL`,
		conversation, c.UserID).Scan(&revision, &plugin, &version, &purpose)
	if errors.Is(err, pgx.ErrNoRows) {
		return nil, regDenied()
	}
	if err != nil {
		return nil, err
	}
	result := regObject{"requestId": id, "conversationId": conversation, "revision": revision, "presentation": nil}
	if plugin != nil {
		a, err := readInstanceAccess(ctx, tx, c.UserID, conversation, *plugin, *version, false)
		if err != nil {
			return nil, err
		}
		if a != nil && a.purpose == *purpose && a.permitsSlot("conversation_surface") {
			result["presentation"] = regObject{"pluginId": *plugin, "version": *version, "purpose": *purpose,
				"packageHash": a.hash, "permissions": []string{"ui.conversation_surface"}}
		}
	}
	return result, tx.Commit(ctx)
}

var errPresentationMembersChanged = errors.New("new group member needs an earlier user lock")

func (s *authService) updatePresentation(ctx context.Context, token string, c claims, conversation, id string, input presentationUpdate) (_ int64, err error) {
	tx, err := s.db.Begin(ctx)
	if err != nil {
		return 0, err
	}
	defer groupRollback(ctx, tx, &err)
	locked, err := lockGroupUsers(ctx, tx, conversation, c.UserID)
	if err != nil {
		return 0, err
	}
	if err = s.groupSession(ctx, tx, token, c); err != nil {
		return 0, err
	}
	members, err := presentationRecipients(ctx, tx, conversation, c.UserID, locked)
	if err != nil {
		return 0, err
	}
	revision, err := applyPresentation(ctx, tx, conversation, c.UserID, id, input, members)
	if err != nil {
		return 0, err
	}
	if err = s.groupSession(ctx, tx, token, c); err != nil {
		return 0, err
	}
	return revision, tx.Commit(ctx)
}

func lockGroupUsers(ctx context.Context, tx pgx.Tx, conversation, actor string) ([]string, error) {
	// Match group mutation and UserSync serialization, including the actor.
	rows, err := tx.Query(ctx, `SELECT user_id FROM users WHERE user_id IN
		(SELECT user_id FROM conversation_members WHERE conversation_id=$1 AND left_at IS NULL UNION SELECT $2::uuid)
		ORDER BY user_id FOR NO KEY UPDATE`, conversation, actor)
	if err != nil {
		return nil, err
	}
	locked, err := pgx.CollectRows(rows, pgx.RowTo[string])
	if err != nil {
		return nil, err
	}
	return locked, nil
}

// The group row serializes the initial selection too. Its FK lock blocks new
// memberships. Lock existing rows including departures to prevent reactivation.
func presentationRecipients(ctx context.Context, tx pgx.Tx, conversation, actor string, locked []string) ([]string, error) {
	var owner bool
	err := tx.QueryRow(ctx, `SELECT true FROM conversations c JOIN conversation_members m USING(conversation_id)
		WHERE c.conversation_id=$1 AND c.kind='GROUP' AND m.user_id=$2 AND m.left_at IS NULL AND m.role='OWNER'
		FOR SHARE OF m FOR UPDATE OF c`, conversation, actor).Scan(&owner)
	if errors.Is(err, pgx.ErrNoRows) {
		return nil, regDenied()
	}
	if err != nil {
		return nil, err
	}
	return lockedGroupRecipients(ctx, tx, conversation, locked)
}

func lockedGroupRecipients(ctx context.Context, tx pgx.Tx, conversation string, locked []string) ([]string, error) {
	rows, err := tx.Query(ctx, `SELECT user_id,left_at IS NULL FROM conversation_members
		WHERE conversation_id=$1 ORDER BY user_id FOR SHARE`, conversation)
	if err != nil {
		return nil, err
	}
	defer rows.Close()
	var members []string
	for rows.Next() {
		var user string
		var active bool
		if err = rows.Scan(&user, &active); err != nil {
			return nil, err
		}
		if active {
			if _, found := slices.BinarySearch(locked, user); !found {
				return nil, errPresentationMembersChanged
			}
			members = append(members, user)
		}
	}
	return members, rows.Err()
}

func applyPresentation(ctx context.Context, tx pgx.Tx, conversation, actor, id string, input presentationUpdate, members []string) (int64, error) {
	// Receipts bind only parsed client input. An authorized replay does not
	// disclose or reauthorize use of a previously selected package.
	var revision int64
	var matches bool
	err := tx.QueryRow(ctx, `SELECT revision,expected_revision=$4 AND plugin_id IS NOT DISTINCT FROM $5
		AND version IS NOT DISTINCT FROM $6 FROM group_presentation_receipts
		WHERE actor_id=$1 AND conversation_id=$2 AND request_id=$3`,
		actor, conversation, id, input.expected, input.plugin, input.version).Scan(&revision, &matches)
	if err == nil {
		if !matches {
			return 0, presentationConflict()
		}
		return revision, nil
	}
	if !errors.Is(err, pgx.ErrNoRows) {
		return 0, err
	}

	var plugin, version, purpose *string
	err = tx.QueryRow(ctx, `SELECT revision,plugin_id,version,purpose FROM group_presentations
		WHERE conversation_id=$1 FOR UPDATE`, conversation).Scan(&revision, &plugin, &version, &purpose)
	if err != nil && !errors.Is(err, pgx.ErrNoRows) {
		return 0, err
	}
	if revision != input.expected {
		return 0, presentationConflict()
	}
	var pin *string
	if input.plugin != nil {
		a, err := readInstanceAccess(ctx, tx, actor, conversation, *input.plugin, *input.version, true)
		if err != nil {
			return 0, err
		}
		if a == nil || !a.permitsSlot("conversation_surface") {
			return 0, regDenied()
		}
		pin = &a.purpose
	}
	// The migration makes plugin, version and purpose jointly nullable.
	changed := (plugin == nil) != (input.plugin == nil) ||
		(plugin != nil && (*plugin != *input.plugin || *version != *input.version || *purpose != *pin))
	if changed {
		if revision == 9007199254740991 {
			return 0, errors.New("group presentation revision exhausted")
		}
		revision++
		_, err = tx.Exec(ctx, `INSERT INTO group_presentations(conversation_id,revision,plugin_id,version,purpose)
			VALUES($1,$2,$3,$4,$5) ON CONFLICT (conversation_id) DO UPDATE SET
			revision=excluded.revision,plugin_id=excluded.plugin_id,version=excluded.version,purpose=excluded.purpose`,
			conversation, revision, input.plugin, input.version, pin)
		if err != nil {
			return 0, err
		}
		for _, user := range members {
			if err = writeUserStateEvent(ctx, tx, user, "plugin.changed", conversation, true); err != nil {
				return 0, err
			}
		}
	}
	_, err = tx.Exec(ctx, `INSERT INTO group_presentation_receipts
		(actor_id,conversation_id,request_id,expected_revision,plugin_id,version,revision)
		VALUES($1,$2,$3,$4,$5,$6,$7)`, actor, conversation, id, input.expected, input.plugin, input.version, revision)
	return revision, err
}
