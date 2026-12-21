package core

import (
	"context"
	"log"
	"net/http"

	"github.com/jackc/pgx/v5"
)

func (s *authService) pollHTTP(w http.ResponseWriter, r *http.Request) {
	w.Header().Set("Cache-Control", "no-store")
	id, err := uuid()
	if err != nil {
		panic(err)
	}
	result, err := s.pollRequest(r, &id)
	if e, ok := err.(unconfirmedCommit); ok {
		log.Printf("Poll vote %s commit unconfirmed: %v", id, e)
		err = fail(503, "POLL_UNCONFIRMED", "Retry the original vote.")
	}
	registryResponse(w, "Group poll", id, result, 200, err)
}

func (s *authService) pollRequest(r *http.Request, id *string) (_ regObject, err error) {
	obj, err := presentationInput(r, id)
	if err != nil {
		return nil, err
	}
	group, message := r.PathValue("conversationId"), r.PathValue("messageId")
	if !groupID.MatchString(group) || !groupID.MatchString(message) || r.URL.RawPath != "" || r.Method != "GET" && r.Method != "POST" {
		return nil, groupInvalid()
	}
	choice, ok := pollChoice(obj["choice"])
	vote := r.Method == "POST"
	if vote && (!ok || !wasmKeys(obj, "requestId", "choice") || !groupID.MatchString(wasmString(obj, "requestId"))) {
		return nil, groupInvalid()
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
	if vote {
		// The audit FK needs the actor even on denial. Match newSession's lock order.
		var actor string
		if err = tx.QueryRow(ctx, `SELECT user_id FROM users WHERE user_id=$1 FOR KEY SHARE`, c.UserID).Scan(&actor); err != nil {
			return nil, err
		}
	}
	if err = s.groupSession(ctx, tx, token, c); err != nil {
		return nil, err
	}
	p, decision := currentPoll(ctx, tx, c.UserID, group, message, vote)
	if decision == nil {
		_, decision = p.access.verifiedPackage(p.plugin, p.version, *id)
	}
	var result regObject
	if vote {
		outcome := "denied"
		if decision == nil {
			outcome, err = p.accept(ctx, tx, c.UserID, *id, choice)
			if err != nil {
				return nil, err
			}
			if outcome == "conflict" {
				decision = fail(409, "POLL_CONFLICT", "Vote conflicts with an earlier request.")
			} else {
				result = regObject{"requestId": *id, "conversationId": group, "messageId": message, "status": "ACCEPTED"}
			}
		} else if !lifecycleUnavailable(decision) {
			// Only definite authorization failures or verified damage are denials.
			return nil, decision
		}
		if _, err = tx.Exec(ctx, `INSERT INTO poll_vote_attempts(actor_id,conversation_id,message_id,request_id,outcome)
    VALUES($1,$2,$3,$4,$5)`, c.UserID, group, message, *id, outcome); err != nil {
			return nil, err
		}
	} else {
		if decision != nil {
			return nil, decision
		}
		result, err = p.projection(ctx, tx, c.UserID, *id)
		if err != nil {
			return nil, err
		}
	}
	if err = s.groupSession(ctx, tx, token, c); err != nil {
		return nil, err
	}
	if err = tx.Commit(ctx); err != nil {
		if vote && uncertainCommit(err) {
			return nil, unconfirmedCommit{err}
		}
		return nil, err
	}
	return result, decision
}

func (b *surfaceBinding) parsePollBind(key string, obj regObject, schemas regSchemas) (string, error) {
	revision, ok := lifeRevision(obj["revision"])
	b.plugin, b.version = wasmString(obj, "pluginId"), wasmString(obj, "version")
	b.purpose, b.hash = wasmString(obj, "purpose"), wasmString(obj, "packageHash")
	if !ok || revision < 1 || len(obj) != 8 || !groupID.MatchString(b.message) || !groupID.MatchString(b.request) ||
		!groupID.MatchString(b.plugin) || !schemas.valid("Version", b.version) || !schemas.valid("Purpose", b.purpose) ||
		!schemas.valid("Digest", key) || !schemas.valid("Digest", b.renderer) || !schemas.valid("Digest", b.hash) {
		return "", groupInvalid()
	}
	b.revision = uint64(revision)
	return key, nil
}

func (b *surfaceBinding) authorizePoll(ctx context.Context, tx pgx.Tx) (regObject, error) {
	p, err := currentPoll(ctx, tx, b.actor.UserID, b.group, b.message, false)
	if err != nil {
		return nil, err
	}
	if b.plugin != p.plugin || b.version != p.version || b.hash != p.access.hash || b.renderer != p.access.renderer ||
		b.purpose != p.access.purpose || b.revision != uint64(p.revision) || !p.access.webRenderer() {
		return nil, regDenied()
	}
	return p.access.verifiedPackage(p.plugin, p.version, b.request)
}
