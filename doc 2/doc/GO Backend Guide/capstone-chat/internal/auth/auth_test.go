package auth

import (
	"testing"
	"time"
)

var secret = []byte("test-secret-that-is-at-least-32-bytes!!")

func TestIssueAndParse(t *testing.T) {
	tok, err := NewTokens(secret, time.Hour).Issue(42, "asha")
	if err != nil {
		t.Fatal(err)
	}
	c, err := NewTokens(secret, time.Hour).Parse(tok)
	if err != nil {
		t.Fatal(err)
	}
	if c.UserID != 42 || c.Username != "asha" {
		t.Fatalf("got %+v", c)
	}
}

func TestParseRejectsBadTokens(t *testing.T) {
	good, _ := NewTokens(secret, time.Hour).Issue(1, "a")
	expired, _ := NewTokens(secret, -time.Minute).Issue(1, "a")
	otherKey, _ := NewTokens([]byte("another-secret-that-is-32-bytes-long!!"), time.Hour).Issue(1, "a")

	tests := map[string]string{
		"tampered":    good[:len(good)-2] + "xx",
		"expired":     expired,
		"wrong key":   otherKey,
		"empty":       "",
		"not a token": "hello",
	}
	for name, tok := range tests {
		t.Run(name, func(t *testing.T) {
			if _, err := NewTokens(secret, time.Hour).Parse(tok); err == nil {
				t.Fatal("expected an error")
			}
		})
	}
}

func TestPassword(t *testing.T) {
	h, err := HashPassword("correct horse")
	if err != nil {
		t.Fatal(err)
	}
	if !CheckPassword(h, "correct horse") || CheckPassword(h, "wrong") {
		t.Fatal("password check broken")
	}
}
