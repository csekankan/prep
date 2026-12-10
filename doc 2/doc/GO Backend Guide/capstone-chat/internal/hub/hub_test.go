package hub

import (
	"context"
	"testing"
	"time"
)

func startHub(t *testing.T) *Hub {
	t.Helper()
	h := New(NewLocalBroker())
	ctx, cancel := context.WithCancel(context.Background())
	t.Cleanup(cancel)
	go h.Run(ctx)
	return h
}

func receive(t *testing.T, c *Client) string {
	t.Helper()
	select {
	case msg := <-c.Outbox():
		return string(msg)
	case <-time.After(time.Second):
		t.Fatal("timed out waiting for a message")
		return ""
	}
}

func TestBroadcastOnlyToRoom(t *testing.T) {
	h := startHub(t)
	alice := NewClient(1, "alice", 10)
	bob := NewClient(2, "bob", 10)
	carol := NewClient(3, "carol", 20)
	for _, c := range []*Client{alice, bob, carol} {
		h.Join(c)
	}

	if err := h.Publish(context.Background(), 10, []byte("hi room 10")); err != nil {
		t.Fatal(err)
	}

	if got := receive(t, alice); got != "hi room 10" {
		t.Fatalf("alice got %q", got)
	}
	if got := receive(t, bob); got != "hi room 10" {
		t.Fatalf("bob got %q", got)
	}
	select {
	case m := <-carol.Outbox():
		t.Fatalf("carol is in another room but got %q", m)
	case <-time.After(50 * time.Millisecond):
	}
}

func TestSlowClientIsDisconnected(t *testing.T) {
	h := startHub(t)
	slow := NewClient(1, "slow", 1)
	h.Join(slow)

	for range sendBuffer + 1 { // one more than the buffer holds
		h.Publish(context.Background(), 1, []byte("x"))
	}

	deadline := time.After(time.Second)
	for h.Online(1) != 0 {
		select {
		case <-deadline:
			t.Fatal("slow client was not removed")
		case <-time.After(5 * time.Millisecond):
		}
	}
	for range slow.Outbox() { // drains the buffered messages, then ends because the outbox is closed
	}
	if h.DroppedClients() != 1 {
		t.Fatalf("dropped = %d", h.DroppedClients())
	}
}

func TestLeaveTwiceIsSafe(t *testing.T) {
	h := startHub(t)
	c := NewClient(1, "a", 1)
	h.Join(c)
	h.Leave(c)
	h.Leave(c) // must not panic with "close of closed channel"
}
