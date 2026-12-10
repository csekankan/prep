# Chapter 14 — Security

## What you'll learn
- Hashing passwords correctly (bcrypt, Argon2)
- Authentication: sessions vs tokens, **JWT** with access and refresh tokens, OAuth2 / OIDC
- Authorization: roles, permissions, ownership checks (IDOR)
- Encryption: symmetric (Fernet/AES-GCM), asymmetric, HMAC signatures, secure randomness
- The OWASP Top 10 in Python: injection, XSS, CSRF, SSRF, deserialization, path traversal
- Secrets management, dependency scanning, security headers, rate limiting
- Webhook signature verification

Security mistakes are the most expensive bugs. The good news: most attacks are blocked by a handful of habits.

---

## 1. Password hashing

**Never store passwords.** Store a slow, salted **hash**. When a user logs in, hash what they typed and compare.

- A **salt** is random data added per user, so identical passwords produce different hashes and precomputed tables (rainbow tables) are useless.
- The hash must be **slow** (bcrypt, scrypt, Argon2) so attackers can't try billions of guesses per second.
- ❌ Never use MD5, SHA-1, or plain SHA-256 for passwords: they're designed to be fast.

```python
# pip install argon2-cffi
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

ph = PasswordHasher()       # Argon2id with sensible defaults

stored = ph.hash("correct horse battery staple")
print(stored)               # $argon2id$v=19$m=65536,t=3,p=4$<salt>$<hash>  (salt is embedded)

def verify(stored_hash: str, password: str) -> bool:
    try:
        ph.verify(stored_hash, password)
        return True
    except VerifyMismatchError:
        return False

print(verify(stored, "correct horse battery staple"), verify(stored, "wrong"))  # True False
if ph.check_needs_rehash(stored):       # parameters got stronger since this hash was made
    stored = ph.hash("correct horse battery staple")
```

bcrypt alternative: `pip install bcrypt`; `bcrypt.hashpw(pw.encode(), bcrypt.gensalt())` and `bcrypt.checkpw(...)`.
Note bcrypt only uses the first 72 bytes of the password.

Standard library only: `hashlib.scrypt(password, salt=os.urandom(16), n=2**14, r=8, p=1)`.

Login hygiene:
- Same error for "no such user" and "wrong password" (don't reveal which emails exist).
- Rate-limit login attempts per account and per IP.
- Hashing is CPU-heavy: in async apps run it with `await asyncio.to_thread(ph.verify, ...)`.

---

## 2. Sessions vs tokens

| | Server sessions | Tokens (JWT) |
|---|---|---|
| What the client holds | random session ID in a cookie | signed token containing claims |
| Server state | session store (Redis/DB) | none needed to verify |
| Revoke immediately | easy: delete the session | hard: valid until expiry (use short expiry + refresh tokens / denylist) |
| Best for | browser apps on one domain | APIs, mobile apps, service-to-service |

Both are fine. Many browser apps are simpler and safer with **HttpOnly session cookies**.

Cookie flags you should always set:

```python
response.set_cookie(
    "session", session_id,
    httponly=True,       # JavaScript can't read it (limits XSS damage)
    secure=True,         # only sent over HTTPS
    samesite="lax",      # not sent on cross-site POSTs (CSRF protection)
    max_age=60 * 60 * 24,
)
```

---

## 3. JWT

A **JSON Web Token** has three base64url parts: `header.payload.signature`.

```
eyJhbGciOiJIUzI1NiJ9 . eyJzdWIiOiI0MiIsInJvbGUiOiJhZG1pbiIsImV4cCI6MTc2NTAwMDAwMH0 . 3q2-7w...
{"alg":"HS256"}        {"sub":"42","role":"admin","exp":1765000000}                    HMAC(header.payload, secret)
```

The payload is **readable by anyone** (it's only encoded, not encrypted). The signature only proves it wasn't
modified. Never put secrets or personal data in it.

```python
# pip install pyjwt
import datetime as dt
import uuid
import jwt

SECRET = "load-from-env-at-least-32-random-bytes"   # Chapter 19: never hard-code
ALGO = "HS256"

def create_access_token(user_id: int, role: str) -> str:
    now = dt.datetime.now(dt.timezone.utc)
    claims = {
        "sub": str(user_id), "role": role,
        "iat": now, "exp": now + dt.timedelta(minutes=15),     # short-lived
        "iss": "shop-api", "aud": "shop-clients",
        "jti": str(uuid.uuid4()),                               # unique ID, lets you deny-list a token
    }
    return jwt.encode(claims, SECRET, algorithm=ALGO)

def decode_token(token: str) -> dict:
    return jwt.decode(
        token, SECRET,
        algorithms=[ALGO],              # ALWAYS pin the algorithm (blocks "alg: none" attacks)
        audience="shop-clients", issuer="shop-api",
        options={"require": ["exp", "sub"]},
    )

t = create_access_token(42, "admin")
print(decode_token(t)["sub"])     # 42
```

Expired or tampered tokens raise `jwt.ExpiredSignatureError` / `jwt.InvalidTokenError`.

### Access + refresh tokens

- **Access token**: short (5–15 min), sent on every request as `Authorization: Bearer <token>`.
- **Refresh token**: long (days), random and opaque, stored server-side (hashed) so it can be revoked, used only at `/auth/refresh`.
- **Rotate** refresh tokens on each use; if an old one is reused, assume theft and revoke the whole family.

### HS256 vs RS256

- **HS256**: one shared secret signs and verifies. Fine when one service does both.
- **RS256 / ES256**: a private key signs; anyone can verify with the public key (published at a JWKS URL). Use when many services verify tokens issued by one auth server.

### FastAPI auth dependency

```python
from typing import Annotated
from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

app = FastAPI()
bearer = HTTPBearer()

def current_user(creds: Annotated[HTTPAuthorizationCredentials, Depends(bearer)]) -> dict:
    try:
        claims = decode_token(creds.credentials)
    except jwt.InvalidTokenError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid or expired token",
                            headers={"WWW-Authenticate": "Bearer"})
    return {"id": int(claims["sub"]), "role": claims["role"]}

def require_role(*roles: str):
    def checker(user: Annotated[dict, Depends(current_user)]) -> dict:
        if user["role"] not in roles:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "not allowed")
        return user
    return checker

@app.get("/me")
def me(user: Annotated[dict, Depends(current_user)]):
    return user

@app.delete("/products/{pid}")
def delete_product(pid: int, admin: Annotated[dict, Depends(require_role("admin"))]):
    return {"deleted": pid}
```

### OAuth2 and OpenID Connect

- **OAuth2**: lets an app access a user's resources at another service without their password ("Allow this app to read your Google Calendar"). Use the **Authorization Code flow with PKCE** for web and mobile apps.
- **OpenID Connect (OIDC)**: identity on top of OAuth2 ("Log in with Google"). You receive an **ID token** (a JWT) describing the user.
- Use a library (`authlib`) or a provider (Auth0, Cognito, Keycloak, Okta). Don't hand-roll the flows.

(Architecture of a complete auth system: *11. Design Authentication System.pdf* in the HLD guide.)

---

## 4. Authorization

Authentication = **who** are you. Authorization = **what may** you do.

### IDOR: the most common API vulnerability

**Insecure Direct Object Reference**: the API checks you're logged in but not that the object is **yours**.

```python
# ❌ any logged-in user can read anyone's order by changing the ID
@app.get("/orders/{order_id}")
def get_order(order_id: int, user=Depends(current_user)):
    return db.get_order(order_id)

# ✅ scope every query to the owner
@app.get("/orders/{order_id}")
def get_order(order_id: int, user=Depends(current_user)):
    order = db.get_order(order_id)
    if order is None or (order.user_id != user["id"] and user["role"] != "admin"):
        raise HTTPException(404)        # 404, not 403: don't reveal that it exists
    return order
```

Models: **RBAC** (roles → permissions), **ABAC** (rules on attributes: "managers can approve expenses in their department under $5,000"),
**ReBAC** (relationships: Google Docs sharing). Deny by default.

---

## 5. Encryption and signing

### Secure randomness

```python
import secrets

token = secrets.token_urlsafe(32)       # API keys, reset links, session IDs
otp = f"{secrets.randbelow(10**6):06d}" # 6-digit code
secrets.compare_digest(a, b)            # constant-time comparison (no timing leaks)
```

❌ Never use the `random` module for security: it's predictable.

### Symmetric encryption (one key encrypts and decrypts)

```python
# pip install cryptography
from cryptography.fernet import Fernet

key = Fernet.generate_key()             # store in a secrets manager, not in code
f = Fernet(key)
token = f.encrypt(b"PAN 1234-5678-9012-3456")
print(f.decrypt(token))                 # b'PAN 1234-5678-9012-3456'
```

Fernet = AES-128-CBC + HMAC with versioning; hard to misuse. For lower-level control use **AES-GCM**
(authenticated encryption):

```python
import os
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

key = AESGCM.generate_key(bit_length=256)
aes = AESGCM(key)
nonce = os.urandom(12)                  # NEVER reuse a nonce with the same key
ct = aes.encrypt(nonce, b"secret data", b"user:42")   # last arg: authenticated but not encrypted
print(aes.decrypt(nonce, ct, b"user:42"))
```

Use **envelope encryption** in production: a cloud KMS (AWS KMS, GCP KMS) holds the master key and encrypts per-record data keys.

### Asymmetric (public/private keys)

The public key encrypts or verifies; the private key decrypts or signs. Used in TLS, JWT RS256/ES256, SSH, and signing webhooks.

### HMAC: prove a message came from someone with the shared secret

Verifying webhooks (Stripe, GitHub, Razorpay all do this):

```python
import hashlib
import hmac
import time

WEBHOOK_SECRET = b"whsec_from_env"

def verify_webhook(body: bytes, signature_hex: str, timestamp: str, tolerance: int = 300) -> bool:
    if abs(time.time() - int(timestamp)) > tolerance:
        return False                                              # replay protection
    expected = hmac.new(WEBHOOK_SECRET, f"{timestamp}.".encode() + body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature_hex)           # constant time
```

Verify against the **raw body bytes**, before parsing JSON.

| Need | Use |
|---|---|
| Store passwords | Argon2id / bcrypt / scrypt |
| Integrity + authenticity with a shared secret | HMAC-SHA256 |
| Encrypt data at rest | Fernet / AES-GCM (+ KMS) |
| Data in transit | TLS |
| File checksums | SHA-256 |
| Tokens, IDs | `secrets` |

---

## 6. OWASP Top 10, the Python way

### Injection (SQL, command, template)

```python
# SQL: parameterize (Chapter 11)
cur.execute("SELECT * FROM users WHERE email = %s", (email,))

# Shell commands: never shell=True with user input
import subprocess
subprocess.run(["convert", user_file, "out.png"], check=True, timeout=30)   # ✅ list of args
# subprocess.run(f"convert {user_file} out.png", shell=True)               # ❌ "x; rm -rf /"

# Never eval/exec user input
# eval(request.query_params["expr"])                                        # ❌ remote code execution
import ast
ast.literal_eval("[1, 2, {'a': 3}]")     # ✅ safe for literals only
```

### XSS (Cross-Site Scripting)

If user input is inserted into HTML without escaping, attackers run JavaScript in other users' browsers.
Templating engines (Jinja2, Django templates) escape by default — don't disable it (`|safe`, `Markup`) on user data.
JSON APIs consumed by React/Vue are mostly safe, but set a strict `Content-Security-Policy`.

### CSRF (Cross-Site Request Forgery)

A malicious site makes the victim's browser send a request to your site **with their cookies**. Defenses:
`SameSite=Lax/Strict` cookies, CSRF tokens on forms (Django has this built in), and checking the `Origin` header.
APIs using `Authorization: Bearer` headers (not cookies) aren't vulnerable.

### SSRF (Server-Side Request Forgery)

Your server fetches a URL the user provides ("import from URL", webhooks). Attackers point it at
`http://169.254.169.254/` (cloud metadata with credentials) or internal services.

```python
import ipaddress
import socket
from urllib.parse import urlparse

def is_safe_url(url: str) -> bool:
    u = urlparse(url)
    if u.scheme not in ("http", "https") or not u.hostname:
        return False
    for info in socket.getaddrinfo(u.hostname, None):
        ip = ipaddress.ip_address(info[4][0])
        if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved:
            return False
    return True
```

Also disable redirects (or re-check each hop) and, ideally, send outbound requests through an egress proxy.

### Insecure deserialization

`pickle.loads`, `yaml.load`, `marshal`, `shelve` on untrusted data = remote code execution (Chapter 07).
Use JSON + Pydantic validation.

### Path traversal

`open(f"/uploads/{filename}")` with `filename = "../../etc/passwd"`. Resolve and check the path (Chapter 07),
or store files under generated names (UUIDs) and keep the original name in the database.

### Other essentials

- **Mass assignment**: separate input models (Chapter 10).
- **XXE**: parse untrusted XML with `defusedxml`.
- **ReDoS**: avoid nested quantifiers in regexes on user input; limit input length.
- **Uploads**: limit size, check content type by inspecting bytes (not the filename), store outside the web root or in S3, scan if needed.
- **Error messages**: no stack traces or SQL in responses; `debug=False` in production (Django `DEBUG = False`).

---

## 7. Secrets, dependencies, headers, rate limits

**Secrets**
- Never commit secrets. Load them from environment variables or a secrets manager (AWS Secrets Manager, Vault). Add `.env` to `.gitignore`.
- Scan the repo: `gitleaks`, `trufflehog`. If a secret leaks, **rotate it**; deleting the commit isn't enough.
- Don't log tokens, passwords, or full card numbers. Add a logging filter that redacts them.

**Dependencies**
- Pin versions (lock files). Scan with `pip-audit` or `safety`; enable Dependabot/Renovate.
- Run static security analysis with `bandit -r src/` (flags `eval`, `shell=True`, weak hashes, `pickle`).
- Watch for typosquatting packages (`reqeusts`).

**Security headers** (middleware or reverse proxy):

```python
@app.middleware("http")
async def security_headers(request, call_next):
    resp = await call_next(request)
    resp.headers["Strict-Transport-Security"] = "max-age=63072000; includeSubDomains"
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["X-Frame-Options"] = "DENY"
    resp.headers["Content-Security-Policy"] = "default-src 'self'"
    resp.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return resp
```

**Rate limiting**: protect login, signup, OTP, and password reset endpoints (Chapter 21 implements it; `slowapi`
is a ready-made FastAPI limiter).

---

## Common mistakes

- Fast hashes (SHA-256/MD5) for passwords.
- JWTs with no expiry, `algorithms` not pinned, or secrets in the payload.
- Checking authentication but not ownership (IDOR).
- `shell=True`, `eval`, `pickle`, `yaml.load` with user input.
- `random` for tokens; `==` for comparing secrets.
- Secrets in Git, Docker images, or logs.
- `verify=False` on HTTPS requests.

---

## Practice

1. Build `/auth/signup`, `/auth/login` (returns access + refresh tokens), `/auth/refresh` (rotates), and `/auth/logout` (revokes the refresh token) with Argon2 and PyJWT.
2. Add an ownership check to an orders endpoint and write a test proving user A can't read user B's order.
3. Write a FastAPI webhook endpoint that verifies an HMAC signature from the raw body and rejects requests older than 5 minutes.
4. Encrypt a `phone_number` column using Fernet with the key from an environment variable; support key rotation with `MultiFernet`.
5. Run `bandit` and `pip-audit` on one of your projects and fix what they report.

<details>
<summary>Solution (4, key rotation)</summary>

```python
import os
from cryptography.fernet import Fernet, MultiFernet

# FERNET_KEYS="newkey,oldkey"  (first key encrypts; all keys can decrypt)
keys = [Fernet(k) for k in os.environ.get("FERNET_KEYS", Fernet.generate_key().decode()).split(",")]
crypto = MultiFernet(keys)

def encrypt_phone(phone: str) -> str:
    return crypto.encrypt(phone.encode()).decode()

def decrypt_phone(token: str) -> str:
    return crypto.decrypt(token.encode()).decode()

def rotate(token: str) -> str:
    return crypto.rotate(token.encode()).decode()   # re-encrypt with the newest key

t = encrypt_phone("+91-99999-00000")
print(decrypt_phone(t))
```
</details>

---

## Interview check
- How should passwords be stored? Why is SHA-256 not enough? What is a salt?
- Sessions vs JWT? How do you revoke a JWT?
- What are the three parts of a JWT? Is the payload encrypted?
- HS256 vs RS256?
- What is IDOR? How do you prevent it?
- Explain XSS, CSRF, SSRF and their defenses.
- Why is `pickle.loads` on untrusted data dangerous?
- How do you verify a webhook is genuine?
- Where should secrets live?

<details>
<summary>Answers</summary>

**How should passwords be stored? Why is SHA-256 not enough? What is a salt?**
Use a slow, salted, memory-hard password hash: Argon2id (or bcrypt/scrypt). SHA-256 is designed to be fast, so attackers can test billions of guesses per second on GPUs. A salt is a random per-user value mixed into the hash so identical passwords get different hashes and precomputed rainbow tables don't work.

**Sessions vs JWT? How do you revoke a JWT?**
Sessions: the server stores state and the client holds an opaque id — easy to revoke, needs a shared store. JWT: a signed, self-contained token verified without a lookup — scales easily but is hard to revoke. Revoke JWTs with short access-token lifetimes plus refresh tokens, a denylist of `jti`s until expiry, or a per-user token version checked on use.

**What are the three parts of a JWT? Is the payload encrypted?**
Header (algorithm, type), payload (claims: `sub`, `exp`, `iat`, ...), signature — each base64url-encoded and joined by dots. The payload is only encoded, **not encrypted**: anyone can read it, so never put secrets in it. Use JWE if you need encryption.

**HS256 vs RS256?**
HS256: HMAC with one shared secret — whoever can verify can also sign, so it fits a single service. RS256 (or ES256): sign with a private key, verify with a public key (published via JWKS) — many services can verify, but only the auth server can issue tokens.

**What is IDOR? How do you prevent it?**
Insecure Direct Object Reference: the API trusts an id from the client (`/orders/124`) without checking ownership, so users can read others' data by changing the number. Prevent it with an authorization check on every access (`WHERE id=? AND user_id=?`) — random ids help but aren't a substitute.

**Explain XSS, CSRF, SSRF and their defenses.**
XSS: an attacker's script runs in your page. Defend with output escaping (template auto-escaping), a Content-Security-Policy, and `HttpOnly` cookies. CSRF: another site makes the victim's browser send authenticated requests. Defend with `SameSite` cookies, CSRF tokens, and checking `Origin`. SSRF: your server is tricked into fetching internal URLs (cloud metadata, internal services). Defend with allowlists, blocking private IP ranges after DNS resolution, and disabling redirects.

**Why is `pickle.loads` on untrusted data dangerous?**
Unpickling can call arbitrary callables (via `__reduce__`), so a crafted payload runs any code on your server — remote code execution. Only unpickle data you produced and protected (signed); use JSON for anything from outside.

**How do you verify a webhook is genuine?**
The sender signs the raw body with a shared secret (HMAC-SHA256) and sends the signature plus a timestamp in headers. Recompute the HMAC over the exact raw bytes, compare with `hmac.compare_digest` (constant-time), reject old timestamps to stop replays, and dedupe by event id.

**Where should secrets live?**
In a secret manager (AWS Secrets Manager, GCP Secret Manager, Vault) or the platform's secret store (Kubernetes Secrets), injected as environment variables or files at runtime. Never in git, images, or logs. Rotate them and grant least privilege.

</details>
