// chatcli is a terminal chat client: go run ./cmd/chatcli -user asha -pass secret123 -room 1
package main

import (
	"bufio"
	"bytes"
	"context"
	"encoding/json"
	"flag"
	"fmt"
	"math/rand/v2"
	"net/http"
	"net/url"
	"os"
	"os/signal"
	"slices"
	"strings"
	"sync"
	"time"

	"github.com/coder/websocket"
	"github.com/coder/websocket/wsjson"
)

var httpClient = &http.Client{Timeout: 10 * time.Second}

type message struct {
	ID        int64     `json:"id"`
	Username  string    `json:"username"`
	Body      string    `json:"body"`
	CreatedAt time.Time `json:"created_at"`
}

func main() {
	server := flag.String("server", "http://localhost:8080", "server base URL")
	user := flag.String("user", "", "username")
	pass := flag.String("pass", "", "password")
	room := flag.Int64("room", 1, "room id")
	flag.Parse()

	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt)
	defer stop()

	token, err := login(ctx, *server, *user, *pass)
	if err != nil {
		fmt.Fprintln(os.Stderr, "login:", err)
		os.Exit(1)
	}

	lines := make(chan string)
	go func() {
		sc := bufio.NewScanner(os.Stdin)
		for sc.Scan() {
			lines <- sc.Text()
		}
		stop() // Ctrl+D ends the program
	}()

	c := &client{server: *server, token: token, room: *room}
	c.run(ctx, lines)
}

type client struct {
	server, token string
	room          int64

	mu       sync.Mutex
	lastSeen int64 // highest message ID printed, so reconnects don't show duplicates
}

// run keeps a session alive, reconnecting with exponential backoff and jitter.
func (c *client) run(ctx context.Context, lines <-chan string) {
	const minBackoff, maxBackoff = 500 * time.Millisecond, 30 * time.Second
	backoff := minBackoff
	for ctx.Err() == nil {
		started := time.Now()
		err := c.session(ctx, lines)
		if ctx.Err() != nil {
			return
		}
		if time.Since(started) > time.Minute { // the connection was healthy for a while
			backoff = minBackoff
		}
		wait := backoff/2 + rand.N(backoff/2) // jitter spreads out reconnecting clients
		fmt.Fprintf(os.Stderr, "disconnected (%v), reconnecting in %v\n", err, wait.Round(time.Millisecond))
		select {
		case <-time.After(wait):
		case <-ctx.Done():
			return
		}
		backoff = min(backoff*2, maxBackoff)
	}
}

func (c *client) session(ctx context.Context, lines <-chan string) error {
	wsURL := "ws" + strings.TrimPrefix(c.server, "http") +
		fmt.Sprintf("/ws/rooms/%d?token=%s", c.room, url.QueryEscape(c.token))
	conn, _, err := websocket.Dial(ctx, wsURL, nil)
	if err != nil {
		return err
	}
	defer conn.CloseNow()
	fmt.Fprintln(os.Stderr, "connected to room", c.room)

	if err := c.catchUp(ctx); err != nil { // show what we missed while disconnected
		fmt.Fprintln(os.Stderr, "history:", err)
	}

	ctx, cancel := context.WithCancel(ctx)
	defer cancel()

	errc := make(chan error, 1)
	go func() {
		for {
			var m message
			if err := wsjson.Read(ctx, conn, &m); err != nil {
				errc <- err
				return
			}
			c.print(m)
		}
	}()

	for {
		select {
		case err := <-errc:
			return err
		case <-ctx.Done():
			conn.Close(websocket.StatusNormalClosure, "bye")
			return ctx.Err()
		case line := <-lines:
			if err := wsjson.Write(ctx, conn, map[string]string{"body": line}); err != nil {
				return err
			}
		}
	}
}

func (c *client) catchUp(ctx context.Context) error {
	req, err := http.NewRequestWithContext(ctx, http.MethodGet,
		fmt.Sprintf("%s/api/rooms/%d/messages?limit=50", c.server, c.room), nil)
	if err != nil {
		return err
	}
	req.Header.Set("Authorization", "Bearer "+c.token)
	resp, err := httpClient.Do(req)
	if err != nil {
		return err
	}
	defer resp.Body.Close()
	if resp.StatusCode != http.StatusOK {
		return fmt.Errorf("status %s", resp.Status)
	}
	var msgs []message
	if err := json.NewDecoder(resp.Body).Decode(&msgs); err != nil {
		return err
	}
	slices.Reverse(msgs) // the server returns newest first
	for _, m := range msgs {
		c.print(m)
	}
	return nil
}

func (c *client) print(m message) {
	c.mu.Lock()
	defer c.mu.Unlock()
	if m.ID <= c.lastSeen {
		return
	}
	c.lastSeen = m.ID
	fmt.Printf("[%s] %s: %s\n", m.CreatedAt.Local().Format("15:04"), m.Username, m.Body)
}

func login(ctx context.Context, server, user, pass string) (string, error) {
	body, _ := json.Marshal(map[string]string{"username": user, "password": pass})
	req, err := http.NewRequestWithContext(ctx, http.MethodPost, server+"/api/login", bytes.NewReader(body))
	if err != nil {
		return "", err
	}
	req.Header.Set("Content-Type", "application/json")
	resp, err := httpClient.Do(req)
	if err != nil {
		return "", err
	}
	defer resp.Body.Close()
	var out struct {
		Token string `json:"token"`
		Error string `json:"error"`
	}
	if err := json.NewDecoder(resp.Body).Decode(&out); err != nil {
		return "", err
	}
	if resp.StatusCode != http.StatusOK {
		return "", fmt.Errorf("%s: %s", resp.Status, out.Error)
	}
	return out.Token, nil
}
