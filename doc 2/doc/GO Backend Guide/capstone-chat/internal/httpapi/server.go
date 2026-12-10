package httpapi

import (
	"context"
	"log/slog"
	"net/http"
	"sync"
	"sync/atomic"
	"time"

	"github.com/prometheus/client_golang/prometheus/promhttp"

	"example.com/chat/internal/auth"
	"example.com/chat/internal/hub"
	"example.com/chat/internal/store"
)

type Server struct {
	store   *store.Store
	tokens  *auth.Tokens
	hub     *hub.Hub
	log     *slog.Logger
	origins []string

	ready        atomic.Bool
	sockets      sync.WaitGroup
	socketsCtx   context.Context
	closeSockets context.CancelFunc
}

func New(st *store.Store, tokens *auth.Tokens, h *hub.Hub, log *slog.Logger, origins []string) *Server {
	s := &Server{store: st, tokens: tokens, hub: h, log: log, origins: origins}
	s.socketsCtx, s.closeSockets = context.WithCancel(context.Background())
	s.ready.Store(true)
	return s
}

func (s *Server) Routes() http.Handler {
	mux := http.NewServeMux()

	mux.HandleFunc("POST /api/register", s.register)
	mux.HandleFunc("POST /api/login", s.login)
	mux.Handle("GET /api/rooms", s.requireAuth(s.listRooms))
	mux.Handle("POST /api/rooms", s.requireAuth(s.createRoom))
	mux.Handle("GET /api/rooms/{id}/messages", s.requireAuth(s.history))

	// Browsers can't set headers on WebSocket requests, so the token comes in the query string.
	mux.HandleFunc("GET /ws/rooms/{id}", s.chatSocket)

	mux.HandleFunc("GET /healthz", func(w http.ResponseWriter, r *http.Request) { w.WriteHeader(http.StatusOK) })
	mux.HandleFunc("GET /readyz", s.readyz)
	mux.Handle("GET /metrics", promhttp.Handler())

	return s.recoverPanics(s.observe(mux))
}

func (s *Server) readyz(w http.ResponseWriter, r *http.Request) {
	ctx, cancel := context.WithTimeout(r.Context(), time.Second)
	defer cancel()
	if !s.ready.Load() || s.store.Ping(ctx) != nil {
		http.Error(w, "not ready", http.StatusServiceUnavailable)
		return
	}
	w.WriteHeader(http.StatusOK)
}

// SetReady(false) makes /readyz fail so the load balancer stops sending new traffic.
func (s *Server) SetReady(ok bool) { s.ready.Store(ok) }

// CloseSockets asks every WebSocket client to reconnect (they'll reach another instance)
// and waits for the handlers to finish. Call it after http.Server.Shutdown.
func (s *Server) CloseSockets(ctx context.Context) error {
	s.closeSockets()
	done := make(chan struct{})
	go func() {
		s.sockets.Wait()
		close(done)
	}()
	select {
	case <-done:
		return nil
	case <-ctx.Done():
		return ctx.Err()
	}
}
