package gateway

import (
	"crypto/sha1"
	"encoding/base64"
	"encoding/json"
	"github.com/jackc/pgx/v5/pgxpool"
	"github.com/nats-io/nats.go"
	"im-platform/backend/go/shared"
	"log"
	"net/http"
	"net/http/httputil"
	"net/url"
	"strings"
	"time"
)

func NewHandler(db *pgxpool.Pool, key []byte, nc *nats.Conn, coreURL string) (http.Handler, error) {
	h := newHub(&validator{db: db, codec: &shared.Codec{Key: key, Now: time.Now}, now: time.Now})
	h.coreURL = coreURL
	if nc != nil {
		if _, err := nc.Subscribe("session.revoked", func(m *nats.Msg) {
			var v struct {
				SessionID string `json:"sessionId"`
				Reason    string `json:"reason"`
			}
			if json.Unmarshal(m.Data, &v) == nil {
				h.revoke(v.SessionID, v.Reason)
			}
		}); err != nil {
			return nil, err
		}
		if _, err := nc.Subscribe("message.created.*", func(m *nats.Msg) { h.fanout(strings.TrimPrefix(m.Subject, "message.created."), m.Data) }); err != nil {
			return nil, err
		}
		if err := nc.Flush(); err != nil {
			return nil, err
		}
	}
	m := shared.InfraMux("gateway")
	m.HandleFunc("/__infra/ws", func(w http.ResponseWriter, r *http.Request) {
		if !strings.EqualFold(r.Header.Get("Upgrade"), "websocket") || r.Header.Get("Sec-WebSocket-Key") == "" {
			http.NotFound(w, r)
			return
		}
		sum := sha1.Sum([]byte(r.Header.Get("Sec-WebSocket-Key") + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11"))
		w.Header().Set("Upgrade", "websocket")
		w.Header().Set("Connection", "Upgrade")
		w.Header().Set("Sec-WebSocket-Accept", base64.StdEncoding.EncodeToString(sum[:]))
		w.WriteHeader(101)
	})

	m.HandleFunc("GET /v1/ws", h.serve)
	u, err := url.Parse(coreURL)
	if err != nil {
		return nil, err
	}
	m.Handle("/v1/", httputil.NewSingleHostReverseProxy(u))
	// Keep the standard proxy error and empty 502 on Core transport failure.
	// These routes require no-store even when Core cannot supply headers.
	delivery := httputil.NewSingleHostReverseProxy(u)
	delivery.ErrorHandler = func(w http.ResponseWriter, _ *http.Request, err error) {
		log.Printf("http: proxy error: %v", err)
		w.Header().Set("Cache-Control", "no-store")
		w.WriteHeader(http.StatusBadGateway)
	}
	m.Handle("/v1/conversations/{conversationId}/messages/{messageId}/plugin-history", delivery)
	m.Handle("/v1/groups/{conversationId}/plugin-operations", delivery)
	m.Handle("/v1/groups/{conversationId}/plugin-operations/{operationId}", delivery)
	m.Handle("/v1/groups/{conversationId}/plugins/{pluginId}", delivery)
	m.Handle("/v1/groups/{conversationId}/presentation/loads", delivery)
	m.Handle("/v1/groups/{conversationId}/messages/{messageId}/poll", delivery)
	m.Handle("/v1/groups/{conversationId}/messages/{messageId}/poll/loads", delivery)
	m.Handle("/v1/groups/{conversationId}/presentation/loads/{loadId}", delivery)
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		site := r.Header.Values("X-IM-Render-Site")
		path := r.URL.Path
		render := path == "/frame" || strings.HasPrefix(path, "/boot/") || strings.HasPrefix(path, "/r/")
		if !render && len(site) == 0 {
			m.ServeHTTP(w, r)
			return
		}
		// Only the trusted TLS listener marks requests for the isolated Core entry.
		if !render || len(site) != 1 || site[0] != "1" || r.RequestURI != path {
			w.Header().Set("Cache-Control", "no-store")
			w.WriteHeader(http.StatusForbidden)
			return
		}
		delivery.ServeHTTP(w, r)
	}), nil
}
