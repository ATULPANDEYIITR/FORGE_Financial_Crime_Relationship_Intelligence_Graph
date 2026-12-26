# Changelog

## Unreleased

- Add a responsive analyst workbench for dashboards, entity and transaction entry, signals, graph exploration, investigations, and audit review.
- Serve the workbench and assets through FastAPI with a restrictive content-security policy, no-store API responses, and browser security headers.
- Keep the API key in browser memory only; do not persist it in local or session storage.
- Package frontend assets in built distributions and add Compose process, memory, CPU, temporary-filesystem, and log limits.

## 0.2.0 - 2026-12-26

- Add the responsive API-connected analyst workbench.
- Add validated atomic CSV data ingestion.


- Add a responsive analyst workbench for dashboards, entity and transaction entry, signals, graph exploration, investigations, and audit review.
- Serve the workbench and assets through FastAPI with a restrictive content-security policy, no-store API responses, and browser security headers.
- Keep the API key in browser memory only; do not persist it in local or session storage.
- Package frontend assets in built distributions and add Compose process, memory, CPU, temporary-filesystem, and log limits.

## 0.2.0 - 2026-12-26

- Add the responsive API-connected analyst workbench.
- Add validated atomic CSV data ingestion.


- Add validated CSV ingestion for entity and transaction records, with 50,000-row file caps, dry-run database validation, atomic batch writes, and correlated audit events.

- Enforce graph relationship caps during analysis and report truncated snapshots.
- Add supporting transaction IDs to velocity, counterparty-hub and circular-flow alerts.
- Return HTTP 503 when database readiness checks fail.
- Require API keys to contain at least 32 characters and reject example placeholders or unsafe non-local binds.
- Add a Docker build-context ignore file and leave the example API key blank.
- Add request-correlated audit events for entity creation, transaction creation, and investigation views, with application-level append-only triggers.
- Version SQLite schema migrations, preserve version-0 records during the version-1 upgrade, and reject databases from newer unsupported versions.
- Make health checks validate database schema, audit triggers, and foreign-key integrity; reject databases with orphaned transaction references.
- Reject INSERT OR REPLACE attempts against existing audit event IDs and require all three append-only guards during backup verification.
- Map only primary-key/unique constraint failures to duplicate-record conflicts; preserve other SQLite integrity failures and transaction rollbacks.
- Publish SQLite backup and restore files with POSIX mode 0600; retain Windows directory ACL inheritance.
- Return a snapshot-consistent total audit-event count alongside each paginated audit page.
- Run CI across Ubuntu and Windows with Python 3.11, 3.12, and 3.13; add end-to-end backup/verify/restore CLI coverage.
- Build and smoke-test the Docker Compose service in hosted CI, including health, API-key authorization, and restricted container settings.
- Inspect effective Docker runtime state in CI to verify the non-root UID, read-only root filesystem, dropped capabilities, no-new-privileges, and loopback-only host binding.
- Add verified SQLite online backups, integrity/schema checks, and non-overwriting restore to a new path.
- Read analysis records, subject entities, and source counts from one consistent SQLite snapshot.
- Add stable offset pagination for entity and transaction list routes.
- Make investigation transaction limits configurable and expose match counts and truncation metadata.
- Validate numeric, host, port, threshold and log-level settings for environment-loaded and directly constructed Settings objects.
- Pass the GitHub Actions matrix on Python 3.11, 3.12 and 3.13 with Ruff clean and 22 tests passing.

## 0.1.0 - 2026-12-23

- Replace the initialization placeholder with a FastAPI relationship-intelligence service.
- Add SQLite entity and transaction persistence with validation and duplicate protection.
- Add NetworkX relationship analysis and explainable investigative signals.
- Add summary, alert, graph, health, and entity-investigation endpoints.
- Add opt-in synthetic demo data, API-key protection, Python packaging, automated tests, CI, and Docker deployment files.
