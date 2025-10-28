# Secrets and TLS (mTLS) — Guidance for Jarvis Cyber Daemon

This document provides practical, low-risk steps to manage secrets and enable TLS between nodes for development and production.

## Goals

- Keep credentials out of source control.
- Use `.env` for local development.
- Use Docker secrets (or a secret manager) for production.
- Use mutual TLS (mTLS) or a service mesh for encrypted, authenticated inter-node communication.

## Local development (quick and safe)

1. Copy the example file:

```bash
cp .env.example .env
# Edit .env and set strong passwords
```

2. `docker-compose` will pick up `./.env` (services reference `env_file: ./.env`). This is suitable for a single-developer devbox but do NOT commit `.env` to Git.

3. For short-lived secrets on CI, use repository secrets (GitHub Actions) and inject them into the workflow environment.

## Using Docker secrets (recommended for staging/production)

Docker secrets are supported by Docker Swarm and newer Compose specifications. A minimal example snippet for a compose service:

```yaml
services:
  threat-node:
    image: jarvis/threat-node:latest
    secrets:
      - redis_password
      - minio_root_password

secrets:
  redis_password:
    file: ./secrets/redis_password.txt
  minio_root_password:
    file: ./secrets/minio_root_password.txt
```

- Create `./secrets` folder and keep files with 600 permissions.
- Deploy with `docker stack deploy` or a secrets-capable runtime.

## TLS and mTLS between nodes

For secure transport, prefer mTLS. There are two practical approaches:

A) Use a reverse-proxy/sidecar (recommended):
- Deploy Envoy, NGINX, or Traefik as a sidecar that terminates TLS for your service and handles mTLS to other services.
- Let the proxy manage certificates (ACME) and rotation.

B) Application-level TLS (manual):
- Generate CA and node certificates (example using OpenSSL):

```bash
# Create CA
openssl genrsa -out ca.key 4096
openssl req -x509 -new -nodes -key ca.key -sha256 -days 3650 -subj "/CN=jarvis-ca" -out ca.crt

# Create node key and CSR
openssl genrsa -out node.key 2048
openssl req -new -key node.key -subj "/CN=threat-node" -out node.csr
openssl x509 -req -in node.csr -CA ca.crt -CAkey ca.key -CAcreateserial -out node.crt -days 365
```

- Mount `node.crt`, `node.key`, and `ca.crt` into the container (e.g., `/etc/ssl/jarvis/`) and configure your HTTP client/server to use them.

Example FastAPI (uvicorn) with TLS (server side):

```bash
uvicorn src.main:app --host 0.0.0.0 --port 8000 --ssl-keyfile /etc/ssl/jarvis/node.key --ssl-certfile /etc/ssl/jarvis/node.crt
```

On the client side, validate server certs using `ca.crt` and present a client certificate if using mTLS.

## Certificate management

- For production, use an automated CA (Vault, Let's Encrypt, or an internal CA with rotation) rather than static certs.
- Consider using a service mesh (e.g., Istio) or secrets manager to handle certs and rotation.

## CI/CD and secret injection

- Use GitHub Actions secrets to store sensitive values. Inject them into the workflow either as env vars or create secret files during the job and mount them into containers for testing.

## Local helper: create secret files from `.env`

The repository includes a small helper script to create file-backed secret artifacts from your `.env` for local testing (not for production):

```bash
cp .env.example .env
# Edit .env with strong passwords
./scripts/create_secret_files.sh
```

This will write `./secrets/redis_password.txt` and `./secrets/minio_root_password.txt` (mode 600). Use `docker-compose.secrets.yml` or a secrets-capable runtime to consume them. The main `docker-compose.yml` also contains an optional commented `secrets:` block showing how to opt-in.

## Recommendations summary

- Development: `.env` with `.env.example` and never commit `.env`.
- Staging/Production: Docker secrets or a secret manager + sidecar/proxy for TLS/mTLS.
- Prefer sidecar/proxy or mesh for certificate rotation and simplified mTLS configuration.

If you want, I can:
- Convert `docker-compose.yml` to show a `secrets:` example inline.
- Add a small helper script to generate test CA/certs under `scripts/` for local dev.
- Add instructions to the repository README for rotating secrets.

Which would you like next? (I can implement the helper script and the compose secrets example.)
