# Home Assistant — Customer Deployment

Docker-based Home Assistant stack for customer deployment.
Designed to run on Ubuntu Server 24.04 LTS.

## Stack

| Container | Image | Port |
|-----------|-------|------|
| Home Assistant (Production) | `ghcr.io/home-assistant/home-assistant` | `8123` |
| Home Assistant (Testing) | `ghcr.io/home-assistant/home-assistant` | `8124` |
| WireGuard VPN | `linuxserver/wireguard` | `51820/udp` |
| AdGuard Home | `adguard/adguardhome` | `3000`, `53` |
| DuckDNS | `linuxserver/duckdns` | — |

## Requirements

- Ubuntu Server 24.04 LTS
- Docker + Docker Compose
- Port `51820/udp` open on router (for WireGuard)
- DuckDNS account and token

## Setup

### 1. Clone the repository
```bash
git clone git@github.com:yourusername/ha-project.git
cd ha-project
```

### 2. Create your environment file
```bash
# For local/dev network
cp .env.example .env.local

# For client network
cp .env.example .env.cliente
```

Edit the file with your network values.

### 3. Start the stack
```bash
# Dev environment
docker compose --env-file .env.local up -d

# Client environment
docker compose --env-file .env.cliente up -d
```

### 4. Verify containers are running
```bash
docker compose ps
```

## Environments

| File | Network | Purpose |
|------|---------|---------|
| `.env.local` | `192.168.x.x` | Development & testing |
| `.env.cliente` | `10.0.x.x` | Customer production |

> ⚠️ Never commit `.env.local` or `.env.cliente` — they are in `.gitignore`

## Project Structure

```
ha-project/
├── docker-compose.yml       # Main stack definition
├── .env.example             # Environment template
├── .env.local               # Dev network (gitignored)
├── .env.cliente             # Client network (gitignored)
├── .gitignore
├── claude.md                # AI agent definition
├── memory.md                # Project state and decisions
└── client-docs/
    └── technical-documentation.md
```
