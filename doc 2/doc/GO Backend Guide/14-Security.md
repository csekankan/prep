# Chapter 14 — Security

## What you'll learn
- Hashing vs encryption vs signing, explained simply
- Storing passwords safely (bcrypt / argon2)
- Encrypting data (AES-GCM) and verifying messages (HMAC)
- Authentication with sessions and **JWT**; OAuth2/OIDC basics; authorization (roles, ownership)
- The most common web attacks and how to block them in Go: SQL injection, XSS, CSRF, SSRF, path traversal, command injection
- CORS, security headers, rate limiting, brute-force protection
- Secrets management, safe logging, replay protection, dependency scanning

---

## 1. Three tools: hashing, encryption, signing

| Tool | What it does | Reversible? | Example use |
|---|---|---|---|
| **Hashing** | turns data into a fixed-size "fingerprint" | **no** (one-way) | storing passwords, checking file integrity |
| **Encryption** | scrambles data so only key holders can read it | **yes**, with the key | credit cards, national IDs at rest, TLS |
| **Signing (MAC / signature)** | proves who created the data and that nobody changed it | n/a (the data stays readable) | JWT tokens, webhooks, API request signing |

- **Symmetric** crypto: the same secret key for both sides (AES, HMAC). Fast.
- **Asymmetric** crypto: a public/private key pair (RSA, ECDSA, Ed25519). Anyone can verify with the public key; only the private key holder can sign or decrypt.

**Golden rule:** never invent your own crypto. Use Go's `crypto/*` packages and `golang.org/x/crypto`.

---

## 2. Passwords ⭐

Never store passwords as plain text, and never with a fast hash like SHA-256. If your database leaks, attackers can
try billions of guesses per second against fast hashes. Use a deliberately **slow** password hash with a **salt**
(a random value per user, so identical passwords produce different hashes). bcrypt handles the salt for you.

```go
import "golang.org/x/crypto/bcrypt"

func HashPassword(pw string) (string, error) {
	b, err := bcrypt.GenerateFromPassword([]byte(pw), bcrypt.DefaultCost) // salt included automatically
	return string(b), err
}

func CheckPassword(hash, pw string) bool {
	return bcrypt.CompareHashAndPassword([]byte(hash), []byte(pw)) == nil
}

// h, _ := HashPassword("correct horse battery staple")
// h looks like: $2a$10$N9qo8uLOickgx2ZMRZoMye...   (algorithm, cost, salt, hash)
```

Argon2id (`golang.org/x/crypto/argon2`) is the modern recommendation; bcrypt is still fine. Note that bcrypt only uses
the first 72 bytes of a password.

Password policy basics: minimum length (12+), check against lists of breached passwords, allow long passphrases,
and offer **multi-factor authentication** (TOTP apps, passkeys).

**Comparing secrets** (API keys, tokens): use constant-time comparison so attackers can't measure how many characters matched:

```go
import "crypto/subtle"

ok := subtle.ConstantTimeCompare([]byte(given), []byte(expected)) == 1
```

---

## 3. Randomness

```go
import "crypto/rand"

token := rand.Text() // Go 1.24+: a secure random string (26 chars, base32), good for session IDs and reset tokens

b := make([]byte, 32)
rand.Read(b) // secure random bytes (keys, nonces)
```

**Never** use `math/rand` for anything security-related; its output is predictable.

---

## 4. Encryption with AES-GCM

AES-GCM encrypts **and** detects tampering. Each encryption needs a unique **nonce** (a number used once), which is
stored alongside the ciphertext.

```go
package main

import (
	"crypto/aes"
	"crypto/cipher"
	"crypto/rand"
	"errors"
	"fmt"
)

func Encrypt(key, plaintext []byte) ([]byte, error) {
	block, err := aes.NewCipher(key) // key must be 16, 24 or 32 bytes (32 = AES-256)
	if err != nil {
		return nil, err
	}
	gcm, err := cipher.NewGCM(block)
	if err != nil {
		return nil, err
	}
	nonce := make([]byte, gcm.NonceSize())
	if _, err := rand.Read(nonce); err != nil {
		return nil, err
	}
	return gcm.Seal(nonce, nonce, plaintext, nil), nil // output = nonce + ciphertext + auth tag
}

func Decrypt(key, data []byte) ([]byte, error) {
	block, err := aes.NewCipher(key)
	if err != nil {
		return nil, err
	}
	gcm, err := cipher.NewGCM(block)
	if err != nil {
		return nil, err
	}
	if len(data) < gcm.NonceSize() {
		return nil, errors.New("ciphertext too short")
	}
	nonce, ct := data[:gcm.NonceSize()], data[gcm.NonceSize():]
	return gcm.Open(nil, nonce, ct, nil) // fails if anything was modified
}

func main() {
	key := make([]byte, 32)
	rand.Read(key) // in real life: load from a secret manager, never hard-code
	ct, _ := Encrypt(key, []byte("PAN: ABCDE1234F"))
	pt, err := Decrypt(key, ct)
	fmt.Println(string(pt), err)
}
```

Where it's used: field-level encryption of sensitive columns (Aadhaar/SSN, bank accounts), encrypting files before
uploading them, encrypted backups.

**Key management** is the hard part:
- Keep keys in a **KMS** (AWS KMS, GCP KMS, HashiCorp Vault), not in code or Git.
- **Envelope encryption**: encrypt data with a random data key, and encrypt the data key with a KMS master key.
- **Key rotation**: store a key ID with each ciphertext so old data can still be decrypted with old keys while new data uses the new key.

---

## 5. HMAC: proving a message is authentic

An HMAC is a signature made with a shared secret. Typical use: **webhooks** (Stripe, GitHub sign the requests they
send you) and internal service-to-service request signing.

```go
import (
	"crypto/hmac"
	"crypto/sha256"
	"encoding/hex"
)

func Sign(secret, body []byte) string {
	m := hmac.New(sha256.New, secret)
	m.Write(body)
	return hex.EncodeToString(m.Sum(nil))
}

func Verify(secret, body []byte, signature string) bool {
	expected := Sign(secret, body)
	return hmac.Equal([]byte(expected), []byte(signature)) // constant-time
}
```

### Replay protection

An attacker could capture a valid signed request ("pay ₹5000") and send it again. Prevent this by including a
**timestamp** and a unique **nonce** in what you sign; reject requests older than about 5 minutes or with a nonce
you've already seen (store recent nonces in Redis with a TTL). For payments, also require an **idempotency key**.

---

## 6. Authentication: who are you?

### Sessions (classic web apps)

After login, the server creates a random session ID, stores the session data (in Redis or a DB), and sends the ID in
a secure cookie (`HttpOnly`, `Secure`, `SameSite`; see Chapter 10). Logging out = deleting the session server-side.

Hardening:
- Create a **new** session ID at login (prevents *session fixation*).
- Use an idle timeout plus an absolute timeout.
- Invalidate all sessions after a password change.

### JWT (JSON Web Tokens), common for APIs and mobile apps

A JWT is three base64 parts: `header.payload.signature`. The payload holds **claims** (user ID, roles, expiry).
The server verifies the signature, so it doesn't need a database lookup for each request.

```go
import "github.com/golang-jwt/jwt/v5"

var jwtKey = []byte(os.Getenv("JWT_SECRET")) // at least 32 random bytes

type Claims struct {
	Role string `json:"role"`
	jwt.RegisteredClaims
}

func IssueToken(userID, role string) (string, error) {
	claims := Claims{
		Role: role,
		RegisteredClaims: jwt.RegisteredClaims{
			Subject:   userID,
			ExpiresAt: jwt.NewNumericDate(time.Now().Add(15 * time.Minute)), // short-lived!
			IssuedAt:  jwt.NewNumericDate(time.Now()),
			Issuer:    "shop-api",
		},
	}
	return jwt.NewWithClaims(jwt.SigningMethodHS256, claims).SignedString(jwtKey)
}

func ParseToken(tokenStr string) (*Claims, error) {
	var c Claims
	_, err := jwt.ParseWithClaims(tokenStr, &c,
		func(t *jwt.Token) (any, error) { return jwtKey, nil },
		jwt.WithValidMethods([]string{"HS256"}), // reject "alg: none" and algorithm-switching attacks
		jwt.WithIssuer("shop-api"),
		jwt.WithExpirationRequired(),
	)
	if err != nil {
		return nil, err
	}
	return &c, nil
}
```

Auth middleware:

```go
type ctxKey string

func RequireAuth(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		raw, ok := strings.CutPrefix(r.Header.Get("Authorization"), "Bearer ")
		if !ok {
			http.Error(w, "missing token", http.StatusUnauthorized)
			return
		}
		claims, err := ParseToken(raw)
		if err != nil {
			http.Error(w, "invalid token", http.StatusUnauthorized)
			return
		}
		ctx := context.WithValue(r.Context(), ctxKey("claims"), claims)
		next.ServeHTTP(w, r.WithContext(ctx))
	})
}
```

JWT facts:
- The payload is **readable by anyone** (it's only base64), so never put secrets in it.
- A JWT can't easily be revoked before it expires. Keep access tokens short (5–15 minutes) and use **refresh tokens**
  (stored server-side, revocable, rotated on every use) to get new ones.
- Between services, prefer **asymmetric** signing (RS256/EdDSA): only the auth service holds the private key;
  everyone verifies with the public key (often published as a JWKS URL).

### OAuth2 and OpenID Connect (OIDC)

- **OAuth2** lets a user grant your app limited access to another service ("allow this app to read my Google Calendar")
  without sharing their password. The app receives an **access token** with limited **scopes**.
- **OIDC** adds login on top ("Sign in with Google") and returns an **ID token** (a JWT describing the user).
- For web and mobile apps use the **Authorization Code flow with PKCE**.
- Go: `golang.org/x/oauth2` and `github.com/coreos/go-oidc`.

---

## 7. Authorization: what are you allowed to do?

Authentication = who you are. **Authorization** = what you may do.

```go
func RequireRole(role string, next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		claims, _ := r.Context().Value(ctxKey("claims")).(*Claims)
		if claims == nil || claims.Role != role {
			http.Error(w, "forbidden", http.StatusForbidden) // 403: logged in, but not allowed
			return
		}
		next.ServeHTTP(w, r)
	})
}

mux.Handle("DELETE /admin/users/{id}", RequireAuth(RequireRole("admin", deleteUserHandler)))
```

**Ownership checks** are the most commonly forgotten (this bug is called IDOR or "broken object level authorization"):

```go
// ❌ Any logged-in user can download any invoice by guessing IDs
// ✅ Always check that the resource belongs to the caller
invoice, err := repo.GetInvoice(ctx, id)
if err != nil || invoice.OwnerID != claims.Subject {
	http.Error(w, "not found", http.StatusNotFound) // 404 hides whether it exists
	return
}
```

For complex rules (roles stored in a DB, per-resource permissions), use RBAC tables or a policy engine (Casbin, OPA).

---

## 8. Common attacks and defenses (OWASP) ⭐

### SQL injection
Always use placeholders (Chapter 11).

### Cross-site scripting (XSS)
An attacker submits `<script>steal(document.cookie)</script>` as a review, and other users' browsers run it.
- Render HTML with `html/template`; it escapes user data automatically depending on context.
- JSON APIs: set `Content-Type: application/json`.
- Add a Content-Security-Policy header (below).
- If you must accept rich HTML, sanitize it (`github.com/microcosm-cc/bluemonday`).

### Cross-site request forgery (CSRF)
A malicious site makes the user's browser send a request to your site with the user's cookies.
- `SameSite=Lax` or `Strict` cookies.
- Go 1.25 added `http.CrossOriginProtection`, which rejects cross-origin unsafe requests using browser-provided headers.
- Or classic CSRF tokens. Token-based APIs (Authorization header) aren't affected.

### Server-side request forgery (SSRF)
Your app fetches a user-supplied URL ("import image from URL"), and the attacker supplies
`http://169.254.169.254/` (the cloud metadata service holding credentials) or internal admin URLs.
- Allow-list domains, resolve the hostname and block private/loopback/link-local IPs (`netip.Addr.IsPrivate()`,
  `IsLoopback()`, `IsLinkLocalUnicast()`), and re-check after redirects (or disable them).

### Path traversal
User asks for `../../etc/passwd`. Use `os.Root` (Go 1.24+) or `filepath.IsLocal`, and never use user input directly as a path (Chapter 07).

### Command injection

```go
// ❌ runs a shell: input "x; rm -rf /" executes rm
exec.Command("sh", "-c", "convert "+userFile+" out.png")

// ✅ no shell; the argument is passed as-is, even if it contains ; or spaces
exec.CommandContext(ctx, "convert", userFile, "out.png")
```

Also validate the input (an allow-list of characters), and use `--` before user arguments where the tool supports it.

### Denial of service via payloads
Limit body sizes (`http.MaxBytesReader`), JSON depth and array sizes, upload sizes, decompressed sizes
(`io.LimitReader` on gzip readers), and regex input sizes. Configure server timeouts (Chapter 10).

### Secure file uploads
Check size, detect the real type from the content (`http.DetectContentType`), generate your own file names, store
outside the web root (or in object storage), and scan for malware if required.

---

## 9. HTTP hardening

### Security headers

```go
func securityHeaders(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		h := w.Header()
		h.Set("Strict-Transport-Security", "max-age=63072000; includeSubDomains") // HTTPS only (HSTS)
		h.Set("X-Content-Type-Options", "nosniff")
		h.Set("X-Frame-Options", "DENY")                     // no clickjacking via iframes
		h.Set("Content-Security-Policy", "default-src 'self'") // limits where scripts may load from
		h.Set("Referrer-Policy", "strict-origin-when-cross-origin")
		next.ServeHTTP(w, r)
	})
}
```

### Force HTTPS
Terminate TLS at the load balancer or in Go, redirect HTTP to HTTPS, and send HSTS. Use TLS 1.2+.

### CORS: which websites may call your API from a browser

```go
var allowedOrigins = map[string]bool{"https://app.shop.com": true}

func cors(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		origin := r.Header.Get("Origin")
		if allowedOrigins[origin] {
			w.Header().Set("Access-Control-Allow-Origin", origin) // never "*" together with credentials
			w.Header().Set("Access-Control-Allow-Credentials", "true")
			w.Header().Set("Access-Control-Allow-Methods", "GET, POST, PUT, DELETE")
			w.Header().Set("Access-Control-Allow-Headers", "Authorization, Content-Type")
			w.Header().Add("Vary", "Origin")
		}
		if r.Method == http.MethodOptions { // "preflight" request
			w.WriteHeader(http.StatusNoContent)
			return
		}
		next.ServeHTTP(w, r)
	})
}
```

### Rate limiting and brute-force protection

```go
type IPLimiter struct {
	mu       sync.Mutex
	limiters map[string]*rate.Limiter
}

func (l *IPLimiter) get(ip string) *rate.Limiter {
	l.mu.Lock()
	defer l.mu.Unlock()
	lim, ok := l.limiters[ip]
	if !ok {
		lim = rate.NewLimiter(rate.Every(time.Second), 5) // 1 request/second, bursts of 5
		l.limiters[ip] = lim
	}
	return lim
}

func (l *IPLimiter) Middleware(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		ip, _, _ := net.SplitHostPort(r.RemoteAddr)
		if !l.get(ip).Allow() {
			w.Header().Set("Retry-After", "1")
			http.Error(w, "too many requests", http.StatusTooManyRequests)
			return
		}
		next.ServeHTTP(w, r)
	})
}
```

(Real code also removes old entries from the map. With many servers, keep the counters in Redis; see Chapter 21.)

For login: count failures per account **and** per IP, lock temporarily after N failures (with increasing delays),
and alert on spikes. Don't reveal whether the email or the password was wrong.

---

## 10. Secrets and logging

- **Never** commit secrets to Git. Load them from environment variables or a secret manager (AWS Secrets Manager, Vault).
  Scan repositories with tools like gitleaks.
- **Never log** passwords, tokens, card numbers or full personal data. Make types redact themselves in logs:

```go
type Password string

func (Password) LogValue() slog.Value { return slog.StringValue("[REDACTED]") } // slog.LogValuer

slog.Info("login attempt", "user", email, "password", Password(pw)) // logs password=[REDACTED]
```

- Don't put secrets in URLs (they end up in logs, browser history and proxies). Use headers.
- Error messages to clients must not reveal internals (stack traces, SQL, file paths).
- Rotate keys regularly, and support two valid keys during the rotation window.

---

## 11. Supply chain security

```bash
go install golang.org/x/vuln/cmd/govulncheck@latest
govulncheck ./...   # reports known vulnerabilities that your code actually calls
```

- `go.sum` pins dependency checksums, and the Go checksum database protects against tampered modules.
- Keep dependencies few and updated (Dependabot/Renovate).
- Run static analysis: `go vet`, `staticcheck`, `gosec`.

---

## Security checklist for every API

- [ ] HTTPS only; HSTS; TLS 1.2+
- [ ] Passwords hashed with bcrypt/argon2
- [ ] Short-lived tokens; signature algorithm pinned; refresh token rotation
- [ ] Authorization **and** ownership checks on every endpoint
- [ ] Input validation; placeholders for SQL; `html/template` for HTML
- [ ] Body/upload size limits; server timeouts; rate limits
- [ ] CORS restricted to known origins; security headers
- [ ] Secrets from a secret manager; nothing sensitive in logs or URLs
- [ ] `govulncheck` in CI

---

## Practice

1. Build `/signup` and `/login` endpoints: bcrypt for passwords, JWT issued on login, and a `/me` endpoint protected by the auth middleware.
2. Add lockout: after 5 failed logins in 15 minutes, block that account for 15 minutes.
3. Encrypt a "PAN number" column with AES-GCM before saving, and decrypt on read. Store a key ID with each value.
4. Implement webhook verification: the sender signs `timestamp + "." + body` with HMAC-SHA256; reject old timestamps and bad signatures.
5. Write a URL fetcher that blocks SSRF (private IPs, localhost, cloud metadata) and test it with `http://127.0.0.1` and `http://169.254.169.254`.

---

## Interview check
- Hashing vs encryption vs signing?
- Why bcrypt instead of SHA-256 for passwords? What is a salt?
- How does JWT work? How do you "log out" a JWT user?
- Authentication vs authorization? What is IDOR?
- Explain SQL injection, XSS, CSRF and SSRF, and one defense for each.
- What does CORS protect, and what doesn't it protect?
- How do you prevent replay attacks on payment requests?
- Where should secrets live? How do you rotate encryption keys?
