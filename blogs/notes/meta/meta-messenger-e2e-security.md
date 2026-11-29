# Building end-to-end security for Messenger — Explained

> **Source:** [Building end-to-end security for Messenger](https://engineering.fb.com/2023/12/06/security/building-end-to-end-security-for-messenger/) · Meta · 2023-12-06
> **Concept:** 12-payments-fraud-and-security
> **Related sources used:** [Messenger End-to-End Encryption Overview (v1, PDF)](https://engineering.fb.com/wp-content/uploads/2023/12/MessengerEnd-to-EndEncryptionOverview_12-6-2023.pdf), [The Labyrinth Encrypted Message Storage Protocol (v1, PDF)](https://engineering.fb.com/wp-content/uploads/2023/12/TheLabyrinthEncryptedMessageStorageProtocol_12-6-2023.pdf)
> **Access notes:** All sources fetched successfully.
> **Reading time:** ~70 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Meta says it has begun upgrading “personal conversations on Messenger” so they use **end-to-end encryption (E2EE)** by default. The goal is that only the sender and intended recipients can read messages, and that recipients can be sure messages are from an authentic sender.

📄 From the source: Meta frames this as a long-running effort that accelerated after a 2019 product vision statement. The hard part wasn’t only “turn on encryption,” but **rebuilding large parts of Messenger’s application protocols** so privacy/security improve *without* losing core product functionality.

📄 From the source: Meta points out it already shipped an E2EE mode in 2016 (“Secret Conversations”), and that rolling E2EE out broadly taught them a lot about design, safety, and operations at scale.

📄 From the source: The post says “meaningful E2EE” is broader than just encrypting bytes. Meta breaks its approach into **eight overlapping concepts**, which together are meant to make E2EE credible for real-world users:

1. 📄 From the source: **Confidentiality in transit** — message contents are securely transmitted between devices, building on well-studied protocols (Meta cites Signal and IETF MLS).
2. 📄 From the source: **Confidentiality in storage** — users can still access history across devices even if messages are stored on Meta’s servers, while remaining unreadable to Meta (keys under user control).
3. 📄 From the source: **Control over endpoints** — users should be able to see/verify/manage which devices are “the ends” receiving messages, and notice device-set changes.
4. 📄 From the source: **Private feature designs** — features must work device-to-device without server-side access to content (hard for legacy server-side features).
5. 📄 From the source: **Logging limitations** — telemetry/debugging must not accidentally leak message content back to Meta.
6. 📄 From the source: **Application security** — E2EE makes some provider defenses harder and expands the threat model to include the provider; Meta mentions memory safety work and bug bounty coverage.
7. 📄 From the source: **Being deliberate about what’s protected** — “message content” has gray areas in rich apps; Meta emphasizes setting boundaries and user expectations.
8. 📄 From the source: **Third-party scrutiny** — E2EE should be verifiable externally, so Meta publishes technical papers, documents properties, runs bug bounties, consults external experts, and supports Code Verify for web E2EE.

📄 From the source: Implementation-wise, Meta says its strategy was to build on learnings from WhatsApp and Secret Conversations, then tackle Messenger-specific problems iteratively.

📄 From the source: The post calls out four particularly hard technical challenges:

- 📄 From the source: **Multi-device** — Messenger’s account model (username/password logins, many devices including web) differs from WhatsApp’s model (historically anchored to a primary device). Meta says it adopted the Secret Conversations multi-device model and made it work for all users.
- 📄 From the source: **Feature support** — many Messenger features had to be rebuilt or redesigned to preserve privacy. Meta gives one concrete example: using **OHAI** and **Anonymous Credentials** so people can search Meta’s first-party sticker library without revealing to Meta who is sending which stickers.
- 📄 From the source: **Message history** — Messenger historically relies on server-side history with small on-device caches. Meta says it didn’t want to force all users into full device-side storage, so it designed **Labyrinth**, a new encrypted storage system: ciphertexts live on Meta servers and are loaded on demand; it supports multi-device and key rotation when clients are removed.
- 📄 From the source: **Web support** — E2EE on the web has different constraints than native apps; web usage patterns (devices added/removed frequently) also make multi-device more complex.

📄 From the source: To make scrutiny easier, Meta says it’s publishing **two technical whitepapers**:

- 📄 From the source: A “Messenger end-to-end encryption” whitepaper (core cryptographic protocol for transmitting messages).
- 📄 From the source: A “Labyrinth encrypted storage protocol” whitepaper (end-to-end encrypting stored history across a user’s devices).

📄 From the source: The post also points to other publications (safety, security principles, a human-rights impact assessment, Code Verify).

📄 From the source: Finally, Meta says the journey isn’t done: default E2EE is launching globally for **1:1 Messenger messages**, while group messaging remains in testing; Instagram is testing disappearing messages (24h expiry) that reuse this E2EE infrastructure.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
| --- | --- |
| End-to-end encryption (E2EE) | Only endpoints (users’ devices) hold the keys needed to decrypt content; the server relays and stores ciphertext but shouldn’t learn plaintext. |
| Confidentiality in transit | Protecting message content while it travels across the network, even if the network/server is untrusted. |
| Confidentiality in storage | Protecting stored message history (often on servers) so the provider can’t read it, while still letting users restore across devices. |
| Endpoints | The set of devices that are authorized to send/receive/decrypt messages for an account. |
| Client-fanout | A sender device encrypts and sends the “same logical message” separately to each recipient device (and to the sender’s other devices). |
| Server-side fanout | The sender uploads one ciphertext to the server, and the server distributes it to all recipients (common in group messaging). |
| Signal Protocol | Widely used E2EE protocol family using X3DH + Double Ratchet to get forward secrecy and post-compromise security for 1:1 chats. |
| X3DH | “Extended Triple Diffie-Hellman,” a session setup method using identity keys + prekeys so sessions can start while the recipient is offline. |
| Double Ratchet | A key evolution scheme that combines a symmetric-key “hash ratchet” per message with an occasional Diffie-Hellman ratchet for recovery after compromise. |
| Identity Key | Long-term Curve25519 (X25519) key pair per device, used to identify devices and authenticate session setup. |
| Signed Pre Key | Medium-term prekey signed by the identity key; helps bootstrap sessions and is rotated periodically. |
| One-Time Pre Key | Short-lived prekey consumed once during session setup, improving security for offline setup. |
| Curve25519 / X25519 | Elliptic curve (and a DH function) commonly used for fast, safe ECDH key agreement. |
| ECDH | Elliptic Curve Diffie-Hellman, producing a shared secret from one party’s private key and the other’s public key. |
| HKDF | Key derivation function that expands shared secrets into multiple keys with context separation. |
| HMAC-SHA256 | A keyed hash used for message authentication and as a PRF to derive new keys from old ones. |
| AES-256-CBC | Block cipher mode used (in the cited overview) to encrypt message bodies, paired with HMAC for integrity. |
| Message Key | Per-message symmetric key material derived from a chain key; designed to be ephemeral and not reconstructible after use. |
| Chain Key | Evolves forward with each message, yielding message keys; supports out-of-order delivery by caching derived keys. |
| Root Key | Higher-level secret used to derive new chain keys when a DH ratchet step happens. |
| Forward secrecy | Compromise of current keys should not reveal past messages. |
| Post-compromise security | After a compromise, future DH ratchets help “heal” the session so future messages become secure again. |
| Key verification | User-facing checks (often via comparing fingerprints/QR codes) to detect man-in-the-middle or split-view attacks. |
| Encrypt journal | Sender-side record used to decide whether a “retry receipt” is eligible for re-encryption without weakening security. |
| Sender-side backfill | Mechanism for certain control messages to be resent if the sender’s device list was stale and missed valid devices. |
| Franking | Abuse-reporting mechanism that lets a recipient prove to Meta that content originated from a sender device, without Meta seeing content unless a user reports it. |
| Franking tag (TF) | HMAC value computed by the sender over a serialized message that includes a nonce; sent to Meta with ciphertext. |
| Reporting tag (RF) | Meta-generated HMAC over TF and context, used to validate user-submitted abuse reports. |
| WebRTC | Real-time communication stack used for voice/video calls; negotiates connections and transports media. |
| SRTP | Secure RTP, encrypting audio/video packet payloads; sufficient for 1:1 E2EE calls when the key is only known to the two endpoints. |
| SFU | Selective Forwarding Unit; a server that routes media streams for group calls (clients connect to the SFU). |
| SFrame | End-to-end media frame encryption scheme layered on top of SRTP to get E2EE even when SFU sees/rewrites transport metadata. |
| Labyrinth | Meta’s encrypted message storage protocol for cloud-stored message history that remains decryptable only by user-controlled keys. |
| Epoch | Labyrinth time period with a shared epoch root key; supports key rotation when devices are revoked. |
| Epoch root key | Secret shared among enrolled devices; used to derive per-thread message storage keys for that epoch. |
| Epoch rotation | Moving to a new epoch root key so revoked devices can’t decrypt new stored messages (“post-revocation secrecy”). |
| AES-GCM-Extended | Labyrinth’s construction using a 28-byte nonce to derive a subkey/subnonce then run AES-GCM, meant to reduce nonce-reuse risk. |
| PADMÉ | Padding scheme to reduce information leakage from ciphertext length while keeping overhead moderate (the paper cites ~12% max). |
| Labyrinth HPKE | Labyrinth’s hybrid public-key encryption scheme to send epoch entropy to devices with authentication + a pre-shared key. |
| ORF (Oblivious Revocable Function) | Client+server PRF construction used to index attachment indirection objects while reducing linkability; server can revoke by deleting its secret. |
| Recovery code | 40-character user-facing code used to decrypt a “virtual device” bundle enabling new device enrollment into Labyrinth. |
| Virtual device | A set of keys treated like a device by the protocol (read-only) to enable recovery / enrollment flows. |
| Backup Key Vault | System (cited by Labyrinth) that stores recovery codes, using PINs to authenticate, with rate limiting (e.g., 10 guesses) to prevent brute force. |
| Attachment unlinkability | Goal that stored attachments can’t be linked to specific users/messages from stored data alone (stronger than encrypting bytes). |
| Split-view attack | Provider (or attacker) shows different device lists/keys to different participants to mount undetectable interception unless verification exists. |

## TL;DR (5 bullets max)

- **Meta is rolling out default E2EE for 1:1 Messenger chats**, aiming for both confidentiality and authenticity (no provider-forged messages).
- **The hard parts are multi-device, web, and history**: Messenger wants “messages available everywhere” while keeping content keys under user control.
- **In transit, Meta builds on Signal** (X3DH + ratchets) plus a client-fanout model to encrypt separately per device.
- **For cloud history, Meta proposes Labyrinth**: encrypted server-side storage with epochs and (eventual) key rotation on device revocation.
- **They publish protocol whitepapers and name known gaps** (e.g., incomplete epoch rotation at the time of publication) to support third-party scrutiny.

## 1. Prerequisites — concepts you need first

### E2EE threat model (who can see what)

🧠 Engineering knowledge: In E2EE, the server is assumed to be able to see metadata (who talks to whom, when, device changes) but **not** plaintext content unless a user chooses to reveal it (e.g., abuse reporting). The key question is: “If the server database leaks, do attackers get readable messages?”

Worked example: Alice sends “Meet at 5” to Bob.
- Without E2EE: server stores plaintext or holds decryption keys → database leak reveals message.
- With E2EE: server stores `ciphertext = Encrypt(k_ab, "Meet at 5")` and does not know `k_ab` → leak reveals ciphertext only.

### Public-key session setup (ECDH) in one screen

🧠 Engineering knowledge: ECDH lets two devices agree on a shared secret without sending the secret over the network.

Worked example (toy): Device A has private \(a\), public \(A=g^a\). Device B has private \(b\), public \(B=g^b\).
- A computes \(s = B^a = g^{ab}\)
- B computes \(s = A^b = g^{ab}\)
Same \(s\), different inputs. Real systems use X25519, not toy exponentiation.

### KDFs and “context strings” (why HKDF matters)

🧠 Engineering knowledge: After ECDH you get a blob of bytes. You should not reuse that blob directly as “the AES key everywhere.” Instead you run HKDF with an **info/context** string so different uses get different keys.

Worked example:
- `shared_secret = ECDH(...)`
- `root_key = HKDF(shared_secret, info="root")`
- `msg_key = HKDF(root_key, info="message:42")`
If you later add attachment encryption, you can derive `att_key = HKDF(root_key, info="attachment:blob123")` without key reuse.

### AEAD vs “Encrypt-then-MAC”

🧠 Engineering knowledge: You need confidentiality (encryption) *and* integrity (detect tampering).
- AEAD (e.g., AES-GCM) does both in one construction.
- Encrypt-then-MAC does `cipher = AES-CBC(key1, plaintext)` and `tag = HMAC(key2, cipher)`.

Worked example: If an attacker flips a bit in `cipher`, integrity should fail so the app does not show corrupted plaintext.

📄 From the related source (Messenger overview): The described 1:1 message encryption uses **AES-256-CBC** with a per-message HMAC-SHA256 key inside an 80-byte “message key.”

### Ratchets (why keys must change per message)

🧠 Engineering knowledge: If a long-term key encrypts many messages, compromise is catastrophic. Ratchets make keys change so compromise has limited blast radius.

Worked example (simplified hash ratchet):
- Start with `chain_key_0`
- For message i: `msg_key_i = HMAC(chain_key_i, 0x01)` and `chain_key_{i+1} = HMAC(chain_key_i, 0x02)`
If you later lose `chain_key_7`, you still can’t compute `msg_key_3` (past messages).

📄 From the related source (Messenger overview): This exact `0x01/0x02` HMAC update is described for message keys and chain keys.

### Multi-device means “one user = many cryptographic identities”

🧠 Engineering knowledge: In a multi-device world, “Bob” is not one key. Bob is a set of devices \(D_B = \{B_1, B_2, ...\}\), each with its own identity key. A secure system must prevent a newly-added (or attacker-added) device from silently receiving messages.

Worked example: Alice’s sender device must encrypt separately to `BobPhone` and `BobLaptop`, and Alice should be alerted if `BobNewWebSession` appears unexpectedly.

### Cloud message history changes the game

🧠 Engineering knowledge: If you store only on devices, new devices can’t restore history unless another device copies it. If you store on the server, the server must not hold decryption keys.

Worked example: With server storage, you want:
- Server stores `ciphertext_history`
- User devices store or can recover `history_keys`
The tricky part is revocation: if Bob removes `BobOldLaptop`, it should not decrypt *newly stored* messages even if it still has old keys cached.

📄 From the related source (Labyrinth): Labyrinth’s explicit goal is “post-revocation message secrecy” for stored history.

## 2. The problem

📄 From the source: Messenger wants to provide E2EE by default while preserving features users expect: multi-device access, message history available on demand, web support, and rich feature set.

📄 From the source: The legacy architecture relied heavily on **server-side processing and server-side message history**, which conflicts with E2EE because servers should not see plaintext.

🧠 Engineering knowledge: Turning on E2EE for a mature messaging app forces you to answer hard questions:

- What’s the “end”? (Which devices count, how do you add/remove them, and how do users verify?)
- How do you do “features” that used to be server-side (search, stickers, previews, spam/abuse response)?
- How do you operate at scale without leaking content in logs/telemetry?
- How do you keep reliability high (retries, ordering, large attachments) when ciphertexts are opaque?
- How do you support web sessions that are ephemeral and easy to compromise compared to hardware-backed mobile key storage?

📄 From the related source (Messenger overview): The protocol they describe uses **client-fanout**, meaning every message is encrypted per-device. That amplifies compute/network overhead and adds correctness challenges (device list staleness, retries, sender-side backfill).

📄 From the related source (Labyrinth): For storage, Meta wanted server-side history but with user-controlled keys, plus revocation semantics that a “naive encrypted storage with one un-rotatable secret” can’t provide.

## 3. The solution at a glance

```mermaid
flowchart LR
  subgraph Client["User devices (endpoints)"]
    A1["AlicePhone"]
    A2["AliceWeb"]
    B1["BobPhone"]
    B2["BobLaptop"]
  end

  subgraph Meta["Meta services (untrusted for content)"]
    KS["Key material service\n(prekey bundles, device registry)"]
    MSG["Messaging relay\n(chat servers)"]
    BS["Blob store / CDN\n(attachments ciphertext)"]
    LM["Labyrinth metastore\n(protocol state)"]
    LDB["Labyrinth mailbox DB\n(ciphertext rows)"]
  end

  A1 -->|"fetch device keys"| KS
  A1 -->|"ciphertexts per device (client-fanout)"| MSG
  MSG -->|"deliver ciphertexts"| B1
  MSG -->|"deliver ciphertexts"| B2
  A1 -->|"upload encrypted attachment"| BS
  B1 -->|"download encrypted attachment"| BS

  A1 -->|"upload encrypted history rows"| LDB
  A1 -->|"epoch / device protocol data"| LM
  B2 -->|"load ciphertext history rows"| LDB
  B2 -->|"epoch / device protocol data"| LM
```

📄 From the source: Meta’s high-level plan is to (1) use E2EE protocols for message transport confidentiality/authenticity, (2) redesign features to work without server plaintext, (3) constrain logging/telemetry, and (4) publish designs for external scrutiny.

📄 From the related sources: Concretely, the transport design is based on Signal-style session setup + ratcheting with **client-fanout** for multi-device. The storage design is **Labyrinth**, where clients encrypt message history into a structured server-side DB and manage device enrollment and key rotation via epochs.

## 4. How it works — step by step

We’ll trace one running example end-to-end:

💭 Assumption / hypothetical: Alice has two devices `A_phone` and `A_web`. Bob has `B_phone` and later adds `B_laptop`. They chat in a 1:1 thread `thread_id = bob_user_id` (Labyrinth’s canonical-thread convention). Alice sends:

- Text message: `"Flight lands 17:05"`
- Attachment: photo `img_001.jpg`

### 4.1 Session setup (Alice encrypts to each Bob device)

📄 From the related source (Messenger overview): At registration, each device uploads public keys (Identity Key, Signed Pre Key, batch of One-Time Pre Keys) to the server, enabling offline session setup.

📄 From the related source (Messenger overview): To send a 1:1 message, Alice’s device establishes a pairwise session with **each recipient device**, and also with Alice’s other devices.

```mermaid
sequenceDiagram
  participant A as AlicePhone
  participant KS as KeyService
  participant B1 as BobPhone

  A->>KS: Request BobPhone prekey bundle
  KS-->>A: Identity key, signed prekey, one-time prekey (if available)
  A->>A: Run X3DH to derive root and chain keys
  A->>B1: Send ciphertext with session-setup header (ephemeral + identity info)
  B1->>B1: Derive matching session keys, delete one-time prekey
  B1-->>A: Reply message triggers DH ratchet step
```

🧠 Engineering knowledge: In practice, Alice repeats this per-device: encrypt separately for `B_phone` and `B_laptop` once it exists, because each device has its own identity key and session state.

### 4.2 Message encryption (per message, per device)

📄 From the related source (Messenger overview): Once a session exists, messages are encrypted with a per-message “Message Key” derived from a Chain Key. The chain advances every message via HMAC steps.

Worked example (structure, not real bytes):
- Before sending message #100 from AlicePhone → BobPhone, AlicePhone has `chain_key_send`.
- Derive per-message key material:
  - `msg_key = HMAC(chain_key_send, 0x01)`
  - `chain_key_send = HMAC(chain_key_send, 0x02)` (advance)
- Encrypt plaintext using `msg_key` components:
  - `aes_key (32 bytes)`, `hmac_key (32 bytes)`, `iv (16 bytes)`

Result: one ciphertext for BobPhone, another ciphertext for BobLaptop, and (often) another ciphertext for AliceWeb so Alice can read her own sent message on that device.

### 4.3 Attachment encryption and retrieval

📄 From the related source (Messenger overview): Attachments are encrypted with an ephemeral `media_key`. The sender uploads ciphertext to a blob store and sends the `media_key` + hash + pointer in an encrypted message.

Worked example payload inside the encrypted chat message:
```text
{
  "type": "attachment_pointer",
  "blob_id": "cdn://.../abc123",
  "media_key": "<32 bytes>",
  "blob_sha256": "<32 bytes>"
}
```

BobPhone:
- decrypts the pointer message
- downloads ciphertext blob from CDN
- verifies `HMAC` and `SHA-256` hash
- decrypts `img_001.jpg`

### 4.4 Cloud message history with Labyrinth (store, load, revoke)

📄 From the source: Messenger historically stored message history server-side; Meta says it designed Labyrinth so ciphertexts can still be stored server-side and loaded on demand, with key rotation when devices are removed.

📄 From the related source (Labyrinth): Stored messages are rows like:
`(inbox_id, thread_id, message_id, timestamp, encrypted_message_data, epoch_id, version)`

Worked example (saving message history):
- AlicePhone knows current `epochRootKey` for her mailbox.
- It derives a per-thread `messageKey = KDF(epochRootKey, info="...thread_id...")`
- It encrypts `message_data` (which includes the E2EE message ciphertexts and metadata needed for clients) into `encrypted_message_data`
- Uploads row to the mailbox DB

Revocation example:
- Bob revokes `B_laptop` from his account.
- Labyrinth’s goal is to rotate epochs so new stored messages are encrypted under a new epoch root key unknown to revoked devices.

## 5. Deep dive — internals

### 5.1 Transport E2EE: device keys, X3DH, ratchets

In simple terms: Each device publishes a prekey bundle so others can start sessions while it’s offline, then a ratchet evolves keys so past and future messages stay safe under compromise.

📄 From the related source (Messenger overview): Devices upload an Identity Key, a Signed Pre Key, and a batch of One-Time Pre Keys. Sessions are bootstrapped with X3DH and then use a ratchet where message keys derive from chain keys via HMAC.

Worked example (what exists, where):

| Key material | Stored on device | Public on server | Purpose |
| --- | --- | --- | --- |
| Identity Key (IK) | Yes | Yes | Stable device identity for verification |
| Signed Pre Key (SPK) | Yes | Yes (+ signature) | Offline session setup with authentication |
| One-Time Pre Keys | Yes | Yes (batch) | Extra DH term when available |
| Ephemeral (per session/ratchet) | Yes | Sometimes in headers | Freshness for setup and DH ratchets |

Worked example (pseudocode shape):

```text
ms = ECDH(I_A, S_B) || ECDH(E_A, I_B) || ECDH(E_A, S_B) || (ECDH(E_A, O_B)?)
(RK, CK) = HKDF(ms)
msg_key  = HMAC(CK, 0x01)
CK_next  = HMAC(CK, 0x02)
```

### 5.2 Multi-device delivery: client-fanout, retries, backfill

In simple terms: A “message” becomes many ciphertexts (one per destination device), so you need careful handling of device lists, retries, and “control messages” that must apply everywhere.

📄 From the related source (Messenger overview): Messenger uses client-fanout for 1:1 messages. It also describes retry receipts gated by an “encrypt journal,” and sender-side backfill for specific control messages when device lists were stale.

Worked example (fanout counts):

| Alice other devices \(d_A\) | Bob devices \(d_B\) | Ciphertexts per logical message \(\approx d_A + d_B\) |
| --- | --- | --- |
| 0 | 1 | 1 |
| 1 | 2 | 3 |
| 2 | 6 | 8 |

Worked example (retry/backfill control flow):

```mermaid
sequenceDiagram
  participant R as RecipientDevice
  participant S as SenderDevice
  participant M as Server

  R->>S: Retry receipt (message_id, device_id)
  S->>S: Check encrypt journal gates (age, retries, identity version)
  S-->>R: Resend ciphertext if eligible
  S->>M: Send control msg + hash(dest_devices)
  M-->>S: Hash mismatch, refresh device list
  S->>M: Resend control msg to newly discovered devices
```

### 5.3 Groups and calling: sender keys, SFU + SFrame

In simple terms: Groups amortize encryption cost using per-sender “sender keys,” while group calls need a media E2EE layer because an SFU relays packets.

📄 From the related source (Messenger overview): It describes Signal-style sender keys for groups (server-side fanout) and SFrame for group calling layered over SRTP/WebRTC.

Worked example (steady-state group message):

```mermaid
flowchart LR
  A["Alice device"] -->|"Encrypt once with SenderKey_A"| C["Group ciphertext + signature"]
  C -->|"upload"| S["Server"]
  S -->|"fan out"| B["Bob device"]
  S -->|"fan out"| D["Carol device"]
```

### 5.4 Attachments and abuse reporting: media keys, franking

In simple terms: Large files are encrypted once and shared by pointer, and abuse reporting uses tags so Meta can validate origin only when a user reports.

📄 From the related source (Messenger overview): Attachments use an ephemeral media key; the pointer (including media key and hash) is sent inside an encrypted message. It also describes franking tags `TF/RF` for abuse reporting.

Worked example (attachment pointer flow):

```mermaid
flowchart LR
  A["Sender"] -->|"Encrypt blob with media_key"| X["Ciphertext blob"]
  X -->|"Upload"| CDN["CDN / blob store"]
  A -->|"Encrypted pointer:\n(blob_id, media_key, sha256)"| R["Message relay"]
  R -->|"Deliver"| B["Recipient"]
  B -->|"Download + decrypt"| CDN
```

Worked example (franking at a glance):

| Value | Computed by | Keyed with | Used for |
| --- | --- | --- | --- |
| `TF = HMAC(NF, M)` | Sender | `NF` (nonce) | Binds tags to reported plaintext `M` |
| `RF = HMAC(KF, TF || context)` | Meta | `KF` (Meta secret) | Lets Meta validate reports |

### 5.5 Labyrinth storage: encrypted rows + padding

In simple terms: Clients encrypt message history into a queryable server-side table; servers can index by inbox/thread/time but shouldn’t learn message content.

📄 From the related source (Labyrinth): Stored messages are rows like `(inbox_id, thread_id, message_id, timestamp, encrypted_message_data, epoch_id, version)`, and clients derive per-thread keys from an epoch root key.

```mermaid
flowchart TD
  D["Device"] -->|"store/load encrypted rows"| DB["Mailbox DB\n(indexed by inbox/thread/time)"]
  D -->|"epoch + device protocol state"| MS["Metastore\n(epoch IDs, device pubs, proofs)"]
```

Worked example (row encryption shape):

```text
messageKey = KDF(epochRootKey, info="...epochSequenceID...cipher_version...threadId...")
encrypted_message_data = ENC(messageKey, aad="message_thread_<thread_id>", padded_message_data)
```

📄 From the related source (Labyrinth): Labyrinth uses PADMÉ padding (with bounded overhead) to reduce length leakage.

### 5.6 Labyrinth epochs: enrollment, revocation, HPKE distribution

In simple terms: Devices share an epoch root key; when devices are removed, new epochs should exclude them by rotating secrets and distributing fresh entropy only to enrolled devices.

📄 From the related source (Labyrinth): Epochs carry membership proofs (MACs), and they define “Labyrinth HPKE” to distribute epoch entropy to devices using X25519 + AES-GCM-256 with HKDF-derived keys.

```mermaid
flowchart LR
  E0["Epoch 0\nrootKey_0"] -->|"entropy + chaining"| E1["Epoch 1\nrootKey_1"]
  E1 -->|"entropy + chaining"| E2["Epoch 2\nrootKey_2"]
```

Worked example (device public keys the server stores):

| Public key | Why server needs it |
| --- | --- |
| `deviceKeyPub` | Verify signatures on device metadata |
| `epochStorageKeyPub` | Encrypt epoch entropy to the device |
| `epochStorageAuthKeyPub` | Bind/authenticate the sender in HPKE |

### 5.7 Recovery and unlinkability: recovery codes, virtual devices, ORF

In simple terms: Recovery flows must let new devices rejoin without Meta learning content keys, and attachment indexing aims to reduce linkability from stored data.

📄 From the related source (Labyrinth): Recovery codes are 40 characters with error correction. A recovery-code-derived key decrypts a “virtual device” bundle that can help a new device enroll. Attachment unlinkability uses an ORF indirection scheme.

Worked example (recovery methods are different threat models):

| Recovery method (from paper) | Convenience | Primary risk |
| --- | --- | --- |
| User-managed recovery code | Medium | Theft / phishing |
| PIN + Backup Key Vault | High | Guessing (mitigated by rate limits) |
| iCloud/Google Drive storage | High | Cloud account compromise |

```mermaid
flowchart LR
  D["Device"] -->|"ORF input"| C["Client map\n(* client scalar)"]
  C -->|"blinded id"| S["Server map\n(* server scalar)"]
  S -->|"mapped id"| Store["Indirection store\n(opaque keys)"]
  Store -->|"indirection object"| D
```

### 5.8 Limitations and caveats (as published)

In simple terms: The Labyrinth paper lists concrete gaps where a malicious server or incomplete implementation can weaken revocation and unlinkability guarantees.

📄 From the related source (Labyrinth): Known limitations include epoch integrity (server truncation/rollback) and membership enumeration. Implementation caveats include incomplete epoch rotation on removal (at publication) and ORF client keys being accessible to the server.

| Item | Why it matters |
| --- | --- |
| Epoch integrity | A restoring device might accept a truncated epoch chain |
| Membership enumeration | Server could show different device sets (split-view risk) |
| Rotation not implemented (at publication) | Revocation semantics weaker until rotation ships |
| ORF client keys accessible to server | Unlinkability weaker against a malicious server |

## 6. Scaling & performance math

💭 Assumption / hypothetical: Consider a peak where a user sends 30 messages/day, and the average recipient has 1.5 devices (phone + occasional web). Also assume 10% of users have 4 devices, and those heavy users drive support tickets.

### Client-fanout cost for 1:1

📄 From the related source (Messenger overview): Sender encrypts N times for N destination devices.

Math (sender-side encryptions per logical message):
- Let \(d_A\) be Alice’s other devices that should receive the message (e.g., 1).
- Let \(d_B\) be Bob’s devices (e.g., 2).
- Encryptions per logical message \(\approx d_A + d_B\).

Example:
- \(d_A=1\), \(d_B=2\) → 3 encryptions per message.
- For a power user with \(d_B=6\), \(d_A=2\) → 8 encryptions per message.

Real bottleneck:
- 🧠 Engineering knowledge: Not the AES/HMAC itself; it’s *state management* and *network overhead* (many small ciphertext deliveries, retries, device list freshness, and UI state).

### Group messaging cost

📄 From the related source (Messenger overview): Once sender keys are established, sender uploads one ciphertext and server fans out.

Cost:
- Setup: distributing sender key is \(O(\#devices)\) 1:1 encryptions.
- Steady state: per message is \(O(1)\) encryptions + one server upload.

Tradeoff:
- 🧠 Engineering knowledge: Membership churn forces sender key resets, increasing setup costs and edge-case complexity.

### Labyrinth storage overhead

📄 From the related source (Labyrinth): Padding overhead up to ~12% (PADMÉ).

💭 Assumption / hypothetical: If average encrypted_message_data is 500 bytes, padding might add up to 60 bytes on average (varies with size distribution), plus nonce/tag overhead depending on cipher.

Operational bottlenecks:
- 🧠 Engineering knowledge: query patterns (thread scrolling), cache hit rates, and “cold start” restore flows dominate perceived latency more than crypto itself.

### Device revocation and epoch rotation

📄 From the related source (Labyrinth): Epoch rotation requires distributing new epoch entropy to all enrolled devices.

💭 Assumption / hypothetical: If a mailbox has \(n\) devices and epoch entropy must be individually encrypted to each, rotation is \(O(n)\) encrypted payloads. For \(n=8\), that’s manageable, but it becomes painful when web sessions inflate device counts unless you have policies to expire old devices.

## 7. Design decisions & alternatives

### Server-side history vs device-only history

| Choice | Pros | Cons | When it wins |
| --- | --- | --- | --- |
| Device-only storage (no cloud history) | Simple security story; no server ciphertext DB | Hard new-device restore; users lose history when devices lost | Small apps, power-user audience, “security-first” UX acceptable |
| Cloud ciphertext storage with one static user key | Easy restore; simple design | Weak revocation: removed devices can keep decrypting new uploads if they retain the key | If you don’t need post-revocation secrecy |
| Cloud ciphertext storage with rotating epochs (Labyrinth) | Stronger revocation semantics; supports multi-device + restore | Complex protocol; hard to reason about; new failure modes (epoch integrity, membership enumeration) | Large-scale consumer apps where usability demands cloud history |

### Multi-device models

| Model | How it works | Tradeoffs |
| --- | --- | --- |
| Primary device anchors others | Primary device cryptographically authorizes companions | Strong control but fails when primary is absent; harder for “web-first” usage |
| Account-centric device registry + client-fanout | Devices registered to account; sender encrypts per device | Better for username/password login patterns but increases fanout overhead and device-list complexity |

📄 From the source: Meta says it adopted the Secret Conversations multi-device model (account-centric) rather than WhatsApp’s primary-device style.

### Message encryption construction

📄 From the related source (Messenger overview): Uses AES-256-CBC + HMAC per message key.

🧠 Engineering knowledge: Many modern designs prefer AEAD (AES-GCM, ChaCha20-Poly1305) for simplicity and misuse resistance, but migrating crypto in a huge codebase is slow. The important thing is “confidentiality + integrity + correct key/nonce handling,” not the brand name of the cipher.

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
| --- | --- | --- | --- | --- |
| Recipient can’t decrypt a message | Client detects MAC/auth failure or parse failure | Message missing on one device; user confusion | 📄 Retry receipts + sender encrypt journal; resend ciphertext | Strong session-state management; disk corruption checks; bounded retries |
| Device list stale (missed devices) | Server compares hashes and signals mismatch | Some devices miss messages/control actions | 📄 Sender-side backfill for certain control messages | Faster device-list sync; clearer user UI for device changes |
| One-time prekeys exhausted | Session setup response lacks OTPK | Slightly weaker initial setup security | Proceed without OTPK (per spec) | Ensure clients replenish prekeys reliably |
| Attachment blob unavailable | CDN error / TTL expired | Image/video fails to load | Re-request pointer; re-upload if needed | Longer TTLs; redundancy; background retries |
| Abuse report forgery attempts | Meta RF validation fails | False reports rejected | Drop report | Secure KF handling; rotation; client-side validation of TF structure |
| Recovery code stolen | Unusual device appears; security alerts | Attacker can enroll device and read history | Revoke device + rotate epoch; revoke virtual device | Encourage safer recovery methods; protect cloud backups; rate-limit PIN flows |
| Malicious server truncates epochs (Labyrinth epoch integrity) | Hard; may require client-side freshness checks | Post-revocation secrecy can fail under collusion | 📄 From Labyrinth: needs mitigation informing new devices of latest epoch | Add epoch “latest commit” proofs; transparency mechanisms (design work) |
| Server hides some devices (membership enumeration) | User may notice mismatched device lists | Split-view risk and weaker user verifiability | Device verification UI | Make device membership globally consistent; audit logs; key transparency-style proofs |

## 9. Critical evaluation

- **Strong: explicit decomposition of E2EE into eight concepts.**  
  📄 From the source: Meta makes “logging limitations,” “endpoint control,” and “third-party scrutiny” first-class topics, which is realistic for large-scale E2EE.

- **Strong: concrete protocol transparency, including warts.**  
  📄 From the related sources: Both whitepapers clearly say designs may evolve, and Labyrinth lists concrete current gaps (epoch rotation not fully implemented, ORF keys accessible to server, etc.). That honesty is valuable for scrutiny.

- **Risk: multi-device client-fanout is correctness-heavy.**  
  🧠 Engineering knowledge: The crypto can be right but product bugs (device list desync, retry edge cases, partial delivery) dominate real security outcomes.

- **Risk: recovery is the soft underbelly.**  
  📄 From Labyrinth: many recovery methods exist (PINs via vault, cloud storage, keychain). Each adds a different threat model, and users won’t read threat model docs.

- **Open question: verifiability at Internet scale.**  
  🧠 Engineering knowledge: The hardest part of “provider cannot forge messages” is preventing split-view attacks and key substitution at scale. Verification UI helps, but many systems need additional transparency layers (e.g., key transparency) to make “global consistency” checkable.

## 10. Interview angle (Staff / Principal)

### How to present this design in an interview

- **Start with product constraints**: Messenger’s historic promise is “your history is there when you log in anywhere,” including web; that forces server-side ciphertext storage and recovery flows.
- **Name the real engineering challenges**: multi-device enrollment/revocation, correctness under fanout, telemetry/logging without plaintext, and secure recovery.
- **Show an end-to-end flow**: 1:1 send with X3DH + ratchet + attachment pointer; then store to Labyrinth with epoch-based keys; then revoke a device and rotate epoch.
- **Be candid about limitations**: cite Labyrinth’s known limitations and what mitigations you’d propose.

### Follow-up questions (with answers)

#### Q1: Why does client-fanout exist at all? Why not always server-side fanout?

🧠 Engineering knowledge: If the server fans out, it must hold (or be able to derive) the per-device ciphertexts, which risks key exposure or forces more complex server-side crypto. Client-fanout keeps encryption strictly on devices. For groups, sender keys let you keep end-to-end properties while reducing sender overhead.

#### Q2: What’s the security purpose of one-time prekeys?

📄 From the related source (Messenger overview): They’re used in X3DH to add an additional DH term when available.

🧠 Engineering knowledge: OTPKs help protect session setup if some keys are compromised later, and reduce certain replay/unknown key-share risks. But they add operational overhead; the system must handle “no OTPK returned.”

#### Q3: Why is “post-revocation message secrecy” hard for cloud backups?

📄 From the related source (Labyrinth): Revoked devices are treated as threat actors; new messages should not be decryptable by revoked devices once revocation is known.

🧠 Engineering knowledge: If a revoked device still has the old storage key, it can keep decrypting new ciphertexts unless you rotate keys. Rotating keys safely requires distributing new secrets to the right devices, handling offline devices, and preventing malicious servers from rolling clients back to older epochs.

#### Q4: How do you support abuse reporting without giving up E2EE?

📄 From the related source (Messenger overview): Franking lets a user submit plaintext + tags; Meta can validate origin using RF/TF without learning anything unless user reports.

🧠 Engineering knowledge: It’s an explicit “user chooses to reveal content” mechanism. The system should ensure no silent leakage (e.g., automatic uploads of suspicious content) and that reports can’t be forged.

#### Q5: What’s the biggest operational risk you’d watch during rollout?

🧠 Engineering knowledge: Recovery and device enrollment bugs. If users lose history or get stuck in recovery loops, they churn. If attackers can silently enroll devices through weak recovery flows, you get catastrophic trust loss. I’d prioritize instrumentation that detects *symptoms* without logging plaintext (e.g., decrypt-failure rates, retry receipt rates, restore success rates, device-add spikes).

#### Q6: If you had to improve verifiability, what would you add?

🧠 Engineering knowledge: Stronger key consistency mechanisms (key transparency / auditable directories), clearer device verification UX, and anti-split-view protections (e.g., gossip of key states, cross-device checks). Any proposal must preserve usability and performance.

### Common mistakes

- Treating E2EE as “just pick Signal” and ignoring multi-device, web, history, and ops.
- Ignoring telemetry/logging constraints (you can’t debug by printing plaintext).
- Underestimating recovery threats and user behavior.
- Not defining what “message content” includes (stickers, previews, reactions, edits).

## 11. Key insights & reusable patterns

- **Decompose “E2EE” into concrete properties** (transit, storage, endpoints, logging, scrutiny) so you can reason about tradeoffs feature-by-feature.
- **Client-fanout is a security win but an operational cost**; use sender keys to reduce costs in groups.
- **Retries must be cryptographically constrained** to avoid becoming oracles or key-substitution paths.
- **Cloud history needs a real protocol** (epochs, rotation, recovery) or you silently weaken revocation semantics.
- **Publish limitations explicitly**; security is as much about credible scrutiny as it is about algorithms.

## 12. Common misconceptions

- **“If it’s encrypted in transit, it’s end-to-end encrypted.”**  
  🧠 Engineering knowledge: Transport encryption (TLS) protects against network attackers, but the provider can still read plaintext unless the encryption keys are only on endpoints.

- **“E2EE means the provider can’t do anything about abuse.”**  
  📄 From the related source (Messenger overview): Users can voluntarily report content, and franking is designed to make reports reliable.

- **“Cloud ciphertext storage is automatically safe.”**  
  🧠 Engineering knowledge: Without key rotation and anti-rollback measures, revoked devices and malicious servers can still cause privacy failures.

## 13. Revision cheat sheet

- **1:1 transport**: prekeys → X3DH → root/chain keys → per-message HMAC ratchet → AES-CBC + HMAC (per described overview)
- **Multi-device**: client-fanout per destination device; device verification UI and alerts matter
- **Groups**: sender keys distributed over 1:1 sessions; then one ciphertext + server fanout; reset keys on membership changes
- **Attachments**: encrypt blob with media key, upload to CDN, send encrypted pointer containing media key + hash
- **Abuse reporting**: franking tags TF/RF enable authentic reports without provider plaintext access unless user reports
- **Labyrinth storage**: encrypted rows indexed by inbox/thread/time; epochs + root keys derive per-thread message keys
- **Revocation**: rotate epochs to exclude removed devices; beware epoch-integrity and membership-enumeration gaps

## 14. Self-test questions

1) In a multi-device E2EE system, why is “device list freshness” security-critical?
<details><summary>Answer</summary>
If the sender doesn’t know about a newly added (or attacker-added) device, messages won’t be encrypted to it (availability) or, worse, the server could trick the sender into encrypting to an unauthorized device. Freshness plus user-visible verification/alerts are how you keep endpoint control meaningful.
</details>

2) What does the hash ratchet buy you, and what does the DH ratchet buy you?
<details><summary>Answer</summary>
Hash ratchet: forward secrecy per message (past keys are hard to recover from current state). DH ratchet: post-compromise security (fresh DH steps let future keys become safe again after compromise).
</details>

3) Why do group chats often use “sender keys” instead of client-fanout forever?
<details><summary>Answer</summary>
Client-fanout makes the sender do \(O(n)\) encryptions per message. Sender keys do \(O(n)\) once to distribute keys, then \(O(1)\) per message, while still keeping end-to-end properties.
</details>

4) What makes retries tricky in E2EE protocols?
<details><summary>Answer</summary>
If a sender re-encrypts too freely, an attacker can use retries to get messages re-encrypted under new keys (key substitution) or to learn information via decryption success/failure (oracle). The “encrypt journal” approach constrains when retries are allowed.
</details>

5) In Labyrinth, what is an epoch and why does it exist?
<details><summary>Answer</summary>
An epoch is a period with a shared epoch root key known to enrolled devices. Epochs enable key rotation so that when a device is revoked, new stored messages can be encrypted under a new epoch root key unknown to the revoked device.
</details>

6) Why does Labyrinth care about attachment unlinkability beyond encrypting attachments?
<details><summary>Answer</summary>
Even if attachments are encrypted, stored metadata could still let the server link “this attachment belongs to this user/thread.” Unlinkability aims to prevent that linkage from stored data alone, using ORF-indexed indirection and keyed MAC checks.
</details>

7) What’s a “virtual device” in Labyrinth recovery?
<details><summary>Answer</summary>
A virtual device is a bundle of keys treated like a read-only device, encrypted under a recovery-code-derived key. A new physical device can decrypt this bundle to enroll itself and derive epoch secrets.
</details>

8) Name one known limitation of Labyrinth as described in the whitepaper.
<details><summary>Answer</summary>
Epoch integrity: a malicious server could truncate the epoch chain during restore, potentially letting a revoked device collude to regain decryption ability for new messages. Another is membership enumeration, where the server may not present a consistent device set to all devices.
</details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
| --- | --- | --- |
| Blog: Announcement | Default E2EE for personal Messenger conversations is beginning to roll out | 📰 plain English; §2 |
| Blog: Two aims | Only participants can read, and Meta can’t forge messages | 📰; §5.1 |
| Blog: Eight concepts | Transit/storage, endpoints, private features, logging limits, app security, boundaries, scrutiny | 📰 plain English; keywords |
| Blog: Key challenges | Multi-device, feature redesign, history, web constraints | 📰; §2 |
| Blog: Whitepapers | Publishes protocol + encrypted storage designs | 📰; References |
| Messenger overview: Device registration | Identity key + signed prekey + one-time prekeys uploaded | §4.1; §5.1 |
| Messenger overview: X3DH + ratchets | Session bootstrap then per-message HMAC ratchet (and DH updates) | §5.1; §1 ratchets prerequisite |
| Messenger overview: Client-fanout | Encrypt per-device for 1:1 multi-device | §5.2; §6 |
| Messenger overview: Retries + journal | Retry receipts gated by encrypt journal constraints | §5.2; §8 failures table |
| Messenger overview: Backfill | Hash mismatch triggers refresh + resend of some control messages | §5.2 |
| Messenger overview: Groups | Sender keys enable server-side fanout | §5.3 |
| Messenger overview: Calling | 1:1 SRTP vs group SFU + SFrame | §5.3 |
| Messenger overview: Attachments | Encrypt blob with media key and send encrypted pointer | §4.3; §5.4 |
| Messenger overview: Franking | TF/RF tags enable authentic user reports | §5.4 |
| Labyrinth: System split | Metastore (protocol) + mailbox DB (ciphertext rows) | §5.5 |
| Labyrinth: Row model | Encrypted rows keyed by inbox/thread/time with epoch/version | §4.4; §5.5 |
| Labyrinth: Padding | PADMÉ reduces length leakage | §5.5; keywords |
| Labyrinth: Epochs | Epoch root keys rotate to exclude revoked devices | §4.4; §5.6; §8 failures table |
| Labyrinth: HPKE distribution | Encrypt epoch entropy to devices with X25519 + AES-GCM | §5.6 |
| Labyrinth: Recovery codes + virtual devices | Recovery-code-derived key decrypts bundle to enroll new devices | §5.7 |
| Labyrinth: ORF attachments | ORF indirection for attachment unlinkability | §5.7 |
| Labyrinth: Known limitations | Epoch integrity + membership enumeration + implementation caveats | §5.8; §9 |

## References

- Meta Engineering: [Building end-to-end security for Messenger](https://engineering.fb.com/2023/12/06/security/building-end-to-end-security-for-messenger/)
- Meta Engineering (PDF): [Messenger End-to-End Encryption Overview (v1)](https://engineering.fb.com/wp-content/uploads/2023/12/MessengerEnd-to-EndEncryptionOverview_12-6-2023.pdf)
- Meta Engineering (PDF): [The Labyrinth Encrypted Message Storage Protocol (v1)](https://engineering.fb.com/wp-content/uploads/2023/12/TheLabyrinthEncryptedMessageStorageProtocol_12-6-2023.pdf)
