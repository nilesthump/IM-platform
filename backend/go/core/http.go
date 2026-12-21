package core

import (
	"context"
	"github.com/jackc/pgx/v5/pgxpool"
	"im-platform/backend/go/shared"
	"net/http"
	"sync"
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
	render := &surfaceDelivery{auth: s, loads: make(map[string]*surfaceLoad)}
	m.HandleFunc("POST /v1/groups/{conversationId}/presentation/loads", render.hostHTTP)
	m.HandleFunc("POST /v1/groups/{conversationId}/messages/{messageId}/poll/loads", render.hostHTTP)
	m.HandleFunc("GET /v1/groups/{conversationId}/messages/{messageId}/poll", s.pollHTTP)
	m.HandleFunc("POST /v1/groups/{conversationId}/messages/{messageId}/poll", s.pollHTTP)
	m.HandleFunc("DELETE /v1/groups/{conversationId}/presentation/loads/{loadId}", render.hostHTTP)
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
	d := newWasmDispatcher(s)
	m.HandleFunc("POST /v1/groups/{conversationId}/plugin-operations", d.lifecycleHTTP)
	m.HandleFunc("GET /v1/groups/{conversationId}/plugin-operations/{operationId}", d.lifecycleHTTP)
	m.HandleFunc("GET /v1/groups/{conversationId}/plugins/{pluginId}", d.lifecycleHTTP)
	var recoverOnce sync.Once
	if ctx != nil {
		if err := d.interrupted(ctx); err != nil {
			panic(err)
		}
		m.HandleFunc("POST /__wasm/claim", d.endpoint)
		m.HandleFunc("POST /__wasm/call", d.endpoint)
		go d.loop(ctx)
	}
	// Dispatch the separate site before ServeMux can clean a path or redirect.
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		if len(r.Header.Values("X-IM-Render-Site")) != 0 {
			render.rendererHTTP(w, r)
			return
		}
		if ctx != nil {
			recoverOnce.Do(func() { go d.recoverOnStart(ctx) })
		}
		m.ServeHTTP(w, r)
	})
}
