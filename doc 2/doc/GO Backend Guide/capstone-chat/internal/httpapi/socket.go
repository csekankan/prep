package httpapi

import (
	"context"
	"encoding/json"
	"net/http"
	"strconv"
	"strings"
	"time"
	"unicode/utf8"

	"github.com/coder/websocket"
	"github.com/coder/websocket/wsjson"

	"example.com/chat/internal/hub"
	"example.com/chat/internal/store"
)

const (
	maxMessageRunes = 1000
	writeTimeout    = 5 * time.Second
	pingInterval    = 30 * time.Second
)

// GET /ws/rooms/{id}?token=<jwt>
// Client sends:   {"body": "hello"}
// Server pushes:  the saved store.Message as JSON, to everyone in the room (on every instance).
func (s *Server) chatSocket(w http.ResponseWriter, r *http.Request) {
	s.sockets.Add(1)
	defer s.sockets.Done()

	claims, err := s.tokens.Parse(r.URL.Query().Get("token"))
	if err != nil {
		writeError(w, http.StatusUnauthorized, "invalid token")
		return
	}
	roomID, err := strconv.ParseInt(r.PathValue("id"), 10, 64)
	if err != nil {
		writeError(w, http.StatusBadRequest, "invalid room id")
		return
	}
	if ok, err := s.store.RoomExists(r.Context(), roomID); err != nil {
		s.internalError(w, err)
		return
	} else if !ok {
		writeError(w, http.StatusNotFound, "room not found")
		return
	}

	conn, err := websocket.Accept(w, r, &websocket.AcceptOptions{OriginPatterns: s.origins})
	if err != nil {
		return // Accept has already written an HTTP error response
	}
	defer conn.CloseNow()
	conn.SetReadLimit(8 << 10) // reject frames over 8 KB

	activeSockets.Inc()
	defer activeSockets.Dec()

	// On server shutdown, ask the client to reconnect (it will land on another instance).
	stop := context.AfterFunc(s.socketsCtx, func() {
		conn.Close(websocket.StatusGoingAway, "server restarting")
	})
	defer stop()

	client := hub.NewClient(claims.UserID, claims.Username, roomID)
	s.hub.Join(client)
	defer s.hub.Leave(client)

	ctx, cancel := context.WithCancel(r.Context())
	defer cancel()
	go s.writeLoop(ctx, cancel, conn, client)

	log := s.log.With("user", claims.Username, "room", roomID)
	log.Info("joined")
	defer log.Info("left")

	for {
		var in struct {
			Body string `json:"body"`
		}
		if err := wsjson.Read(ctx, conn, &in); err != nil {
			return // client left, connection broke, or invalid JSON
		}
		body := strings.TrimSpace(in.Body)
		if body == "" || utf8.RuneCountInString(body) > maxMessageRunes {
			continue
		}

		msg := store.Message{RoomID: roomID, UserID: claims.UserID, Username: claims.Username, Body: body}
		if err := s.store.SaveMessage(ctx, &msg); err != nil { // persist first: history is the source of truth
			log.Error("save message", "err", err)
			conn.Close(websocket.StatusInternalError, "storage error")
			return
		}
		messagesTotal.Inc()

		data, _ := json.Marshal(msg)
		if err := s.hub.Publish(ctx, roomID, data); err != nil {
			log.Error("publish", "err", err) // saved anyway; clients see it in history
		}
	}
}

// writeLoop is the only goroutine that writes to conn.
func (s *Server) writeLoop(ctx context.Context, cancel context.CancelFunc, conn *websocket.Conn, c *hub.Client) {
	defer cancel() // if writing fails, stop the read loop too

	ping := time.NewTicker(pingInterval)
	defer ping.Stop()

	for {
		select {
		case <-ctx.Done():
			return
		case data, ok := <-c.Outbox():
			if !ok { // the hub removed us because we fell too far behind
				conn.Close(websocket.StatusPolicyViolation, "too slow, please reconnect")
				return
			}
			wctx, wcancel := context.WithTimeout(ctx, writeTimeout)
			err := conn.Write(wctx, websocket.MessageText, data)
			wcancel()
			if err != nil {
				return
			}
		case <-ping.C: // detects dead connections that never said goodbye
			pctx, pcancel := context.WithTimeout(ctx, 2*writeTimeout)
			err := conn.Ping(pctx)
			pcancel()
			if err != nil {
				return
			}
		}
	}
}
