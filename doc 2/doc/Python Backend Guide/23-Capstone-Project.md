# Chapter 23 — Capstone Project: Real-Time Chat Backend

Build a working, production-shaped chat backend that uses almost every chapter of this guide:

| Feature | Chapters |
|---|---|
| FastAPI REST API with Pydantic models | 10 |
| Signup/login with Argon2 + JWT | 14 |
| SQLite (swap to Postgres) with async SQLAlchemy | 11 |
| WebSocket rooms with heartbeats and per-client queues (backpressure) | 08, 13 |
| Redis pub/sub fan-out across worker processes (optional) | 13 |
| Message history with cursor pagination | 10, 11 |
| Rate limiting per user | 21 |
| Snowflake message IDs | 21 |
| Structured logging, request IDs, health checks | 19 |
| Settings from environment | 19 |
| Tests with pytest + TestClient | 12 |
| Dockerfile + Compose | 20 |

> The architecture of a chat system at scale (storage choice, presence, delivery receipts, multi-region) is in the
> HLD guide: `Part 3/48. Chat System.pdf` and `Part 3/47. Whats APP.pdf`. This chapter is the **code** for a
> small but complete version of that design.

---

## 1. What we're building

- Users sign up and log in, receiving a JWT.
- Users create rooms and join them.
- Clients connect with `ws://host/ws/rooms/{room_id}?token=...`.
- Messages are saved to the database **before** being broadcast, each with a Snowflake ID (time-ordered).
- Clients fetch history with `GET /rooms/{id}/messages?before=<id>&limit=50`.
- On reconnect, a client sends its last seen ID and gets the missed messages over REST.
- Each user can send at most 5 messages per second (burst 10).
- Optional: run several worker processes; Redis pub/sub delivers messages across them.

```
            ┌──────────────── FastAPI app (per worker process) ─────────────────┐
 client ──► │  REST: /auth, /rooms, /rooms/{id}/messages                        │
  (HTTP)    │                                                                    │
 client ──► │  WS: /ws/rooms/{id} ─► rate limit ─► save to DB ─► Broker.publish │──► Redis pub/sub (optional)
  (WS)      │                                                   │                │        │
            │       ConnectionHub ◄── Broker.subscribe ◄────────┴────────────────│◄───────┘
            │       (room → set of Client, each with a bounded send queue)       │
            └────────────────────────────────────────────────────────────────────┘
                                         │
                                    SQLite / Postgres
```

---

## 2. Project layout

```
chat/
├── pyproject.toml
├── Dockerfile
├── compose.yaml
├── src/chat/
│   ├── __init__.py
│   ├── config.py        settings
│   ├── db.py            engine, session, models
│   ├── security.py      password hashing, JWT
│   ├── ids.py           Snowflake
│   ├── ratelimit.py     token bucket per user
│   ├── hub.py           connections, per-client queues, broker
│   ├── schemas.py       Pydantic models
│   └── main.py          app, routes, websocket
└── tests/
    └── test_chat.py
```

```toml
# pyproject.toml
[project]
name = "chat"
version = "0.1.0"
requires-python = ">=3.12"
dependencies = [
  "fastapi[standard]>=0.115",
  "sqlalchemy[asyncio]>=2.0",
  "aiosqlite>=0.20",
  "pydantic-settings>=2.4",
  "argon2-cffi>=23.1",
  "pyjwt>=2.9",
  "redis>=5.0",
  "structlog>=24.1",
]

[project.optional-dependencies]
dev = ["pytest>=8", "httpx>=0.27"]

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[tool.hatch.build.targets.wheel]
packages = ["src/chat"]
```

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
```

---

## 3. Configuration — `config.py`

```python
from functools import cache
from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="CHAT_", env_file=".env", extra="ignore")

    database_url: str = "sqlite+aiosqlite:///./chat.db"
    jwt_secret: SecretStr = SecretStr("dev-only-change-me-dev-only-change-me")
    jwt_minutes: int = 60
    redis_url: str | None = None          # set to enable cross-process fan-out
    machine_id: int = 1                   # unique per process for Snowflake IDs
    msg_rate: float = 5.0                 # messages per second per user
    msg_burst: int = 10
    max_message_len: int = 2000
    client_queue_size: int = 100


@cache
def get_settings() -> Settings:
    return Settings()
```

---

## 4. Snowflake IDs — `ids.py`

```python
import threading
import time


class Snowflake:
    EPOCH_MS = 1_704_067_200_000
    MACHINE_BITS, SEQ_BITS = 10, 12
    MAX_SEQ = (1 << SEQ_BITS) - 1

    def __init__(self, machine_id: int):
        if not 0 <= machine_id < (1 << self.MACHINE_BITS):
            raise ValueError("machine_id out of range")
        self.machine_id = machine_id
        self.last_ms = -1
        self.seq = 0
        self._lock = threading.Lock()

    def next_id(self) -> int:
        with self._lock:
            ms = int(time.time() * 1000)
            if ms < self.last_ms:
                ms = self.last_ms                      # tolerate small clock steps backwards
            if ms == self.last_ms:
                self.seq = (self.seq + 1) & self.MAX_SEQ
                if self.seq == 0:
                    while ms <= self.last_ms:
                        ms = int(time.time() * 1000)
            else:
                self.seq = 0
            self.last_ms = ms
            return ((ms - self.EPOCH_MS) << (self.MACHINE_BITS + self.SEQ_BITS)) \
                | (self.machine_id << self.SEQ_BITS) | self.seq
```

---

## 5. Database — `db.py`

```python
from collections.abc import AsyncIterator
from datetime import datetime, timezone

from sqlalchemy import BigInteger, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from chat.config import get_settings


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(default=utcnow)


class Room(Base):
    __tablename__ = "rooms"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(64), unique=True)
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"))


class Membership(Base):
    __tablename__ = "memberships"
    __table_args__ = (UniqueConstraint("room_id", "user_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    room_id: Mapped[int] = mapped_column(ForeignKey("rooms.id"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)


class Message(Base):
    __tablename__ = "messages"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=False)  # Snowflake
    room_id: Mapped[int] = mapped_column(ForeignKey("rooms.id"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    username: Mapped[str] = mapped_column(String(32))          # denormalized for fast history reads
    text: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(default=utcnow)


engine = create_async_engine(get_settings().database_url)
SessionLocal = async_sessionmaker(engine, expire_on_commit=False)


async def create_tables() -> None:
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)        # use Alembic in a real deployment


async def get_session() -> AsyncIterator[AsyncSession]:
    async with SessionLocal() as session:
        yield session
```

The `(room_id, id)` access pattern ("latest messages in a room") is served by the `room_id` index plus the
time-ordered Snowflake primary key. In Postgres you'd add a composite index `(room_id, id DESC)`.

---

## 6. Security — `security.py`

```python
import asyncio
import datetime as dt

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

from chat.config import get_settings

_ph = PasswordHasher()
ALGO = "HS256"


async def hash_password(password: str) -> str:
    return await asyncio.to_thread(_ph.hash, password)        # CPU-heavy: keep it off the event loop


async def verify_password(stored: str, password: str) -> bool:
    try:
        return await asyncio.to_thread(_ph.verify, stored, password)
    except VerifyMismatchError:
        return False


def create_token(user_id: int, username: str) -> str:
    s = get_settings()
    now = dt.datetime.now(dt.timezone.utc)
    claims = {"sub": str(user_id), "name": username, "iat": now,
              "exp": now + dt.timedelta(minutes=s.jwt_minutes)}
    return jwt.encode(claims, s.jwt_secret.get_secret_value(), algorithm=ALGO)


def decode_token(token: str) -> dict | None:
    try:
        return jwt.decode(token, get_settings().jwt_secret.get_secret_value(),
                          algorithms=[ALGO], options={"require": ["exp", "sub"]})
    except jwt.InvalidTokenError:
        return None
```

---

## 7. Rate limiting — `ratelimit.py`

```python
import time


class TokenBucket:
    __slots__ = ("capacity", "rate", "tokens", "updated")

    def __init__(self, capacity: float, rate: float):
        self.capacity, self.rate = capacity, rate
        self.tokens, self.updated = capacity, time.monotonic()

    def allow(self) -> bool:
        now = time.monotonic()
        self.tokens = min(self.capacity, self.tokens + (now - self.updated) * self.rate)
        self.updated = now
        if self.tokens >= 1:
            self.tokens -= 1
            return True
        return False


class UserRateLimiter:
    """Per-process limiter. Everything runs on one event loop, so no lock is needed.
    For a limit shared across processes, use the Redis Lua version from Chapter 21."""

    def __init__(self, capacity: float, rate: float):
        self.capacity, self.rate = capacity, rate
        self.buckets: dict[int, TokenBucket] = {}

    def allow(self, user_id: int) -> bool:
        bucket = self.buckets.get(user_id)
        if bucket is None:
            bucket = self.buckets[user_id] = TokenBucket(self.capacity, self.rate)
        return bucket.allow()
```

---

## 8. Connections and fan-out — `hub.py`

This is the heart of the real-time part:

- A `Client` wraps one WebSocket with a **bounded queue** and a **sender task**, so a slow client never blocks others (Chapter 13).
- `ConnectionHub` maps rooms to clients **in this process**.
- A `Broker` delivers each message to every process: `LocalBroker` (single process) or `RedisBroker` (many processes).

```python
import asyncio
import json
from collections import defaultdict

import structlog
from fastapi import WebSocket

log = structlog.get_logger()


class Client:
    def __init__(self, ws: WebSocket, user_id: int, username: str, queue_size: int):
        self.ws = ws
        self.user_id = user_id
        self.username = username
        self.queue: asyncio.Queue[str] = asyncio.Queue(maxsize=queue_size)
        self.sender_task: asyncio.Task | None = None

    def offer(self, data: str) -> bool:
        try:
            self.queue.put_nowait(data)
            return True
        except asyncio.QueueFull:
            return False

    async def sender(self) -> None:
        while True:
            data = await self.queue.get()
            await self.ws.send_text(data)


class ConnectionHub:
    def __init__(self):
        self.rooms: dict[int, set[Client]] = defaultdict(set)

    def add(self, room_id: int, client: Client) -> None:
        self.rooms[room_id].add(client)

    def remove(self, room_id: int, client: Client) -> None:
        clients = self.rooms.get(room_id)
        if clients is not None:
            clients.discard(client)
            if not clients:
                del self.rooms[room_id]

    def online(self, room_id: int) -> list[str]:
        return sorted({c.username for c in self.rooms.get(room_id, ())})

    def deliver_local(self, room_id: int, data: str) -> None:
        for client in list(self.rooms.get(room_id, ())):
            if not client.offer(data):
                log.warning("slow_client_disconnected", user=client.username, room=room_id)
                self.remove(room_id, client)
                if client.sender_task:
                    client.sender_task.cancel()
                asyncio.create_task(self._close(client))

    @staticmethod
    async def _close(client: Client) -> None:
        try:
            await client.ws.close(code=1013)     # "try again later"
        except Exception:
            pass


class LocalBroker:
    """Single-process fan-out."""

    def __init__(self, hub: ConnectionHub):
        self.hub = hub

    async def start(self) -> None: ...
    async def stop(self) -> None: ...

    async def publish(self, room_id: int, event: dict) -> None:
        self.hub.deliver_local(room_id, json.dumps(event))


class RedisBroker:
    """Multi-process fan-out: every process subscribes and delivers to its own local clients."""

    def __init__(self, hub: ConnectionHub, url: str):
        import redis.asyncio as redis
        self.hub = hub
        self.redis = redis.from_url(url, decode_responses=True)
        self.task: asyncio.Task | None = None

    async def start(self) -> None:
        self.task = asyncio.create_task(self._listen())

    async def stop(self) -> None:
        if self.task:
            self.task.cancel()
        await self.redis.aclose()

    async def publish(self, room_id: int, event: dict) -> None:
        await self.redis.publish(f"room:{room_id}", json.dumps(event))

    async def _listen(self) -> None:
        pubsub = self.redis.pubsub()
        await pubsub.psubscribe("room:*")
        async for msg in pubsub.listen():
            if msg["type"] == "pmessage":
                room_id = int(msg["channel"].split(":", 1)[1])
                self.hub.deliver_local(room_id, msg["data"])
```

---

## 9. API schemas — `schemas.py`

```python
from datetime import datetime
from pydantic import BaseModel, Field


class Credentials(BaseModel):
    username: str = Field(min_length=3, max_length=32, pattern=r"^[a-zA-Z0-9_]+$")
    password: str = Field(min_length=8, max_length=128)


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"


class RoomIn(BaseModel):
    name: str = Field(min_length=1, max_length=64)


class RoomOut(BaseModel):
    id: int
    name: str


class MessageOut(BaseModel):
    id: str                       # string: Snowflake IDs exceed JavaScript's safe integer range
    room_id: int
    user_id: int
    username: str
    text: str
    created_at: datetime


class MessagePage(BaseModel):
    items: list[MessageOut]
    next_before: str | None
```

---

## 10. The application — `main.py`

```python
import asyncio
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from typing import Annotated

import structlog
from fastapi import Depends, FastAPI, HTTPException, Query, Request, WebSocket, WebSocketDisconnect, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from chat.config import get_settings
from chat.db import Membership, Message, Room, SessionLocal, User, create_tables, get_session
from chat.hub import Client, ConnectionHub, LocalBroker, RedisBroker
from chat.ids import Snowflake
from chat.ratelimit import UserRateLimiter
from chat.schemas import Credentials, MessageOut, MessagePage, RoomIn, RoomOut, TokenOut
from chat.security import create_token, decode_token, hash_password, verify_password

structlog.configure(processors=[
    structlog.contextvars.merge_contextvars,
    structlog.processors.add_log_level,
    structlog.processors.TimeStamper(fmt="iso", utc=True),
    structlog.processors.JSONRenderer(),
])
log = structlog.get_logger()
settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    await create_tables()
    hub = ConnectionHub()
    app.state.hub = hub
    app.state.broker = RedisBroker(hub, settings.redis_url) if settings.redis_url else LocalBroker(hub)
    app.state.ids = Snowflake(settings.machine_id)
    app.state.limiter = UserRateLimiter(settings.msg_burst, settings.msg_rate)
    await app.state.broker.start()
    log.info("startup", broker=type(app.state.broker).__name__)
    yield
    await app.state.broker.stop()
    log.info("shutdown")


app = FastAPI(title="Chat", lifespan=lifespan)
bearer = HTTPBearer()
SessionDep = Annotated[AsyncSession, Depends(get_session)]


# ---------- middleware ----------

@app.middleware("http")
async def request_context(request: Request, call_next):
    request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
    structlog.contextvars.clear_contextvars()
    structlog.contextvars.bind_contextvars(request_id=request_id)
    response = await call_next(request)
    response.headers["X-Request-ID"] = request_id
    return response


# ---------- auth helpers ----------

def current_user(creds: Annotated[HTTPAuthorizationCredentials, Depends(bearer)]) -> dict:
    claims = decode_token(creds.credentials)
    if claims is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid token")
    return {"id": int(claims["sub"]), "username": claims["name"]}

UserDep = Annotated[dict, Depends(current_user)]


async def require_member(session: AsyncSession, room_id: int, user_id: int) -> None:
    found = await session.scalar(
        select(Membership.id).where(Membership.room_id == room_id, Membership.user_id == user_id)
    )
    if found is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "room not found")   # 404, not 403: don't leak existence


def to_out(m: Message) -> MessageOut:
    return MessageOut(id=str(m.id), room_id=m.room_id, user_id=m.user_id,
                      username=m.username, text=m.text, created_at=m.created_at)


# ---------- health ----------

@app.get("/healthz")
async def healthz():
    return {"status": "ok"}


# ---------- auth ----------

@app.post("/auth/signup", status_code=201, response_model=TokenOut)
async def signup(body: Credentials, session: SessionDep):
    user = User(username=body.username, password_hash=await hash_password(body.password))
    session.add(user)
    try:
        await session.commit()
    except IntegrityError:
        raise HTTPException(status.HTTP_409_CONFLICT, "username taken")
    log.info("user_signed_up", user_id=user.id)
    return TokenOut(access_token=create_token(user.id, user.username))


@app.post("/auth/login", response_model=TokenOut)
async def login(body: Credentials, session: SessionDep):
    user = await session.scalar(select(User).where(User.username == body.username))
    if user is None or not await verify_password(user.password_hash, body.password):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid username or password")
    return TokenOut(access_token=create_token(user.id, user.username))


# ---------- rooms ----------

@app.post("/rooms", status_code=201, response_model=RoomOut)
async def create_room(body: RoomIn, user: UserDep, session: SessionDep):
    room = Room(name=body.name, created_by=user["id"])
    session.add(room)
    try:
        await session.flush()
        session.add(Membership(room_id=room.id, user_id=user["id"]))
        await session.commit()
    except IntegrityError:
        raise HTTPException(status.HTTP_409_CONFLICT, "room name taken")
    return RoomOut(id=room.id, name=room.name)


@app.post("/rooms/{room_id}/join", status_code=204)
async def join_room(room_id: int, user: UserDep, session: SessionDep):
    if await session.get(Room, room_id) is None:
        raise HTTPException(404, "room not found")
    session.add(Membership(room_id=room_id, user_id=user["id"]))
    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()            # already a member: joining is idempotent


@app.get("/rooms/{room_id}/messages", response_model=MessagePage)
async def history(
    room_id: int, user: UserDep, session: SessionDep,
    before: str | None = None,
    after: str | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
):
    await require_member(session, room_id, user["id"])
    stmt = select(Message).where(Message.room_id == room_id)
    if after:                                     # catch-up after reconnect: oldest first
        stmt = stmt.where(Message.id > int(after)).order_by(Message.id.asc())
    else:                                         # scroll back: newest first
        if before:
            stmt = stmt.where(Message.id < int(before))
        stmt = stmt.order_by(Message.id.desc())
    rows = (await session.scalars(stmt.limit(limit))).all()
    items = [to_out(m) for m in rows]
    next_before = items[-1].id if (len(items) == limit and not after) else None
    return MessagePage(items=items, next_before=next_before)


@app.get("/rooms/{room_id}/online")
async def online(room_id: int, user: UserDep, session: SessionDep):
    await require_member(session, room_id, user["id"])
    return {"users": app.state.hub.online(room_id)}     # this process only; use Redis sets across processes


# ---------- websocket ----------

@app.websocket("/ws/rooms/{room_id}")
async def chat_ws(ws: WebSocket, room_id: int, token: str):
    claims = decode_token(token)
    if claims is None:
        await ws.close(code=1008)
        return
    user_id, username = int(claims["sub"]), claims["name"]

    async with SessionLocal() as session:
        try:
            await require_member(session, room_id, user_id)
        except HTTPException:
            await ws.close(code=1008)
            return

    await ws.accept()
    hub: ConnectionHub = app.state.hub
    broker = app.state.broker
    client = Client(ws, user_id, username, settings.client_queue_size)
    client.sender_task = asyncio.create_task(client.sender())
    hub.add(room_id, client)
    structlog.contextvars.bind_contextvars(user=username, room=room_id)
    log.info("ws_connected")
    await broker.publish(room_id, {"type": "presence", "user": username, "status": "online"})

    try:
        while True:
            data = await asyncio.wait_for(ws.receive_json(), timeout=60)   # clients send pings every ~25 s
            kind = data.get("type")
            if kind == "ping":
                client.offer('{"type":"pong"}')
                continue
            if kind != "message":
                client.offer('{"type":"error","error":"unknown type"}')
                continue
            text = str(data.get("text", "")).strip()
            if not text or len(text) > settings.max_message_len:
                client.offer('{"type":"error","error":"invalid message"}')
                continue
            if not app.state.limiter.allow(user_id):
                client.offer('{"type":"error","error":"rate limited"}')
                continue

            msg = Message(id=app.state.ids.next_id(), room_id=room_id, user_id=user_id,
                          username=username, text=text, created_at=datetime.now(timezone.utc))
            async with SessionLocal() as session:                 # persist BEFORE broadcasting
                session.add(msg)
                await session.commit()
            out = to_out(msg).model_dump(mode="json")
            await broker.publish(room_id, {"type": "message", **out, "client_id": data.get("client_id")})
    except (WebSocketDisconnect, asyncio.TimeoutError):
        pass
    except Exception:
        log.exception("ws_error")
    finally:
        hub.remove(room_id, client)
        client.sender_task.cancel()
        await broker.publish(room_id, {"type": "presence", "user": username, "status": "offline"})
        log.info("ws_disconnected")
```

Design notes:
- **Persist before broadcast**: if the process crashes after saving, the message is in history and clients get it on reconnect. If it crashes before saving, the sender gets no echo and can retry.
- `client_id` is a client-generated UUID echoed back, so the sender can match its optimistic UI message and **deduplicate retries**. For strict dedupe, store it with a unique constraint `(user_id, client_id)`.
- Ordering: Snowflake IDs are time-ordered per process; across processes clocks can differ by a few ms. Clients sort by ID. For strict per-room ordering, assign a per-room sequence (e.g. Redis `INCR room:{id}:seq`).

---

## 11. Run it

```bash
uvicorn chat.main:app --app-dir src --reload
```

Try it with a small script (`pip install websockets httpx`):

```python
# try_chat.py
import asyncio
import json

import httpx
import websockets

BASE = "http://127.0.0.1:8000"

async def main():
    async with httpx.AsyncClient(base_url=BASE) as c:
        tokens = {}
        for name in ("asha", "ravi"):
            r = await c.post("/auth/signup", json={"username": name, "password": "password123"})
            if r.status_code == 409:
                r = await c.post("/auth/login", json={"username": name, "password": "password123"})
            tokens[name] = r.json()["access_token"]

        h = {"Authorization": f"Bearer {tokens['asha']}"}
        r = await c.post("/rooms", json={"name": "general"}, headers=h)
        room_id = r.json()["id"] if r.status_code == 201 else 1
        await c.post(f"/rooms/{room_id}/join", headers={"Authorization": f"Bearer {tokens['ravi']}"})

    async def listen(name):
        async with websockets.connect(f"ws://127.0.0.1:8000/ws/rooms/{room_id}?token={tokens[name]}") as ws:
            if name == "asha":
                await asyncio.sleep(0.5)
                await ws.send(json.dumps({"type": "message", "text": "hello from asha", "client_id": "c1"}))
            for _ in range(3):
                print(name, "got", await ws.recv())

    await asyncio.gather(listen("asha"), listen("ravi"))

asyncio.run(main())
```

History:

```bash
curl -H "Authorization: Bearer $TOKEN" "localhost:8000/rooms/1/messages?limit=20"
```

---

## 12. Tests — `tests/test_chat.py`

```python
import os

os.environ["CHAT_DATABASE_URL"] = "sqlite+aiosqlite:///./test_chat.db"

import pytest
from fastapi.testclient import TestClient

from chat.main import app


@pytest.fixture(scope="module")
def client():
    if os.path.exists("test_chat.db"):
        os.remove("test_chat.db")
    with TestClient(app) as c:
        yield c
    os.remove("test_chat.db")


def signup(client, name):
    r = client.post("/auth/signup", json={"username": name, "password": "password123"})
    assert r.status_code == 201
    return {"Authorization": f"Bearer {r.json()['access_token']}"}, r.json()["access_token"]


def test_full_flow(client):
    asha_h, asha_t = signup(client, "asha")
    ravi_h, ravi_t = signup(client, "ravi")

    room = client.post("/rooms", json={"name": "general"}, headers=asha_h).json()
    assert client.post(f"/rooms/{room['id']}/join", headers=ravi_h).status_code == 204

    with client.websocket_connect(f"/ws/rooms/{room['id']}?token={ravi_t}") as ravi_ws, \
         client.websocket_connect(f"/ws/rooms/{room['id']}?token={asha_t}") as asha_ws:
        assert ravi_ws.receive_json()["type"] == "presence"    # ravi online
        assert ravi_ws.receive_json()["type"] == "presence"    # asha online
        asha_ws.receive_json()                                  # asha sees her own presence

        asha_ws.send_json({"type": "message", "text": "hi ravi"})
        msg = ravi_ws.receive_json()
        assert msg["type"] == "message" and msg["text"] == "hi ravi" and msg["username"] == "asha"

    page = client.get(f"/rooms/{room['id']}/messages", headers=ravi_h).json()
    assert [m["text"] for m in page["items"]] == ["hi ravi"]


def test_duplicate_username(client):
    r = client.post("/auth/signup", json={"username": "asha", "password": "password123"})
    assert r.status_code == 409


def test_non_member_cannot_read_history(client):
    stranger_h, _ = signup(client, "stranger")
    assert client.get("/rooms/1/messages", headers=stranger_h).status_code == 404


def test_bad_token_rejected(client):
    with pytest.raises(Exception):
        with client.websocket_connect("/ws/rooms/1?token=garbage") as ws:
            ws.receive_json()
```

```bash
pytest -q
```

---

## 13. Docker and multiple workers

```dockerfile
FROM python:3.13-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1
RUN useradd --create-home --uid 10001 app
WORKDIR /app
COPY pyproject.toml ./
COPY src/ ./src/
RUN pip install --no-cache-dir .
USER app
EXPOSE 8000
CMD ["uvicorn", "chat.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

```yaml
# compose.yaml: two API containers behind nginx would be the next step; here, two replicas share Redis + Postgres
services:
  api1:
    build: .
    ports: ["8001:8000"]
    environment:
      CHAT_REDIS_URL: redis://redis:6379/0
      CHAT_DATABASE_URL: postgresql+asyncpg://chat:chat@db:5432/chat
      CHAT_MACHINE_ID: "1"
      CHAT_JWT_SECRET: change-me-in-real-deployments-32bytes
    depends_on: [redis, db]
  api2:
    build: .
    ports: ["8002:8000"]
    environment:
      CHAT_REDIS_URL: redis://redis:6379/0
      CHAT_DATABASE_URL: postgresql+asyncpg://chat:chat@db:5432/chat
      CHAT_MACHINE_ID: "2"
      CHAT_JWT_SECRET: change-me-in-real-deployments-32bytes
    depends_on: [redis, db]
  redis:
    image: redis:7
  db:
    image: postgres:16
    environment: { POSTGRES_USER: chat, POSTGRES_PASSWORD: chat, POSTGRES_DB: chat }
```

(Add `asyncpg` to dependencies for Postgres.) Connect one user to `localhost:8001` and another to
`localhost:8002`: messages flow between them through Redis. Each container has a different `CHAT_MACHINE_ID`, so
Snowflake IDs never collide.

---

## 14. Extensions (pick any)

1. **Typing indicators**: a `{"type": "typing"}` event broadcast but not stored, throttled to one per 2 s per user.
2. **Read receipts**: store `last_read_message_id` per (user, room); expose unread counts.
3. **Presence across processes**: Redis sets `room:{id}:online` with heartbeats and expiry.
4. **Shared rate limit**: replace `UserRateLimiter` with the Redis Lua token bucket (Chapter 21).
5. **Direct messages**: rooms with exactly two members and a deterministic name (`dm:{min_id}:{max_id}`).
6. **Offline notifications**: when a mentioned user is offline, enqueue a push/email job (Celery/Arq) — idempotent by message ID.
7. **Metrics**: active connections gauge, messages/s counter, broadcast latency histogram (Chapter 19).
8. **Durable fan-out**: replace Redis pub/sub with Redis Streams or Kafka for at-least-once delivery between processes.
9. **Search**: index messages in Postgres full-text search (`tsvector`) or OpenSearch.
10. **Load test**: write a `locust` or asyncio script opening 5,000 WebSockets and measure memory and latency.

---

## What you practiced

- Async FastAPI with REST + WebSockets in the same app
- Authentication, authorization (membership checks, 404 on foreign rooms)
- Persistence with async SQLAlchemy and cursor pagination
- Backpressure with bounded per-client queues
- Horizontal scaling with pub/sub
- Distributed ID generation
- Rate limiting
- Structured logging, health checks, configuration
- Testing REST and WebSocket flows
- Containerization

Explain this project in interviews: why persist before broadcasting, how you scale WebSockets, what happens with
slow clients, how reconnect + catch-up works, and what you'd change at 10 million users (see the HLD chat PDFs).
