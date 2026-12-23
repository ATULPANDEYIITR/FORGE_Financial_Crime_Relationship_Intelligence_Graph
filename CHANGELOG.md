# Changelog

## Unreleased

- Enforce graph relationship caps during analysis and report truncated snapshots.
- Add supporting transaction IDs to velocity, counterparty-hub and circular-flow alerts.
- Return HTTP 503 when database readiness checks fail.
- Require API keys to contain at least 32 characters and reject example placeholders or unsafe non-local binds.
- Add a Docker build-context ignore file and leave the example API key blank.
- Add request-correlated audit events for entity creation, transaction creation, and investigation views, with application-level append-only triggers.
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
