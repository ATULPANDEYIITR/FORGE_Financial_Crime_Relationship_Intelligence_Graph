# FORGE Deployment Guide

## Deployment boundary

The supplied Compose deployment is a hardened local service baseline. It is not a turnkey public-cloud deployment. Compose binds port 8000 to host loopback only, requires a non-placeholder API key for its non-local container listener, and persists the SQLite database in the `forge-data` named volume.

Do not publish the container port directly to the internet. Remote access needs a reviewed TLS-terminating reverse proxy, network controls, secrets management, backups, monitoring, and an institution-approved identity/access design.

## 1. Prepare the environment

From the repository root:

```bash
cp .env.example .env
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Put the generated value in `FORGE_API_KEY` inside `.env`. Keep `.env` out of version control. The key must contain at least 32 characters and must not be an example placeholder.

Validate the resolved Compose configuration:

```bash
docker compose config --quiet
```

## 2. Build and start

```bash
docker compose build --pull
docker compose up -d
docker compose ps
docker compose logs --tail=100 forge
```

Open the workbench on the Docker host at http://127.0.0.1:8000/. The API health endpoint is http://127.0.0.1:8000/api/v1/health. Use the connection dialog to enter the API key. The interactive API reference is available at http://127.0.0.1:8000/docs.

## 3. Runtime controls

The Compose service configures:
- Non-root `forge` user from the image.
- Read-only container root filesystem.
- Linux capabilities dropped.
- `no-new-privileges`.
- Loopback-only host port publishing.
- A small no-execute, non-setuid temporary filesystem.
- PID, memory, and CPU limits.
- Rotating JSON container logs.
- The Dockerfile health check.

Hosted CI inspects the effective container configuration and exercises the health and API-key behavior. These controls reduce container exposure; they do not replace host patching, network policy, secrets rotation, or an external security review.

## 4. Database backups

The database is stored at `/data/forge.db` inside the container and in the named `forge-data` volume. Create a consistent SQLite online backup inside that volume:

```bash
docker compose exec forge forge backup --destination /data/forge-backup.sqlite3
docker compose exec forge forge verify-backup /data/forge-backup.sqlite3
```

Copy the backup off-host using an approved encrypted transfer and storage process. The backup contains sensitive entity and transaction data. FORGE does not encrypt the database or backup at rest. Protect the host volume and exported backup with encryption, access restrictions, retention controls, and access auditing.

## 5. Restore to a new database path

FORGE deliberately refuses to overwrite an existing database file. Restore a verified backup to a new file in the persistent data volume:

```bash
docker compose exec forge forge restore /data/forge-backup.sqlite3 --destination /data/forge-restored.db
docker compose exec forge forge verify-backup /data/forge-restored.db
docker compose stop forge
```

Change `FORGE_DATABASE_PATH` in `compose.yaml` from `/data/forge.db` to `/data/forge-restored.db`, then restart:

```bash
docker compose up -d
docker compose ps
docker compose logs --tail=100 forge
```

Verify the health endpoint and investigate expected records before accepting new writes. Retain the previous database and backup until the restore is reviewed. Do not delete the named volume as part of routine shutdown.

## 6. Upgrade

```bash
docker compose build --pull
docker compose up -d
docker compose ps
docker compose logs --tail=100 forge
```

Back up the database before application upgrades. Schema migrations are versioned in SQLite and the application rejects a database version newer than it supports. Review changelog entries and run validation in a non-production environment before upgrading a governed dataset.

## 7. Stop and inspect

```bash
docker compose stop
docker compose ps
docker compose logs --tail=200 forge
```

`docker compose down` removes the container and network but preserves the named volume unless the volume-removal option is explicitly supplied. Never use `docker compose down --volumes` as an ordinary shutdown command.

## 8. Operational limitations

The repository does not include a cloud deployment, managed database, reverse proxy, TLS certificate management, encrypted storage, central log pipeline, alerting system, backup scheduler, restore automation, or production monitoring service. Configure and test those components in the target environment before any production use.
