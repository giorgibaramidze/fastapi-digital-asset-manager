# Digital Asset Manager API

A production-oriented backend API for client agencies to manage projects and asynchronously process digital assets (images, videos, audio, and logos) across PostgreSQL, PgBouncer, MongoDB, Redis, MinIO, and Celery.

---

## Architecture

```mermaid
flowchart LR
    Client["Client / Swagger UI"] --> Nginx["Nginx (:80 Reverse Proxy + Rate Limit)"]
    Nginx --> API["Gunicorn + UvicornWorkers (:8000)"]
    API --> PgBouncer["PgBouncer (:6432 -> :5432)"]
    PgBouncer --> Postgres["PostgreSQL 16 (Users, Agencies, Projects)"]
    API --> Redis["Redis 7 (OTP, JWT Blacklist, ID Counter, Broker)"]
    API --> Mongo["MongoDB 8 (Asset Metadata)"]
    API --> MinIO["MinIO S3 (Pre-signed URLs)"]
    Redis --> Worker["Celery Worker"]
    Worker -->|"Resize & Upload"| MinIO
    Worker -->|"Save Metadata"| Mongo
    Worker -->|"Send OTP Emails"| Mailpit["Mailpit SMTP (:1025 / UI :8025)"]
```

### Store Responsibilities

| Service | Purpose |
|---|---|
| **Nginx + Gunicorn (`UvicornWorker`)** | Production reverse proxy (55MB upload cap, gzip, IP rate limiting, `X-Forwarded-*` headers) in front of multi-process ASGI workers (`gunicorn.conf.py`). |
| **PostgreSQL + PgBouncer** | Relational data (`users`, `agencies`, `projects`), ownership constraints, and cascading deletes via SQLAlchemy 2 (async) & Alembic, pooled through PgBouncer in `transaction` mode. |
| **MongoDB** | Flexible asset metadata (`asset_id`, `agency_id`, `project_id`, `filename`, `content_type`, `formats`), one collection per `AssetType`. |
| **MinIO (S3)** | Binary object storage with one bucket per `AssetType` and temporary pre-signed download URLs. |
| **Redis** | Atomic `asset:id:counter`, single-use refresh token blacklist (`SET NX`), OTP storage/cooldown/lockout, and Celery message broker. |
| **Celery + Pillow** | Background image variant generation (`base`, `vertical`, `landscape`, `square`, `portrait`), storage cleanup, and verification email delivery. |
| **Mailpit** | Local SMTP catch-all server for testing 6-digit OTP email verification. |

---

## Key Features

- **Authentication & Security**: Argon2 password hashing (`pwdlib`), JWT access/refresh tokens, atomic refresh token rotation & logout revocation, 6-digit OTP email verification with brute-force lockout and resend cooldown.
- **Ownership & IDOR Protection**: All agency, project, and asset operations enforce strict owner verification at the repository query layer.
- **Streaming Upload Guard**: Chunked upload reader rejects oversized payloads (`413`) before buffering large files in memory, and validates MIME types against `AssetType`.
- **Reliable Background Processing**: `task_acks_late=True`, exponential backoff retries, idempotent Mongo upserts, and post-commit cascade cleanup across Postgres, MongoDB, and MinIO.
- **Unified Error Handling**: Consistent `{ "error_code": ..., "detail": ... }` JSON responses across custom `AppException` errors, validation failures, and unexpected server errors.

---

## Quick Start

### 1. Environment Setup

```bash
cp .env.example .env
```

Generate a strong `SECRET_KEY` and set it in `.env`:

```bash
openssl rand -hex 32
```

> **MinIO License Note**: `docker-compose.yaml` uses `quay.io/minio/aistor/minio:latest` and mounts `./minio.license:/minio.license:ro`. Place your `minio.license` file in the project root before starting MinIO (`.gitignore` excludes it from Git).

### 2. Start Development Stack

```bash
docker compose up -d --build
```

The API container automatically runs `alembic upgrade head` through PgBouncer before starting Uvicorn (`--reload`).

### 3. Start Production Stack (`Nginx` + `Gunicorn`)

`docker-compose.prod.yaml` runs the container as non-root `appuser`, serves FastAPI through **Gunicorn + `uvicorn-worker`** (`gunicorn.conf.py`), places **Nginx** in front on port `80` (`client_max_body_size 55M`, gzip, IP rate limiting), and keeps PostgreSQL, PgBouncer, Redis, MongoDB, and admin UIs unexposed outside the Docker network:

```bash
docker compose -f docker-compose.prod.yaml up -d --build
```

Swagger UI is then served via Nginx at **http://localhost/docs**.

### 4. Service URLs (Development)

| Service | URL |
|---|---|
| **Swagger UI (API Docs)** | http://localhost:8000/docs |
| **Mailpit (OTP Emails)** | http://localhost:8025 |
| **MinIO Console** | http://localhost:9001 |
| **Flower (Celery Monitor)** | http://localhost:5555 |
| **Adminer (PostgreSQL UI)** | http://localhost:8080 |
| **Mongo Express** | http://localhost:8081 |
| **RedisInsight** | http://localhost:5540 |

---

## API Endpoints (`/api/v1`)

### Authentication (`/auth`)
- `POST /auth/register` — Register a new user and enqueue a 6-digit verification OTP email.
- `POST /auth/verify-email` — Verify email with the 6-digit OTP code.
- `POST /auth/resend-verification` — Request a new verification OTP (60s cooldown).
- `POST /auth/login` — Authenticate via OAuth2 password form and obtain access & refresh tokens.
- `POST /auth/refresh` — Rotate refresh token and receive a new token pair.
- `POST /auth/logout` — Revoke a refresh token.

### Agencies (`/agencies`)
- `POST /agencies` — Create a client agency.
- `GET /agencies` — List owned agencies.
- `GET /agencies/{agency_id}` — Get a specific owned agency.
- `DELETE /agencies/{agency_id}` — Delete agency, cascade projects in Postgres, and enqueue Mongo/MinIO bulk asset cleanup.

### Projects
- `POST /agencies/{agency_id}/projects` — Create a project under an owned agency.
- `GET /agencies/{agency_id}/projects` — List projects for an owned agency.
- `GET /projects/{project_id}` — Get a specific owned project.
- `DELETE /projects/{project_id}` — Delete project and enqueue Mongo/MinIO bulk asset cleanup.

### Assets
- `POST /projects/{project_id}/assets` — Upload an asset (`images`, `logos`, `videos`, `audio`); returns `202 Accepted` while Celery processes variants in the background.
- `GET /projects/{project_id}/assets` — List project assets (optional `?asset_type=` filter).
- `GET /agencies/{agency_id}/assets` — List agency assets (optional `?asset_type=` filter).
- `GET /projects/{project_id}/assets/{asset_type}/{asset_id}/download` — Generate a pre-signed MinIO download URL (`?format=base|vertical|landscape|square|portrait`).
- `DELETE /projects/{project_id}/assets/{asset_type}/{asset_id}` — Enqueue asynchronous deletion from MongoDB and MinIO (`202 Accepted`).

---

## Running Tests

The test suite runs unit tests and full integration tests against isolated test databases (`asset_manager_test` in PostgreSQL & MongoDB, Redis `DB 15`, and transactional `SAVEPOINT` rollbacks):

```bash
docker compose exec api pytest
```

Generate an HTML coverage report:

```bash
docker compose exec api pytest --cov-report=html
```

---

## Project Structure

```text
app/
├── api/v1/          # Versioned API router registration
├── core/            # Config, security (JWT/Argon2), enums, schemas, logging, global exceptions
├── db/              # Async SQLAlchemy engine (PgBouncer-safe), Base, TimestampMixin, model registry
├── managers/        # External service wrappers (Redis, MongoDB, MinIO, Pillow, SMTP Email)
├── modules/         # Domain modules (users, auth, agencies, projects, assets)
└── tasks/           # Thin Celery background tasks (assets, email)
alembic/             # Database migrations
nginx/default.conf   # Production Nginx reverse proxy & rate limiting config
gunicorn.conf.py     # Gunicorn multi-worker ASGI configuration
docker-compose.prod.yaml
tests/
├── conftest.py      # Savepoint-rolled-back DB, Redis DB 15, Mongo test DB, MinIO, AsyncClient
├── unit/            # Security, image processor, and Celery task unit tests
└── integration/     # End-to-end API integration tests
```
