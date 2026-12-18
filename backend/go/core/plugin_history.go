package core

import (
	"context"
	"errors"
	"io"
	"net/http"
	"net/url"
	"strings"
	"unicode/utf8"

	"github.com/jackc/pgx/v5"
)

// Keep corrupt references visible to validation. A missing artifact must not
// turn a PLUGIN into a missing message, even on a legacy Sync page.
const historySelect = `SELECT m.conversation_id,m.seq,m.server_message_id,m.sender_id,m.request_id,m.created_at,
	m.kind,CASE m.kind WHEN 'TEXT' THEN m.text_body WHEN 'PLUGIN' THEN m.fallback_text END,
	m.plugin_id,m.plugin_version,a.renderer_hash
	FROM messages m LEFT JOIN plugin_artifacts a ON (a.plugin_id,a.version)=(m.plugin_id,m.plugin_version)
	WHERE m.conversation_id=$1`

func scanHistory(row pgx.Row, m *storedMessage) (regObject, error) {
	var kind string
	var plugin, version, renderer *string
	if err := row.Scan(&m.ConversationID, &m.Seq, &m.MessageID, &m.SenderID, &m.RequestID, &m.CreatedAt,
		&kind, &m.Content.Text, &plugin, &version, &renderer); err != nil {
		return nil, err
	}
	if m.Content.Text == "" || utf8.RuneCountInString(m.Content.Text) > 4096 {
		return nil, errors.New("invalid committed message text")
	}
	m.Content.Kind = "TEXT"
	if kind == "TEXT" {
		return nil, nil
	}
	if kind != "PLUGIN" || plugin == nil || *plugin == "" || version == nil || *version == "" || renderer == nil || *renderer == "" {
		return nil, errors.New("invalid committed plugin reference")
	}
	return regObject{"pluginId": *plugin, "pluginVersion": *version, "rendererRef": *renderer, "fallbackText": m.Content.Text}, nil
}

func conversationDenied() error {
	return fail(403, "AUTHORIZATION_DENIED", "Conversation access is denied.")
}

// Session and membership remain locked until the page or detail read commits.
// Refresh expiry after each blocking lock, including before a denial.
func (s *authService) authorizeHistory(ctx context.Context, tx pgx.Tx, token string, c claims, conversation string) error {
	var locked string
	err := tx.QueryRow(ctx, `SELECT session_id FROM sessions WHERE user_id=$1 AND client_type=$2 FOR SHARE`, c.UserID, c.ClientType).Scan(&locked)
	if err != nil && !errors.Is(err, pgx.ErrNoRows) {
		return err
	}
	if _, err = s.syncAuthenticate(ctx, tx, token); err != nil {
		return err
	}
	err = tx.QueryRow(ctx, `SELECT user_id FROM conversation_members WHERE conversation_id=$1 AND user_id=$2 AND left_at IS NULL FOR SHARE`, conversation, c.UserID).Scan(&locked)
	if err != nil && !errors.Is(err, pgx.ErrNoRows) {
		return err
	}
	if _, authErr := s.syncAuthenticate(ctx, tx, token); authErr != nil {
		return authErr
	}
	if errors.Is(err, pgx.ErrNoRows) {
		return conversationDenied()
	}
	return nil
}

func (s *authService) pluginHistoryHTTP(w http.ResponseWriter, r *http.Request) {
	w.Header().Set("Cache-Control", "no-store")
	id, err := uuid()
	if err != nil {
		panic(err)
	}
	result, err := s.pluginHistory(r, &id)
	registryResponse(w, "Plugin history", id, result, 200, err)
}

func (s *authService) pluginHistory(r *http.Request, id *string) (_ any, err error) {
	q, err := url.ParseQuery(r.URL.RawQuery)
	// Repeated fields still fail below. Only one valid UUID can correlate the error.
	var supplied string
	valid := 0
	for _, value := range q["requestId"] {
		if groupID.MatchString(value) {
			supplied = value
			valid++
		}
	}
	if valid == 1 {
		*id = supplied
	}
	conversation, message := r.PathValue("conversationId"), r.PathValue("messageId")
	body, readErr := io.ReadAll(io.LimitReader(r.Body, 1))
	if readErr != nil {
		return nil, readErr
	}
	if r.Method != http.MethodGet || err != nil || valid != 1 || strings.Contains(r.URL.RawQuery, "&") ||
		!groupID.MatchString(conversation) || !groupID.MatchString(message) || len(body) != 0 || len(r.Header.Values("Authorization")) > 1 {
		return nil, fail(400, "VALIDATION_FAILED", "History request is invalid.")
	}
	token, err := bearer(r)
	if err != nil {
		return nil, err
	}
	ctx := r.Context()
	c, err := s.authenticate(ctx, token)
	if err != nil {
		return nil, err
	}
	tx, err := s.db.Begin(ctx)
	if err != nil {
		return nil, err
	}
	defer groupRollback(ctx, tx, &err)
	if err = s.authorizeHistory(ctx, tx, token, c, conversation); err != nil {
		return nil, err
	}
	var m storedMessage
	plugin, err := scanHistory(tx.QueryRow(ctx, historySelect+` AND m.server_message_id=$2`, conversation, message), &m)
	if err != nil && !errors.Is(err, pgx.ErrNoRows) {
		return nil, err
	}
	if _, authErr := s.syncAuthenticate(ctx, tx, token); authErr != nil {
		return nil, authErr
	}
	if errors.Is(err, pgx.ErrNoRows) {
		return nil, conversationDenied()
	}
	if err = tx.Commit(ctx); err != nil {
		return nil, err
	}
	return regObject{"requestId": *id, "conversationId": conversation, "messageId": message, "seq": m.Seq, "plugin": plugin}, nil
}
