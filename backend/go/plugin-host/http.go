package pluginhost

import (
	"im-platform/backend/go/shared"
	"net/http"
)

func NewHandler() http.Handler {
	m := shared.InfraMux("plugin-host")
	m.HandleFunc("POST /__wasm/run", newWorkerHost().run)
	return m
}
