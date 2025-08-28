# deployment-xray-server
Docker deployment for Xray server

## Intro

Server: VLESS + TLS + Let's Encrypt (Cloudflare API) + Cloudflare DNS + Xray Docker

Client: Stash / Shadowrocket

### Preparation

- Cloudflare Domain & API Token

- 443 Port

## Server

### 1. Env

```yaml
x-environment: &shared-env
  DOMAIN: your-domain.com
  CF_Token: your_cloudflare_api_token
```

### 2. Setup

```bash
mkdir -p certs

docker-compose up -d

docker-compose logs -f

cp certbot/a.b.c_ecc/fullchain.cer certs/
cp certbot/a.b.c_ecc/a.b.c.key certs/
```

### 3. Issue Cert

```bash
docker exec -it certbot sh

~/.acme.sh/acme.sh --issue --dns dns_cf -d $DOMAIN \
  --key-file "/acme.sh/certs/$KEY_NAME" \
  --fullchain-file "/acme.sh/certs/$CERT_NAME" --force
```

## Client

Ref to `/example`.