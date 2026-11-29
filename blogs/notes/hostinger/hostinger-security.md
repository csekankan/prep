# Here’s How We Keep Your Websites Safe at Hostinger — Explained

> **Concept:** 12-payments-fraud-and-security
> **Source:** [Here’s How We Keep Your Websites Safe at Hostinger](https://www.hostinger.com/blog/hostinger-security) · Hostinger · Gediminas Gasiulis · May 21, 2024
> **Related sources used:** none
> **Access notes:** fetched directly from local cache; images not captured, diagrams recreated from text
> **Reading time:** ~55 min · **Level:** Beginner → Advanced

## 📰 The blog in plain English (read this instead of the original)

📄 From the source: Hostinger says website attacks and new malware are discovered daily, so customers should pick a hosting provider that treats security as a “necessity”, not a “luxury”. They present a tour of the security measures they operate (infrastructure + product features) and end with user-facing best practices.
📄 From the source: **Infrastructure first.** Hostinger says it runs customers’ projects on physical servers across **11 data centers on four continents**, and that it **does not own or operate data centers itself**. It selects data-center partners and requires physical controls (fences/guards/24×7 video/access control) plus redundancy (power/cooling/network).
📄 From the source: **Ongoing monitoring and maintenance.** Hostinger says an in-house security team provides **24/7 server monitoring**, tracks performance/availability, and runs scheduled maintenance (OS updates and security patches) to reduce exploitability of “0‑day vulnerabilities”. They also mention failover systems and alerts that help address disruptions early, contributing to a **99.9% uptime guarantee**.
📄 From the source: Hostinger says hosting is fortified with security modules including `mod_security` and a “PHP module” that intercepts malicious requests during PHP processing (they mention SQL injection as an example).
📄 From the source: They also continuously scan systems/servers for vulnerabilities and malware and implement fixes proactively.

📄 From the source: **Website security features.** Hostinger highlights a special risk in hosting: many websites share server resources. That makes isolation and traffic protection important, because one compromised site could affect others. They call out DDoS and malware as common threats and say they both prevent issues and provide tools to customers.
📄 From the source: **Firewall + DDoS protection.** Hostinger says DDoS attacks are routine and reports that in **2023** their infrastructure was targeted by an average of **500 attacks per day**. They say they use a **web application firewall** and a **DDoS traffic filter**, and they run **penetration tests** to assess resilience. They include (in the original page) a simplified model of traffic filtering, which this note recreates from the text.
📄 From the source: CDN-based protection depends on product: Business web hosting + all cloud hosting get a free **in-house CDN** that “identifies and diverts” malicious traffic away from origin, while **Website Builder** uses **Cloudflare CDN** (stated as **250+ locations**).
📄 From the source: **Malware protection.** Hostinger says it partners with **Monarx** and claims Monarx identifies and cleans **hundreds of millions** of malware instances annually (examples: webshells, uploaders, adware, ransomware, redirects). They say the protection runs on “endpoints and servers”, covers all websites, and prevents malware on one website from harming other sites on the same server.
📄 From the source: This anti-malware service is free and enabled automatically for web and cloud hosting. For VPS hosting, detection is enabled, but automatic removal requires a paid license.

📄 From the source: **Backups.** Hostinger says backups allow restoration “at any time” and lists product-specific schedules: web hosting (weekly/daily by plan), cloud + Managed WooCommerce (daily), Website Builder (stored 30 days after publish), and VPS (weekly backups + one snapshot).

📄 From the source: **WordPress-specific security.** Hostinger says WordPress powers roughly half of its sites and adds **WordPress Smart Automatic Updates** (configurable auto/manual updates with “pre-update backups”) plus a **WordPress Vulnerabilities Scanner** for core/plugins/themes.

📄 From the source: **SSL.** Hostinger says it was among the first to provide **unlimited free SSL certificates** with automatic free renewals. They explain the browser padlock indicates encrypted data exchange and that SSL helps protect passwords and credit card details.

📄 From the source: **Access management.** Hostinger says all plans include **SSH access** for secure remote administration. They also offer a **Secure Access Manager** / “Access Manager feature” for streamlining user access + permissions and collaborating with teams/freelancers.

📄 From the source: **Domain security.** Hostinger says domains get **Cloudflare Protected Nameservers** enabled automatically. They describe it as firewall-as-a-service protecting domains against DDoS, DNS tampering, and malicious redirection. They also offer lifetime WHOIS privacy for eligible domains to reduce spam/phishing. Finally, they recommend registering look‑alike domains (e.g., `.net`, `.org`) to prevent impersonation.

📄 From the source: **Email security.** Hostinger says email accounts are protected against spam/viruses/malware/phishing, “powered by machine learning and real-time threat data updates”, and it blocks **99.9%** of malicious content. They also say all email accounts have **SPF, DKIM, and DMARC** enabled by default for domain authentication and spoofing protection. If they detect suspicious activity, they suspend the email account and inform the customer.

📄 From the source: **Data security + compliance.** Hostinger cites **GDPR** and **LGPD**, references its Data Processing Addendum, and lists controls including database protection for personal data (including passwords), encrypted employee drives + VPN for remote access, 2FA, role/function-based access with centralized audit/security logs, and OWASP secure coding practices.

📄 From the source: **Customer tips.** Hostinger recommends strong passwords + 2FA (optionally social login), not sharing credentials (use Access Manager), avoiding public Wi‑Fi (or using VPN), keeping OS/CMS/extensions updated, scanning devices with antivirus, using trusted plugins/themes, downloading backups locally (and backing up email), and protecting contact forms with CAPTCHA/antispam.

📄 From the source: **Conclusion.** Hostinger frames security as “peace of mind”, reiterates layered measures, encourages best practices, and points to its support team for help.

## 📖 Keywords used in this note

| Term | Gist (what it means here) |
|---|---|
| Hostinger | The hosting provider described in the source, offering shared web hosting, cloud hosting, VPS hosting, and a website builder. |
| Data center partners | The facilities Hostinger uses (it says it doesn’t own/operate them), expected to provide physical controls and redundancy. |
| Physical security controls | Fences, guards, CCTV, and access control that reduce theft/tampering risk. |
| Redundancy (power, cooling, network) | “Backup” infrastructure so one component failure doesn’t take websites down. |
| In-house security team | 24/7 monitoring, incident response, and platform hardening work done by Hostinger staff. |
| 0‑day vulnerability | A vulnerability exploited before a patch is available, motivating monitoring, patching, and layered defenses. |
| Failover | Shifting work/traffic to healthy components to avoid outages during failures. |
| `mod_security` | A common web security module used to apply request-inspection rules (often as part of a WAF). |
| WAF | Web application firewall, blocks malicious HTTP requests (e.g., SQL injection) before they hit the app. |
| DDoS / botnet | Flooding attack traffic, often from many compromised machines, intended to exhaust capacity. |
| DDoS traffic filter | Filtering/rate-limiting layer intended to drop attack traffic before origin resources are consumed. |
| Penetration test | Authorized testing that simulates attackers to find exploitable weaknesses. |
| CDN | Edge network that can cache content and filter/absorb traffic before it reaches origin. |
| In-house CDN (Hostinger) | Hostinger-operated CDN mentioned as a free protective layer for Business web hosting and cloud hosting plans. |
| Cloudflare CDN | Third-party CDN used for Hostinger Website Builder, stated to have 250+ locations. |
| Malware (webshell, ransomware, redirects) | Malicious code that can compromise a site; the source lists several categories. |
| Monarx | Security partner named in the source for malware identification and cleanup. |
| Endpoint/server scanning | Running detection/cleanup on machines and servers rather than only inside the application layer. |
| Backups / snapshots | Recovery mechanisms; the source lists backup cadence by product and mentions a VPS snapshot. |
| WordPress | CMS highlighted as a major workload at Hostinger (“roughly half” of their sites). |
| WordPress Smart Automatic Updates | Hostinger-named feature to automate some updates and take pre-update backups. |
| WordPress Vulnerabilities Scanner | Hostinger-named scanner for WP core/plugins/themes to surface security gaps. |
| SSL/TLS certificates | HTTPS encryption + server authentication; Hostinger claims unlimited free certs with auto-renewal. |
| SSH | Encrypted remote administration channel included in all plans (per source). |
| Secure Access Manager (Hostinger) | Hostinger-named feature for granting collaborators access/permissions without credential sharing. |
| Protected Nameservers | Cloudflare Protected Nameservers, described as firewall-as-a-service against DDoS/DNS tampering/redirection. |
| WHOIS privacy | Hides registrant contact info to reduce spam/phishing and privacy leakage. |
| SPF/DKIM/DMARC | Email authentication methods enabled by default (per source) to reduce spoofing and abuse. |
| Email threat filtering | ML + threat intel filtering claimed to block 99.9% of malicious content. |
| GDPR / LGPD | Data protection laws mentioned as compliance targets. |
| 2FA | Additional login factor used across applicable systems (per source) to reduce account takeover risk. |
| Role-based provisioning + audit logs | Least-privilege access plus centralized logs to track changes and access (per source). |
| OWASP secure coding practices | Secure development guidance cited by the source. |
| CAPTCHA | Bot mitigation technique recommended for contact forms. |
## TL;DR (5 bullets max)

- **Hostinger describes “defense in depth” for hosting**: physical security + monitoring/patching + WAF/DDoS filtering + malware scanning + backups + access controls.
- **They report concrete security/availability stats** (11 data centers, 4 continents, 99.9% uptime guarantee, 500 DDoS attacks/day average in 2023, 250+ Cloudflare locations, 99.9% malicious email blocked).
- **They separate protections by product tier** (in-house CDN for Business/cloud hosting, Cloudflare for Website Builder, different backup schedules, VPS malware removal license).
- **They provide WordPress-specific tools** (smart auto-updates with pre-update backups, vulnerability scanning for core/plugins/themes).
- **They emphasize shared-hosting isolation risk** and claim malware on one website should not harm other sites on the same server.

## 1. Prerequisites — concepts you need first

### DDoS vs “normal” traffic

**What it is:** A DDoS attack is a flood of requests/packets intended to exhaust bandwidth, CPU, memory, or application limits.

**Why it matters here:** The source’s central “front door” story is filtering huge amounts of traffic so legitimate visitors still reach hosted sites.

**How it works (tiny example):** Suppose your site can safely handle 200 requests/second. A botnet sends 20,000 requests/second.
If you filter at the edge and drop 99.5% of attack traffic, you reduce 20,000 rps to 100 rps, leaving headroom for real users.

### WAF rules (what they block)

**What it is:** A WAF inspects HTTP requests and blocks ones that match known bad patterns or anomalous behavior (e.g., `'; DROP TABLE` in a parameter).

**Why it matters here:** The source names a “web application firewall” and mentions SQL injection; that’s a classic WAF use case.

**How it works (tiny example):** If your login endpoint receives `username=admin' OR 1=1--`, a WAF rule can reject it before it ever reaches PHP/WordPress.

### CDN as both performance and security

**What it is:** A CDN serves content from many edge locations and can act as a “shock absorber” for attacks by terminating connections and applying bot/DDoS rules.

**Why it matters here:** The source ties CDN use to botnet protection and “diverting malicious requests away from the origin server”.

**How it works (tiny example):** Cacheable pages (images/CSS) are served from the edge, so they never reach origin. Attack traffic can be rate-limited at the edge, reducing origin load.

### Malware on shared hosting + “blast radius”

**What it is:** Malware is malicious code. On a shared server, the big risk is one compromised site escaping its boundaries and affecting neighbors.

**Why it matters here:** The source explicitly calls out shared resources and claims malware on one website should not harm others.

**How it works (tiny example):** If site A gets a webshell, strong isolation means the attacker can’t read site B’s files, even though both sites share hardware.

### Backups vs snapshots (and restore objectives)

**What it is:** A backup is a stored copy for restore. A snapshot is often a point-in-time disk/state copy, useful for rollback.

**Why it matters here:** The source lists backup schedules and mentions VPS snapshots—these are the “recovery layer” after attacks or mistakes.

**How it works (tiny example):** If a WordPress plugin update breaks the site, you restore yesterday’s backup; if a VPS config change breaks boot, you roll back to the snapshot.

### TLS (“SSL”) encryption and certificates

**What it is:** TLS encrypts traffic between browser and server and authenticates the site using certificates.

**Why it matters here:** The source emphasizes free SSL certificates and protecting passwords/credit cards in transit.

**How it works (tiny example):** Without TLS, a person on the same Wi‑Fi can sniff passwords. With TLS, they see encrypted ciphertext instead.

### DNS nameservers and domain attacks

**What it is:** DNS maps names to IP addresses. Nameservers are the authoritative servers for a domain.

**Why it matters here:** The source claims “Protected Nameservers” help against DNS tampering and malicious redirection.

**How it works (tiny example):** If an attacker changes DNS from `1.2.3.4` (your site) to `5.6.7.8` (phishing), visitors get redirected. Secure nameserver controls reduce that risk.

### SPF/DKIM/DMARC (email authentication trio)

**What it is:** SPF (who may send), DKIM (signed content), and DMARC (policy + reporting) help recipients reject spoofed email.

**Why it matters here:** The source says these are enabled by default and are core to reducing spoofing abuse against hosted domains.

**How it works (tiny example):** If an attacker sends “invoice” emails pretending to be `@yourdomain.com`, DMARC can instruct receivers to quarantine/reject if SPF/DKIM checks fail.

## 2. The problem

📄 From the source: Hosting providers sit in the blast radius of common internet attacks (DDoS, malware, vulnerability exploitation). If the provider’s security posture is weak, customers can lose data, suffer downtime, or have visitors’ trust harmed.

📄 From the source: Hosting has an extra twist: many websites share server resources. That means:

- **Cross-tenant risk**: one site’s compromise or heavy traffic can affect neighbors.
- **High-volume attacks are “platform-wide”**: DDoS targets the provider’s infrastructure, not just one site.

🧠 Engineering knowledge: A hosting platform therefore needs “defense in depth” across:

- **Prevent**: block exploit traffic, reduce vulnerable surface, keep systems patched.
- **Detect**: monitoring, vulnerability scanning, malware scanning.
- **Recover**: backups, snapshots, incident response procedures.
- **Limit blast radius**: tenant isolation and careful access control.

## 3. The solution at a glance

```mermaid
flowchart TD
  U["Visitors, bots, attackers"] --> E["Edge: CDN + WAF + DDoS filtering"]
  E --> L["Load balancers / routing"]
  L --> O["Origin hosting servers (shared or dedicated)"]
  O --> W["Website apps (WordPress, etc.)"]
  O --> M["Malware scanning/cleanup layer"]
  O --> B["Backups + snapshots"]

  subgraph Infra["Infrastructure security baseline"]
    P["Physical security controls"]
    S["Server monitoring + patching"]
    V["Vulnerability scanning"]
    A["Access controls + audit logs"]
  end

  Infra --- O
```

In one sentence: Hostinger describes a layered security stack where edge filtering absorbs attacks, infrastructure monitoring/patching reduces exploitable weaknesses, malware scanning reduces persistence and cross-site harm, and backups/snapshots provide recovery—augmented by TLS/SSH/access management, domain protection, and authenticated email defaults.

## 4. How it works — step by step

Running example: You run an online store `acme-gadgets.com` on Hostinger. It’s a WordPress + WooCommerce site with a contact form and customer accounts.

### End-to-end request and defense flow (numbered)

1. **DNS resolution**: A visitor types `acme-gadgets.com`. DNS returns an IP/endpoint for your site.  
   📄 From the source: Domain security features (Protected Nameservers) aim to prevent DNS tampering/malicious redirection.
2. **TLS setup**: The browser establishes HTTPS using Hostinger-provided SSL/TLS certificates.  
   📄 From the source: Certificates are free, unlimited, and automatically renewed.
3. **Edge filtering**: Traffic hits the edge layer (CDN/WAF/DDoS filter).  
   📄 From the source: Hostinger uses a WAF and a DDoS traffic filter, plus CDN protection depending on plan.
4. **Bot/DDoS handling**: If a botnet floods your checkout endpoint, the edge identifies malicious patterns and diverts/drops them.  
   📄 From the source: CDN layer “dynamically identifies and diverts malicious requests away from the origin server”.
5. **Origin processing**: Legitimate requests reach origin servers where WordPress/PHP handle them.  
   📄 From the source: They mention modules that intercept malicious requests during PHP processing.
6. **Ongoing scanning**: Malware scanners look for compromised files/processes and remediate (depending on plan).  
   📄 From the source: Monarx helps identify/clean malware; for VPS, cleanup may require a license.
7. **Updates + restore safety net**: WordPress gets vulnerability scanning and “smart” auto-updates with pre-update backups; platform backups run on schedules.  
   📄 From the source: Specific backup frequencies are listed per product.
8. **Access control + collaboration**: You manage admins via SSH and Secure Access Manager rather than sharing passwords.  
   📄 From the source: SSH included; Secure Access Manager is recommended for granting collaborator access.
9. **Email protections**: Your domain’s email uses SPF/DKIM/DMARC defaults and is filtered against phishing/malware.  
   📄 From the source: Email filtering blocks 99.9% malicious content and enables SPF/DKIM/DMARC by default.

### Sequence diagram (request under attack)

```mermaid
sequenceDiagram
  participant V as Visitor browser
  participant D as DNS
  participant E as Edge (CDN/WAF/DDoS filter)
  participant O as Origin hosting server
  participant W as WordPress/PHP app
  participant S as Security scanners (vuln, malware)
  participant B as Backups/snapshots

  V->>D: Resolve acme-gadgets.com
  D-->>V: Return site endpoint
  V->>E: HTTPS request to /checkout
  E->>E: Apply WAF rules and DDoS filtering
  alt Legitimate request
    E->>O: Forward request
    O->>W: Execute app logic
    W-->>O: Response HTML/JSON
    O-->>E: Return response
    E-->>V: Response
  else Attack traffic
    E-->>V: Drop, challenge, or rate-limit
  end
  par Continuous controls
    S->>O: Scan for vulnerabilities and malware
    B->>O: Create scheduled backup or snapshot
  end
```

## 5. Deep dive — internals

### 5.1 Physical security and partner-operated data centers

In simple terms: If someone can physically access your servers, they can often bypass many software defenses—so the facility must be locked down.

📄 From the source: Hostinger says it uses 11 data centers across four continents and does not own/operate them. It selects partners and demands baseline controls (fences, guards, 24/7 video, access control) plus redundancy (power/cooling/network).

🧠 Engineering knowledge: A realistic “facility threat model” includes:

- theft/tampering with equipment,
- unauthorized access (including insiders/visitors),
- facility incidents (fire/water/power/cooling) causing downtime.

Visual (control categories):

```text
Facility security controls (examples)
Perimeter: fences, guards
Monitoring: 24/7 video
Access: access control
Resilience: redundant power, cooling, network
```

### 5.2 Monitoring, patching, and “0-day” risk management

In simple terms: Most successful compromises exploit known bugs on unpatched systems—so platforms try to patch quickly and detect abnormal behavior early.

📄 From the source: Hostinger claims 24/7 server monitoring and regular maintenance (OS updates + security patches). They mention failover systems and alerts to address disruptions, supporting a 99.9% uptime guarantee.

🧠 Engineering knowledge: Even when a flaw is new (“0‑day”), the platform can reduce damage by limiting exposure and privileges, and by detecting anomalies quickly.

Visual (rolling patch pattern):

```text
drain -> patch/reboot -> health-check -> re-add (repeat host-by-host)
```

### 5.3 Web-layer protection: WAF + DDoS filtering + CDN

In simple terms: You want to stop “bad” requests before they consume scarce origin resources like CPU, PHP workers, or database connections.

📄 From the source: Hostinger reports 500 DDoS attacks/day on average in 2023, and says it uses a WAF and a DDoS traffic filter. It also states an in-house CDN protects Business web hosting and cloud hosting; Website Builder uses Cloudflare CDN (250+ locations).

Recreated “simplified model” (based on the text; exact internal wiring is not specified in the source):

```mermaid
flowchart LR
  I[Internet traffic] --> C[CDN edge]
  C --> F[WAF rules + bot filtering]
  F --> D[DDoS traffic filter]
  D --> R[Routing / load balancer]
  R --> O[Origin hosting servers]
  O --> A[Apps, PHP, WordPress]
```

🧠 Engineering knowledge: Why this order often makes sense:

- **Earlier is cheaper**: dropping at the edge saves origin CPU/DB/PHP capacity.
- **Layering helps**: WAF blocks exploit payloads, while DDoS filtering focuses on volume and abuse patterns.

### 5.4 Application-layer hardening: request interception during PHP processing

In simple terms: Even if traffic reaches your server, you can still block it at runtime before it hits the application or database in dangerous ways.

📄 From the source: Hostinger mentions `mod_security` and a “PHP module” that intercepts malicious requests during PHP processing and protects against attacks like SQL injection.

🧠 Engineering knowledge: Without claiming Hostinger’s exact implementation, “intercept during PHP processing” usually means enforcing request limits (size/rate) and blocking signature-like inputs before the app/database sees them.

| Example input (simplified) | Interception outcome (goal) |
|---|---|
| `q=admin' OR 1=1--` | Reject request before application/database processing |

### 5.5 Malware protection (Monarx) and cross-tenant safety

In simple terms: Hosting providers try to detect malicious files and behavior quickly, remove it, and prevent a hacked site from spreading harm to neighbors.

📄 From the source: Hostinger says it partners with Monarx and identifies/cleans “hundreds of millions” of malware instances annually, including webshells, uploaders, adware, ransomware, and redirects. They say scanning works on endpoints and servers, covers all websites, and prevents malware on one website from harming others.

🧠 Engineering knowledge: This claim generally depends on strong tenant isolation (process/filesystem boundaries) plus scanning and quarantine.

Visual (conceptual isolation goal):

```text
Same physical host (shared)
--------------------------
Tenant A (site files, PHP workers)  X  Tenant B (site files, PHP workers)
              |                                   |
        scanner/quarantine                   scanner/quarantine

X = isolation boundary: A compromise should not allow reading/writing B.
```

Plan differences (as stated):

| Hosting type | Detection | Automatic removal |
|---|---:|---:|
| Web + cloud hosting | 📄 Yes (enabled by default) | 📄 Yes (free) |
| VPS hosting | 📄 Yes (tool activated) | 📄 Requires paid license |

### 5.6 Backups and restoration mechanics

In simple terms: Backups are the “last line of defense” when prevention fails—you restore clean data after compromise or corruption.

📄 From the source: Hostinger lists backups per product (weekly/daily for web hosting by plan; daily for cloud + Managed WooCommerce; Website Builder backups stored 30 days; VPS weekly backups + one snapshot).

🧠 Engineering knowledge: Backup quality is mostly about restore:

- **RPO (recovery point objective):** how much data you can lose (e.g., 24 hours).
- **RTO (recovery time objective):** how fast you can recover (minutes vs hours).

### 5.7 WordPress-specific security tooling

In simple terms: WordPress’s ecosystem (plugins/themes) is a major source of vulnerabilities, so hosts add scanning and safer update workflows.

📄 From the source: Hostinger says WordPress powers roughly half of its hosted sites, so it provides (a) Smart Automatic Updates with pre-update backups and configurable auto vs manual updates, and (b) a Vulnerabilities Scanner for core/plugins/themes.

🧠 Engineering knowledge: “Smart updates” usually means (1) backup before changes, (2) detect breakage quickly, (3) roll back safely.

| Step | Why it matters |
|---|---|
| Pre-update backup | Gives a rollback point |
| Apply update | Reduces known vulnerabilities |
| Health check | Catches obvious breakage |
| Roll back on failure | Restores availability quickly |

### 5.8 TLS certificates (“free SSL”) at hosting scale

In simple terms: Certificates expire. Automation prevents mass outages caused by expired certs.

📄 From the source: Hostinger claims unlimited free SSL certificates with automatic renewals and explains the padlock indicates encrypted exchange for sensitive data.

🧠 Engineering knowledge: The operational challenges at scale include:

- issuance rate limits,
- renewal timing and retries,
- deploying renewed certs safely at scale.

Visual (renewal loop):

```mermaid
flowchart TD
  T[Certificate nearing expiry] --> R[Renew automatically]
  R --> V[Validate domain control]
  V --> D[Deploy renewed cert]
  D --> M[Monitor handshake errors]
```

### 5.9 Secure access: SSH + Secure Access Manager

In simple terms: Most breaches start with credential problems, so you want strong auth and you want to avoid sharing passwords.

📄 From the source: Hostinger says all plans include SSH access and recommends its Secure Access Manager (also referred to as “Access Manager feature”) to grant collaborators access safely.

🧠 Engineering knowledge: The security win is avoiding credential sharing while still supporting least privilege and fast revocation.

Visual (collaboration pattern):

| Pattern | Risk | Better approach |
|---|---|---|
| Share one account password | Hard to revoke, no attribution | Grant scoped access via Secure Access Manager |

### 5.10 Domain security: Protected Nameservers and WHOIS privacy

In simple terms: If attackers control DNS, they can redirect users even if your web server is secure.

📄 From the source: Hostinger says Cloudflare Protected Nameservers are enabled automatically for all domains and protect against DDoS, DNS tampering, and malicious redirection. WHOIS privacy is lifetime-free for eligible domains and helps reduce phishing/spam.

Visual (why DNS integrity matters):

```text
DNS tampered -> users resolve to attacker site -> phishing / malware
```

Additional recommendation (from the source): register similar domains (`.net`, `.org`, etc.) to reduce brand impersonation.

### 5.11 Email security: filtering + authenticated sending defaults

In simple terms: Email is a top phishing channel, so you want strong inbound filtering and strong outbound identity controls (SPF/DKIM/DMARC).

📄 From the source: Hostinger says ML + threat intel block 99.9% of malicious content; SPF/DKIM/DMARC are enabled by default; and suspicious activity triggers account suspension and customer notification.

🧠 Engineering knowledge: The point of SPF/DKIM/DMARC defaults is to make spoofing harder and to give receivers clear accept/reject signals.

Visual (receiver decision path):

```mermaid
flowchart TD
  E[Inbound email] --> S[SPF check]
  S --> K[DKIM check]
  K --> D[DMARC policy decision]
  D -->|pass| I[Deliver to inbox]
  D -->|fail| Q[Quarantine or reject]
```

### 5.12 Data security and compliance controls

In simple terms: Security isn’t only about uptime—it's also about protecting personal data and proving good controls (logs, access limits, and strong auth).

📄 From the source: Hostinger claims compliance with GDPR and LGPD and lists controls: database protection for personal data (including passwords), encrypted employee hard drives, VPN-only remote access, 2FA, role-based provisioning, centralized audit/security logs, and OWASP secure coding practices.

🧠 Engineering knowledge: One nuance worth understanding:

- **Hashing vs encryption:** Passwords should be stored as salted hashes (one-way), not encrypted (two-way).  
  📄 From the source: The article uses “hashing” and also mentions “decryption key”. That wording is internally inconsistent in strict crypto terms; treat it as a high-level description rather than a precise implementation claim.

Visual (controls listed by the source):

| Area | Controls (per source) |
|---|---|
| Data protection | Database encryption/hashing for personal data (including passwords) |
| Device/remote access | Encrypted employee drives, VPN-only remote access |
| Identity + access | 2FA, role/function-based provisioning, centralized audit/security logs |
| Secure development | OWASP secure coding practices |

## 6. Scaling & performance math

📄 From the source: Hostinger reports an average of **500 DDoS attacks/day** in 2023.

💭 Assumption / hypothetical: Attack counts don’t equal attack size. Reason about peaks: an L7 flood can drive request rates far beyond origin capacity.

Back-of-envelope (why edge filtering matters):

- If origin PHP workers can handle 2,000 rps total across a cluster, then a 50,000 rps flood would overload origins \(50,000 / 2,000 = 25x\).
- If CDN/WAF/DDoS filtering drops 99% of attack requests, origins see 500 rps—now within capacity.

🧠 Engineering knowledge: The real bottlenecks are usually origin concurrency and shared resources (PHP workers, DB connections, and network/I/O contention).

What changes at 10x and 100x scale (conceptually):

At higher scale you need more edge capacity and automation (to tune rules and reduce false positives) plus stronger segmentation and tenant isolation to avoid cascades.

## 7. Design decisions & alternatives

Comparison: where to put the “front door” security.

| Choice | Pros | Cons | When you’d choose it |
|---|---|---|---|
| CDN + WAF + DDoS at edge (what the source describes) | Absorbs volume early, reduces origin load, can use global footprint | Risk of false positives, complexity of tuning rules, dependence on edge availability | Hosting platforms and high-traffic sites; when DDoS is frequent |
| Origin-only protection (no edge) | Simpler architecture | Origin overload during attacks, harder to scale quickly | Small internal apps, low-risk services |
| Third-party CDN everywhere (e.g., Cloudflare for all) | Mature DDoS/WAF ecosystem, large global network | Vendor dependency, cost, less control/customization | When speed-to-protection matters and vendor lock-in is acceptable |
| In-house CDN for some tiers (what the source says) | More control, tailored features, potential cost efficiencies | Significant engineering/ops burden | Large providers with enough scale and security expertise |

## 8. Failure scenarios & operations

| Failure | Detection | Impact | Recovery | Prevention |
|---|---|---|---|---|
| Volumetric DDoS overwhelms edge capacity | Traffic/latency spikes, edge error rates | Site downtime or high latency | Shift traffic, engage mitigations, stricter rate limits | Overprovision edge, automated mitigations, scrubbing capacity |
| WAF false positive blocks real users | Increased 403/challenges, user reports | Lost sales, support load | Roll back rule, whitelist safe patterns | Staged rollout, monitoring by endpoint, rapid rule tuning |
| Malware infection on a tenant site | Malware scanner alerts, file changes | SEO spam, data theft, potential neighbor risk | Quarantine/clean, restore from backup | Least privilege, patching, plugin hygiene, scanning |
| Backup restore fails or is too slow | Restore job errors, long queues | Extended outage, data loss | Escalate restore tooling, restore older point | Regular restore tests, capacity planning, clear RTO/RPO |
| Certificate renewal failure causes HTTPS errors | TLS handshake failures, browser warnings | Users can’t access site securely | Re-issue cert, deploy quickly | Automated renewal with retries, expiry monitoring |
| DNS tampering redirects visitors | Traffic drops, unusual referrals | Phishing, brand damage | Restore DNS, rotate credentials | Protected nameservers, registrar hardening, MFA |
| Email spoofing/phishing from domain | DMARC reports, user complaints | Fraud, brand damage | Tighten DMARC policy, rotate DKIM keys | SPF/DKIM/DMARC defaults, user education |
| Account takeover via shared credentials | Suspicious logins, unusual changes | Compromise across services | Reset credentials, revoke access, restore | 2FA, access manager, least privilege, auditing |

## 9. Critical evaluation

Strengths (supported by the source):

- 📄 The blog communicates **layered controls** spanning infrastructure, web traffic, malware, backups, access, domains, and email.
- 📄 It includes **some concrete numbers** (data center count/continents, DDoS frequency, uptime guarantee, Cloudflare locations, email block rate).

Limitations / missing details (important for engineers):

- 📄 The source does not specify the **exact architecture** of WAF/DDoS filtering (L3/L4 vs L7, scrubbing vs rate limiting, how rules are tuned).
- 📄 “Malware on one website will not harm other websites” is a strong claim; the article doesn’t describe the concrete isolation model (containers, per-user jails, filesystem permissions, etc.).
- 🧠 The “hashing + decryption key” wording is imprecise; security docs should be careful with crypto terminology.

Improvements you’d expect in a deeper engineering post (hypothetical):

💭 A deeper post would likely include an incident case study, mitigation/false-positive metrics, and concrete tenant-isolation details.

## 10. Interview angle (Staff / Principal)

How to present this design in an interview:

- Start with the hosting threat model: **internet-facing + multi-tenant**.
- Describe the layers: **edge filtering**, **patching/monitoring**, **malware controls**, **backups**, **identity/domain/email defaults**.
- Mention plan segmentation (from the source): in-house CDN vs Cloudflare, different backup cadences, and VPS cleanup licensing.

Follow-up questions (with model answers):

1. **How would you validate “malware on one website won’t harm others” in shared hosting?**  
   <details><summary>Answer</summary>
   Verify isolation boundaries (users/permissions/process separation) and test for cross-tenant file/process access. Add audits for shared writable paths, and run controlled red-team style checks that attempt privilege escalation and lateral movement.
   </details>

2. **How do you balance WAF strictness with false positives?**  
   <details><summary>Answer</summary>
   Stage and monitor rule changes per endpoint, keep fast rollback/whitelisting, and treat 403/challenge spikes as a production incident signal. The goal is to reduce attack success without blocking real users.
   </details>

3. **How would you design backups for an e-commerce workload?**  
   <details><summary>Answer</summary>
   Define RPO/RTO first, take consistent backups (DB + files), and test restores regularly. Make restore “one-click” and observable (success rate, restore time), because backups only help if restore works under pressure.
   </details>

4. **Why enable SPF/DKIM/DMARC by default, and what rollout is safest?**  
   <details><summary>Answer</summary>
   Defaults reduce spoofing and improve deliverability. Start by signing with DKIM + setting SPF, then use DMARC reporting to find legitimate senders before moving to stricter policies like quarantine/reject.
   </details>

Common mistakes:

- Ignoring **recovery** (backups/restores) and **identity** (access/email/DNS) while focusing only on DDoS/WAF.
- Forgetting **multi-tenant blast radius** and how isolation is proven, not asserted.

## 11. Key insights & reusable patterns

- **Defense in depth**: assume any single layer (patching, WAF, malware scanning) can fail.
- **Edge-first protection**: stop attacks before origin resource consumption.
- **Recovery is part of security**: backups/snapshots + tested restore procedures.
- **Secure-by-default identity**: SPF/DKIM/DMARC and 2FA reduce common account abuse.
- **Collaboration without credential sharing**: access managers reduce “password sprawl”.

## 12. Common misconceptions

- “A CDN is only for speed.”  
  It’s also a security layer: caching, connection termination, bot filtering, and DDoS absorption.
- “Backups mean you’ll never lose data.”  
  Backups only help if restores are tested and meet required RPO/RTO.
- “SPF/DKIM/DMARC are too hard for small teams.”  
  Defaults + guided setup can dramatically reduce spoofing risk.

## 13. Revision cheat sheet

- **Threats mentioned**: DDoS, malware, web app attacks (SQL injection), DNS tampering, email phishing/spoofing.
- **Layers**: physical security → monitoring/patching → WAF/DDoS/CDN → malware scanning/cleanup → backups/snapshots → access control → domain + email auth.
- **Numbers to remember (from source)**: 11 data centers, 4 continents, 99.9% uptime guarantee, 500 DDoS attacks/day (2023), 250+ CDN locations (Cloudflare), 99.9% malicious email blocked.
- **Hostinger internal tools named**: in-house CDN, WordPress Smart Automatic Updates, WordPress Vulnerabilities Scanner, Secure Access Manager / Access Manager.

## 14. Self-test questions

1. What hosting-specific risk makes “tenant isolation” a first-class security requirement?  
   <details><summary>Answer</summary>
   Shared resources mean one compromised or overloaded site can affect others; isolation limits blast radius.
   </details>

2. Why does edge filtering often matter more than origin filtering during DDoS?  
   <details><summary>Answer</summary>
   Edge filtering drops traffic before it consumes scarce origin resources (CPU, PHP workers, DB connections, bandwidth).
   </details>

3. In what way is a backup strategy incomplete without restores?  
   <details><summary>Answer</summary>
   If restores are slow or fail, backups don’t meet RTO/RPO objectives and downtime/data loss still occur.
   </details>

4. Why is “smart” WordPress auto-updating paired with pre-update backups?  
   <details><summary>Answer</summary>
   Updates reduce vulnerability exposure but can break sites; backups enable rollback to a known-good state.
   </details>

5. What problem do SPF/DKIM/DMARC primarily solve?  
   <details><summary>Answer</summary>
   They reduce email spoofing by letting receivers verify authorized senders and signed messages and apply policy on failure.
   </details>

## ✅ Source coverage map

| Source section / point | What it says (1 line) | Where covered in this note |
|---|---|---|
| Title, author, date | “Here’s How We Keep Your Websites Safe at Hostinger”, by Gediminas Gasiulis, May 21, 2024 | Title; Source block; 📰 |
| Motivation | Attacks + new malware daily, so hosting security is a necessity | 📰 intro; §2 |
| Infrastructure (scope + footprint) | Customer projects stored on physical servers across 11 data centers, four continents | 📰 Infrastructure; §5.1; TL;DR |
| Data center operations model | Hostinger doesn’t own/operate DCs, chooses partners carefully | 📰 Physical Security; §5.1 |
| Physical security (controls) | Fences, guards, 24/7 CCTV, access control | 📰 Physical Security; §5.1 |
| Facility resilience | Redundant power/cooling and multiple network connections | 📰 Physical Security; §5.1 |
| Monitoring + maintenance | In-house team, 24/7 monitoring, scheduled maintenance, OS updates, security patches | 📰 Monitoring; §5.2 |
| “0-day” + failover/alerts | Patch/maintenance reduces exploitability, plus failover and alerts | 📰 Monitoring; §5.2 |
| Uptime guarantee | 99.9% uptime guarantee cited | 📰 Monitoring; §5.2; TL;DR |
| Web hardening modules | Mentions `mod_security` and a PHP-phase interception module (SQLi example) | 📰 Monitoring; §5.4; Prereq WAF |
| Continuous scanning | Scans systems/servers for vulnerabilities and malware, implements fixes | 📰 Monitoring; §5.2; §5.5 |
| Shared-hosting risk | Websites share resources, so one site can affect others | 📰 Website Security; §2; §5.5 |
| DDoS frequency | 2023 average 500 attacks/day targeting infrastructure | 📰 Firewall & DDoS; §6; TL;DR |
| WAF + DDoS filter + pentests | Uses WAF and DDoS traffic filter, assesses resilience via penetration tests | 📰 Firewall & DDoS; §5.3 |
| Traffic filtering model (image) | Source includes a simplified model of traffic filtering | §5.3 (recreated diagram) |
| CDN protection by plan | In-house CDN (Business + cloud) diverts malicious requests from origin | 📰 Firewall & DDoS; §4; §5.3 |
| Cloudflare for Website Builder | Website Builder uses Cloudflare CDN (250+ locations) | 📰 Firewall & DDoS; §5.3; TL;DR |
| Malware protection partner + scale | Partner Monarx identifies/cleans “hundreds of millions” annually, examples listed | 📰 Malware Protection; §5.5 |
| Malware scope + isolation claim | Endpoint+server coverage, all sites covered, malware on one site shouldn’t harm others | 📰 Malware Protection; §5.5; §9 |
| VPS malware license nuance | VPS detects malware; auto removal requires paid license | 📰 Malware Protection; §5.5 table |
| Backup schedules | Web (weekly/daily), cloud+Managed WooCommerce (daily), Builder (30 days), VPS (weekly + snapshot) | 📰 Backups; §5.6 |
| WordPress emphasis | WordPress powers roughly half their sites; extra security focus | 📰 WordPress Security; §5.7 |
| WP tools | Smart Automatic Updates (config + pre-update backups) and Vulnerabilities Scanner | 📰 WordPress Security; §5.7 |
| SSL certificates | Unlimited free SSL certs with automatic renewals; padlock indicates encryption | 📰 SSL; §5.8 |
| Access management | SSH included; Secure Access Manager for permissions/collaboration | 📰 Access Management; §5.9 |
| Domain security | Protected Nameservers mitigate DDoS/DNS tampering/redirection; WHOIS privacy offered | 📰 Domain Security; §5.10 |
| Brand impersonation | Recommends registering similar domains (`.net`, `.org`, etc.) | 📰 Domain Security; §5.10 |
| Email protection | ML + threat intel blocks 99.9% malicious content | 📰 Email Security; §5.11; TL;DR |
| Email auth defaults + response | SPF/DKIM/DMARC enabled by default; suspicious activity triggers suspension + notice | 📰 Email Security; §5.11 |
| Data security + compliance | GDPR/LGPD + DPA; DB protection, drive encryption, VPN, 2FA, least privilege, logs, OWASP | 📰 Data Security; §5.12 |
| Customer recommendations list | Strong passwords+2FA, no credential sharing (use Access Manager), secure networks, updates, antivirus, trusted plugins, backups, CAPTCHA/antispam forms | 📰 Tips; §1 prereqs; §5.9; §5.7 |
| Conclusion | Security measures + customer vigilance, support available | 📰 Conclusion; §11 |
| Author bio | Author role and focus described | 📰 retelling (author mentioned) |

## References

- [Here’s How We Keep Your Websites Safe at Hostinger](https://www.hostinger.com/blog/hostinger-security) (primary source)
- Related note (not consulted for this writeup): `notes/hostinger/hostinger-ddos-defense.md`

