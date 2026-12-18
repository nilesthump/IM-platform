package core

import (
	"context"
	"github.com/jackc/pgx/v5/pgxpool"
	"im-platform/backend/go/shared"
	"net/http"
	"time"
)

func NewHandler(db *pgxpool.Pool, key []byte) http.Handler {
	return coreHandler(nil, db, key)
}

func NewRuntimeHandler(ctx context.Context, db *pgxpool.Pool, key []byte) http.Handler {
	return coreHandler(ctx, db, key)
}

func coreHandler(ctx context.Context, db *pgxpool.Pool, key []byte) http.Handler {
	s := &authService{db: db, codec: &shared.Codec{Key: key, Now: time.Now}, now: time.Now}
	m := shared.InfraMux("core")
	m.Handle("/v1/", s.handler())
	m.HandleFunc("POST /v1/registry/artifacts", s.registryHTTP)
	m.HandleFunc("GET /v1/conversations/{conversation}/registry/{plugin}/{version}", s.registryHTTP)
	m.HandleFunc("POST /v1/groups", s.mutateGroup)
	m.HandleFunc("GET /v1/groups/{conversationId}/presentation", s.presentationHTTP)
	m.HandleFunc("PUT /v1/groups/{conversationId}/presentation", s.presentationHTTP)
	m.HandleFunc("POST /v1/groups/{conversationId}/members", s.mutateGroup)
	m.HandleFunc("GET /v1/conversations", s.listConversations)
	m.HandleFunc("GET /v1/conversations/{conversationId}/messages/{messageId}/plugin-history", s.pluginHistoryHTTP)
	m.HandleFunc("POST /__core/message", s.sendMessage)
	m.HandleFunc("POST /__core/history", s.conversationHistory)
	if ctx != nil {
		d := newWasmDispatcher(s)
		m.HandleFunc("POST /__wasm/claim", d.endpoint)
		m.HandleFunc("POST /__wasm/call", d.endpoint)
		go d.loop(ctx)
	}
	return m
}
