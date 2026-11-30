# MarketHub – Docker Containerization Guide

Welcome to the comprehensive containerization guide for **MarketHub**. This document covers prerequisites, architecture, local development, database backup & restoration, Alembic migrations, troubleshooting, and production deployment.

---

## 1. Architecture Overview

MarketHub is containerized into four core services communicating over an internal Docker bridge network (`markethub-network`):

```
                        +---------------------------------------------+
                        |                 User Browser                |
                        +---------------------------------------------+
                                       |              |
                      Frontend (5173)  |              |  Backend API (8000)
                                       v              v
+-----------------------------------------------------------------------------------------+
| Docker Network (`markethub-network`)                                                    |
|                                                                                         |
|   +--------------------------+                      +-------------------------------+   |
|   |    markethub-frontend    |                      |       markethub-backend       |   |
|   |    Node 22 / Vite HMR    |                      |    FastAPI (Python 3.13)      |   |
|   |    Port: 5173            |                      |    Port: 8000                 |   |
|   +--------------------------+                      +-------------------------------+   |
|                                                              |             |            |
|                                         postgres:5432        |             |            |
|                                         +--------------------+             |            |
|                                         |                                  |            |
|                                         v                                  v            |
|                         +------------------------------+     +------------------------+ |
|                         |      markethub-postgres      |     |  markethub-meilisearch | |
|                         |      PostgreSQL 17 Alpine    |     |  Meilisearch v1.12     | |
|                         |      Host: 5433 / Cont: 5432 |     |  Host: 7701 / Cont: 7700 |
|                         +------------------------------+     +------------------------+ |
|                                         |                                  |            |
|                                         v                                  v            |
|                                 Named Volume                       Named Volume         |
|                          (markethub_postgres_data)          (markethub_meilisearch_data)|
+-----------------------------------------------------------------------------------------+
                                          |
                                          | (host.docker.internal:host-gateway)
                                          v
                         +-----------------------------------+
                         | Windows Host: Ollama LLM / Embed  |
                         | Port: 11434 (qwen3:4b / nomic)    |
                         +-----------------------------------+
```

---

## 2. Port Allocation Reference

To prevent conflicts with existing local services running on Windows, Docker Compose maps development host ports as follows:

| Service | Internal Docker Port | Host Exposed Port | URL |
| :--- | :--- | :--- | :--- |
| **Frontend** | `5173` | `5173` | [http://localhost:5173](http://localhost:5173) |
| **Backend API** | `8000` | `8000` | [http://localhost:8000](http://localhost:8000) |
| **Swagger Docs** | `8000` | `8000` | [http://localhost:8000/docs](http://localhost:8000/docs) |
| **PostgreSQL** | `5432` | `5433` (configurable) | `localhost:5433` |
| **Meilisearch** | `7700` | `7700` (configurable) | [http://localhost:7700](http://localhost:7700) |

---

## 3. Prerequisites

1. **Docker Desktop** (version 24.0+ recommended) with WSL2 backend enabled.
2. At least **5–10 GB** free space on the host drive (e.g. Drive C:\ or D:\).
3. (Optional) **Ollama** installed on Windows host if local LLM or embeddings fallback is desired (`ollama run nomic-embed-text` / `ollama run qwen3:4b`).

---

## 4. Environment Configuration

1. Copy `.env.example` to `.env`:
   ```bash
   cp .env.example .env
   ```
2. Adjust environment variables as needed:
   - `JWT_SECRET_KEY`: Minimum 32-character secure secret string.
   - `GROQ_API_KEY`: Your Groq API key for AI features.
   - `POSTGRES_HOST_PORT`: Defaults to `5433` so it never conflicts with local PostgreSQL (port 5432).
   - `MEILI_HOST_PORT`: Defaults to `7701` so it never conflicts with local Meilisearch (port 7700).

> [!NOTE]
> Never commit `.env` containing production passwords or API keys to version control. The repository `.gitignore` automatically excludes `.env`.

---

## 5. Quick Start (Development)

### Build all images:
```bash
docker compose build
```

### Start all services in the background:
```bash
docker compose up -d
```

### View running container status:
```bash
docker compose ps
```

### Follow live service logs:
```bash
docker compose logs -f
```

To follow logs of an individual service:
```bash
docker compose logs -f backend
docker compose logs -f frontend
docker compose logs -f postgres
docker compose logs -f meilisearch
```

### Stop containers safely:
```bash
docker compose down
```

---

## 6. Critical Difference: `down` vs `down -v`

> [!CAUTION]
> **Understand this difference to avoid accidental data loss:**
>
> - `docker compose down`: Stops and removes the active containers and networks. **All data in named volumes (`markethub_postgres_data`, `markethub_meilisearch_data`, `uploads_data`) is safely preserved.**
> - `docker compose down -v`: Stops and removes containers, networks, **AND permanently deletes all named volumes**. Running this command will wipe your Docker PostgreSQL database and Meilisearch index completely!

---

## 7. Database Backup & Restore

### Automatic Initial Seed
On the very first run of `markethub-postgres`, Docker Compose mounts:
```
./backups/postgres_backup_pre_docker.sql:/docker-entrypoint-initdb.d/01_init.sql:ro
```
This automatically restores all **37 tables, 1598 users, 2287 products, orders, and sequences** into the Docker database without any manual commands.

### Creating a Backup from Docker Database
To create a fresh backup of the database running inside the Docker container:
```bash
docker compose exec postgres pg_dump -U postgres -d markethub -F c -b -v -f /tmp/backup.dump
docker compose cp postgres:/tmp/backup.dump ./backups/postgres_docker_backup.dump
```

### Manual Restoration into Docker Database
If you ever need to manually restore a plain SQL dump into Docker PostgreSQL:
```bash
docker compose exec -T postgres psql -U postgres -d markethub < ./backups/postgres_backup_pre_docker.sql
```

---

## 8. Alembic Migrations

To inspect or run database migrations against the Docker PostgreSQL database:

### Check Current Migration Revision:
```bash
docker compose exec backend alembic current
```

### Upgrade to Latest Head:
```bash
docker compose exec backend alembic upgrade head
```

### Generate a New Migration Revision:
```bash
docker compose exec backend alembic revision --autogenerate -m "describe_changes"
```

---

## 9. Running Tests

### Backend Unit & Integration Tests:
Run pytest directly inside the backend container:
```bash
docker compose exec backend pytest -v
```

Run a specific test module:
```bash
docker compose exec backend pytest tests/test_google_auth.py -v
docker compose exec backend pytest tests/search/test_ai_product_discovery.py -v
```

### Frontend Type Check & Build:
Run Vite type checking and build inside the development container:
```bash
docker compose exec frontend npm run build
```

---

## 10. AI & Windows Host Integration

- **Groq API**: Primary LLM provider configured via `GROQ_API_KEY`.
- **Windows Host Ollama**: Routed seamlessly via Docker `extra_hosts`:
  ```yaml
  extra_hosts:
    - "host.docker.internal:host-gateway"
  ```
  The backend container accesses Ollama on `http://host.docker.internal:11434`.
- **Semantic Embeddings**: Generated via `nomic-embed-text` and stored as vector embeddings in PostgreSQL JSONB.

---

## 11. Production Deployment

MarketHub includes an optimized production override in `docker-compose.prod.yml`:

- **Nginx Web Server**: Serves compiled React assets, handles SPA client-side routing, enables Gzip compression, and reverse proxies `/api/` and `/uploads/` directly to the backend.
- **Private Data Tier**: PostgreSQL and Meilisearch expose no public host ports; they communicate strictly over the internal isolated Docker network (`markethub-network-prod`).
- **Single Public Entrypoint**: Port `80` (or `443` with SSL termination).

### Deploying to Production:
1. Ensure your production `.env` is populated with strong secrets.
2. Build and launch:
   ```bash
   docker compose -f docker-compose.prod.yml build
   docker compose -f docker-compose.prod.yml up -d
   ```
3. Check status:
   ```bash
   docker compose -f docker-compose.prod.yml ps
   ```

---

## 12. Troubleshooting Common Issues

| Issue | Cause | Resolution |
| :--- | :--- | :--- |
| `Conflict: The container name "/..." is already in use` | A container from a previous crashed run exists. | Run `docker rm -f <container_name>` and restart. |
| `read-only file system` or disk space error | Docker WSL2 virtual disk filled up the host drive. | Free up disk space on C:\ or move Docker WSL data to D:\ in Docker Desktop Settings ➔ Resources ➔ Advanced. |
| `port is already allocated: 5432 / 7700` | Local PostgreSQL or Meilisearch is running on the host. | Keep default Docker host port mappings (`5433` for DB, `7701` for Meilisearch) defined in `docker-compose.yml`. |
| `Ollama connection refused` | Ollama on Windows host is not running or listening. | Start Ollama on Windows and verify `http://localhost:11434/api/tags` responds in browser. |
| Backend unhealthy | Missing environment variables or database not ready. | Check `docker compose logs backend` to inspect Python traceback. |
