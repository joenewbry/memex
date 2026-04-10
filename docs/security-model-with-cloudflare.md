# Security Model with Cloudflare

Replaces the NGROK-based model in `SECURITY_MODEL.md`. Memex now uses
Cloudflare Tunnel to expose the MCP server, which changes what we build
ourselves versus what Cloudflare handles for free.

## Architecture

```
Requester (Claude App / browser / Claude Code)
        │
        ▼
┌──────────────────────────────────────┐
│         Cloudflare Edge              │
│                                      │
│  1. DDoS protection (automatic)      │
│  2. TLS termination (automatic)      │
│  3. WAF rules (configurable)         │
│  4. Rate limiting (configurable)     │
│  5. Access policies (Zero Trust)     │
└──────────────────────────────────────┘
        │ (cloudflared tunnel)
        ▼
┌──────────────────────────────────────┐
│     Memex Security Middleware        │
│                                      │
│  1. Bearer token auth                │
│  2. Inbound guard (Ollama)           │
│  3. ── pass to MCP server ──         │
│  4. Outbound scrub (regex + guard)   │
│  5. Audit logger                     │
└──────────────────────────────────────┘
        │
        ▼
┌──────────────────────────────────────┐
│   MCP HTTP Server (port 8082)        │
│   ChromaDB + OCR data                │
└──────────────────────────────────────┘
```

The key change: Cloudflare handles layers 1-4 of the old model (DDoS, TLS,
rate limiting, basic access control). We only build the application-level
stuff (auth tokens, content guards, audit log).

## What Cloudflare Gives Us (Free Tier)

| Feature | NGROK (free) | Cloudflare Tunnel (free) |
|---------|-------------|------------------------|
| Stable URL | No (changes on restart) | Yes (your domain) |
| TLS | Yes | Yes |
| DDoS protection | No | Yes |
| WAF rules | No | Basic (5 custom rules) |
| Rate limiting | No | 1 rule free, more on paid |
| Access policies | No | Yes (Zero Trust, up to 50 users) |
| Bandwidth | Limited | Unlimited |
| Cost | Free (limited) / $8/mo | Free (with your domain) |

### Cloudflare Zero Trust (Free for <50 Users)

This is the biggest win. Cloudflare Access lets you gate who can reach
your tunnel without writing any auth code:

```
Cloudflare Access policy:
  Allow: emails ending in @alaskaair.com
  Allow: specific email recruiter@company.com
  Auth method: One-time PIN sent to email
```

The requester visits `memex.yourdomain.com`, Cloudflare prompts them to
enter their email, sends a PIN, and only lets them through if their email
matches the policy. No passwords to manage, no tokens to distribute.

This replaces:
- NGROK basic auth (password sharing)
- The email claim header (honor system)
- Time-limited token generation

All of that was DIY. Cloudflare does it better, for free, with actual
email verification instead of honor-system claims.

## What We Still Build

Cloudflare handles network security. We handle application security:

### 1. Bearer Token Auth

Even behind Cloudflare, the MCP server requires a Bearer token. This is
defense in depth — if someone bypasses Cloudflare (local network, direct
IP), they still can't query without a token.

```
Authorization: Bearer mxk_a8f2c1d9...
```

Tokens are stored in `/ssd/memex/config/api_keys.env` on Prometheus (or
`~/.memex/api_keys.env` for local setups). One token per instance.

### 2. Inbound Guard (Optional)

Ollama + a small model checks incoming queries for prompt injection and
abusive content. This is the same as before, but now it's optional because
Cloudflare Access already filters who can reach the server.

**When to use it:** If you're exposing Memex to people outside your org,
or if you want to block specific query patterns even from trusted users.

**When to skip it:** If Cloudflare Access limits your tunnel to known
emails and you trust those people. The guard adds ~100ms latency per
query and requires Ollama running.

### 3. Outbound Scrub (Regex)

This stays. No matter who's asking, we don't want API keys, passwords,
or SSNs in responses. The regex scrubber runs on every response:

```python
SECRET_PATTERNS = [
    (r'sk-ant-[a-zA-Z0-9_-]{20,}', '[REDACTED_ANTHROPIC_KEY]'),
    (r'sk-[a-zA-Z0-9_-]{20,}', '[REDACTED_API_KEY]'),
    (r'xai-[a-zA-Z0-9_-]{20,}', '[REDACTED_XAI_KEY]'),
    (r'eyJ[a-zA-Z0-9_-]+\.eyJ[a-zA-Z0-9_-]+\.[a-zA-Z0-9_-]+', '[REDACTED_JWT]'),
    (r'(?i)password\s*[:=]\s*\S+', '[REDACTED_PASSWORD]'),
    (r'\b\d{3}-\d{2}-\d{4}\b', '[REDACTED_SSN]'),
    (r'\b\d{4}[\s-]?\d{4}[\s-]?\d{4}[\s-]?\d{4}\b', '[REDACTED_CARD]'),
]
```

This is fast (<1ms), has zero dependencies, and catches the obvious stuff.
It's the one piece of security that always runs regardless of setup.

### 4. Audit Log

Every request is logged locally. Same as before:

```
~/.memex/audit/
├── 2026-02-09.jsonl
├── 2026-02-10.jsonl
└── ...
```

With Cloudflare, the log also gets the authenticated email (from the
`Cf-Access-Authenticated-User-Email` header that Cloudflare injects):

```json
{
  "timestamp": "2026-02-12T14:32:01Z",
  "requester_email": "recruiter@company.com",
  "requester_ip": "203.0.113.42",
  "cf_ray": "abc123",
  "query": "what kubernetes projects has this person worked on",
  "secrets_redacted": 0,
  "tool_called": "search-screenshots",
  "duration_ms": 342
}
```

The email is now verified by Cloudflare (not an honor-system header).

## Cloudflare Tunnel Setup

### Install

```bash
# macOS
brew install cloudflare/cloudflare/cloudflared

# Linux (Jetson)
curl -L https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-arm64 -o /usr/local/bin/cloudflared
chmod +x /usr/local/bin/cloudflared
```

### Create Tunnel

```bash
# Login to Cloudflare
cloudflared tunnel login

# Create a named tunnel
cloudflared tunnel create memex

# This creates a credentials file at:
# ~/.cloudflared/<tunnel-id>.json
```

### Configure

```yaml
# ~/.cloudflared/config.yml
tunnel: <tunnel-id>
credentials-file: /home/user/.cloudflared/<tunnel-id>.json

ingress:
  - hostname: memex.yourdomain.com
    service: http://localhost:8082
  - service: http_status:404
```

### DNS

```bash
# Point your subdomain to the tunnel
cloudflared tunnel route dns memex memex.yourdomain.com
```

### Run

```bash
# Foreground (testing)
cloudflared tunnel run memex

# As a service (production, on Jetson/server)
sudo cloudflared service install
sudo systemctl enable cloudflared
sudo systemctl start cloudflared
```

### Add Access Policy (Optional but Recommended)

In the Cloudflare Zero Trust dashboard (`one.dash.cloudflare.com`):

1. Applications → Add an application → Self-hosted
2. Application domain: `memex.yourdomain.com`
3. Policy: Allow emails matching `*@yourdomain.com`
4. Or: Allow specific emails (for sharing with recruiters, collaborators)
5. Authentication: One-time PIN (sent to their email)

## Security Layers: Before and After

### Before (NGROK)

| Layer | Implementation | Quality |
|-------|---------------|---------|
| DDoS | None | Exposed |
| TLS | NGROK handles | OK |
| Rate limiting | DIY in-memory counter | Fragile |
| Access control | NGROK basic auth (shared password) | Weak |
| Identity | Honor-system email header | Fake-able |
| Content guard | Ollama + Qwen3Guard | Decent |
| Secret scrubbing | Regex patterns | Solid |
| Audit log | Local JSONL | Solid |

### After (Cloudflare)

| Layer | Implementation | Quality |
|-------|---------------|---------|
| DDoS | Cloudflare (automatic) | Enterprise-grade |
| TLS | Cloudflare (automatic) | Enterprise-grade |
| Rate limiting | Cloudflare rules | Reliable |
| Access control | Cloudflare Zero Trust | Verified email |
| Identity | Cf-Access-Authenticated-User-Email | Verified |
| Content guard | Ollama (optional, for untrusted users) | Decent |
| Secret scrubbing | Regex patterns | Solid |
| Audit log | Local JSONL + CF headers | Better |

Five layers improved, two stay the same, one becomes optional.

## Multi-Instance (Prometheus Setup)

On the Jetson, Cloudflare Tunnel exposes the FastAPI server that handles
multiple Memex instances via path-based routing:

```
memex.yourdomain.com/personal/mcp  → Personal instance
memex.yourdomain.com/walmart/mcp   → Walmart instance
memex.yourdomain.com/alaska/mcp    → Alaska instance
```

Each instance has its own Bearer token. Cloudflare Access gates who can
reach the tunnel at all, then Bearer tokens separate instance access.

```
Layer 1: Cloudflare Access    → "Is this person allowed to reach Memex?"
Layer 2: Bearer token          → "Which instance are they allowed to query?"
Layer 3: Outbound scrub        → "Is the response safe to return?"
```

## What We Dropped

Things from the old model that Cloudflare replaces:

| Old Thing | Why It's Gone |
|-----------|--------------|
| NGROK basic auth | Cloudflare Access is better (verified email vs shared password) |
| X-Requester-Email header | Cloudflare injects verified email automatically |
| DIY rate limiter | Cloudflare rate limiting is more reliable |
| Time-limited tokens | Cloudflare Access policies can be time-bounded |
| `memex invite` command | Just add their email to the Cloudflare Access policy |

## What This Doesn't Solve (Same as Before)

- **Determined attackers with valid access** — if someone passes Cloudflare
  Access and has a Bearer token, they can query anything the MCP exposes.
  The outbound scrub catches secrets but can't prevent social engineering.
- **Screenshot content** — regex catches text patterns, not visual content.
- **Model hallucinations** — if using the Ollama guard, it can false-positive
  or false-negative. Regex is the reliable backstop.
- **Local network access** — Cloudflare only protects the tunnel. If someone
  is on your LAN, they could hit port 8082 directly. Use firewall rules or
  bind to localhost if this matters.

## Implementation Priority

1. **Cloudflare Tunnel setup** — 15 minutes, replaces NGROK entirely
2. **Outbound regex scrubbing** — 30 minutes, zero dependencies (keep this)
3. **Audit log with CF headers** — 1 hour, read `Cf-Access-Authenticated-User-Email`
4. **Cloudflare Access policy** — 10 minutes in dashboard, replaces all DIY auth
5. **Cloudflare rate limiting rule** — 5 minutes in dashboard
6. **Ollama guard** — only if exposing to untrusted users (2-3 hours)

Total for a production-ready setup: under 2 hours, most of it in the
Cloudflare dashboard clicking buttons instead of writing code.
