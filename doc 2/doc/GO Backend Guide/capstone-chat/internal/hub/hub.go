package hub

import (
	"context"
	"sync"
	"sync/atomic"
)

// Broker carries messages to every server instance, including this one.
type Broker interface {
	Publish(ctx context.Context, roomID int64, data []byte) error
	// Subscribe calls deliver for every published message until ctx is cancelled.
	Subscribe(ctx context.Context, deliver func(roomID int64, data []byte)) error
}

const sendBuffer = 64

// Client is one WebSocket connection in one room.
type Client struct {
	UserID   int64
	Username string
	RoomID   int64
	send     chan []byte
}

func NewClient(userID int64, username string, roomID int64) *Client {
	return &Client{UserID: userID, Username: username, RoomID: roomID, send: make(chan []byte, sendBuffer)}
}

// Outbox is closed when the hub removes the client (left, or too slow to keep up).
func (c *Client) Outbox() <-chan []byte { return c.send }

type Hub struct {
	broker  Broker
	mu      sync.RWMutex
	rooms   map[int64]map[*Client]struct{}
	dropped atomic.Int64
}

func New(b Broker) *Hub {
	return &Hub{broker: b, rooms: map[int64]map[*Client]struct{}{}}
}

func (h *Hub) Join(c *Client) {
	h.mu.Lock()
	defer h.mu.Unlock()
	if h.rooms[c.RoomID] == nil {
		h.rooms[c.RoomID] = map[*Client]struct{}{}
	}
	h.rooms[c.RoomID][c] = struct{}{}
}

func (h *Hub) Leave(c *Client) { h.remove(c) }

// remove is safe to call more than once; only the first call closes the outbox.
func (h *Hub) remove(c *Client) {
	h.mu.Lock()
	defer h.mu.Unlock()
	members := h.rooms[c.RoomID]
	if _, ok := members[c]; !ok {
		return
	}
	delete(members, c)
	if len(members) == 0 {
		delete(h.rooms, c.RoomID)
	}
	close(c.send)
}

func (h *Hub) Publish(ctx context.Context, roomID int64, data []byte) error {
	return h.broker.Publish(ctx, roomID, data)
}

// Run delivers broker messages to local clients until ctx is cancelled.
func (h *Hub) Run(ctx context.Context) error {
	return h.broker.Subscribe(ctx, h.deliver)
}

func (h *Hub) deliver(roomID int64, data []byte) {
	var slow []*Client
	h.mu.RLock()
	for c := range h.rooms[roomID] {
		select {
		case c.send <- data:
		default: // buffer full: never let one slow client block the whole room
			slow = append(slow, c)
		}
	}
	h.mu.RUnlock()

	for _, c := range slow {
		h.dropped.Add(1)
		h.remove(c)
	}
}

func (h *Hub) Online(roomID int64) int {
	h.mu.RLock()
	defer h.mu.RUnlock()
	return len(h.rooms[roomID])
}

func (h *Hub) DroppedClients() int64 { return h.dropped.Load() }
