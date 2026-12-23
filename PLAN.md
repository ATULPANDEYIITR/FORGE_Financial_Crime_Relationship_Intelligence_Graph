# FORGE delivery plan

## Definition of done

- [x] Establish project purpose and preserve the starting revision.
- [x] Provide validated entities and transaction ingestion.
- [x] Persist records in SQLite with referential integrity and indexes.
- [x] Build a directed relationship graph from posted transactions.
- [x] Emit explainable signals for high-value activity, transaction velocity, high-degree counterparties, and short directed cycles.
- [x] Provide bounded graph, alert, summary, and entity-investigation API endpoints.
- [x] Enforce graph edge limits during analysis and clearly report truncated snapshots.
- [x] Attach supporting transaction IDs to velocity, counterparty-hub, and circular-flow signals with an evidence truncation flag.
- [x] Return HTTP 503 when database readiness checks fail.
- [x] Reject weak API keys, placeholders and non-local binds without a sufficiently long key.
- [x] Validate finite thresholds, integer limits, caps, host, port and log level for direct Settings construction.
- [x] Add bounded offset pagination with deterministic ordering for entity and transaction list endpoints.
- [x] Add configurable investigation transaction limits and explicit matched/returned/truncation metadata.
- [x] Read analysis entities, transactions, source counts, and investigation subject from one consistent SQLite read transaction.
- [x] Create consistent SQLite backups with integrity/schema verification.
- [x] Restore verified backups to a new destination without overwriting existing database files.
- [x] Restrict POSIX backup and restore file permissions and test platform-specific permission behavior.
- [x] Record entity creation, transaction creation, and successful investigation views in a correlated audit trail.
- [x] Protect audit events from ordinary SQL updates and deletes; verify the protection triggers in backup checks.
- [x] Block replacement of existing audit event IDs and require all three audit-protection triggers.
- [x] Expose paginated, API-key-protected audit events and server-generated request correlation IDs.
- [x] Version SQLite schema changes, migrate version-0 databases transactionally, and reject unsupported future schema versions.
- [x] Include schema and audit-trigger checks in database readiness responses.
- [x] Check foreign-key consistency during readiness and backup verification.
- [x] Return snapshot-consistent total counts for paginated audit-event responses.
- [x] Run the CI matrix on Ubuntu and Windows for Python 3.11, 3.12, and 3.13.
- [x] Build and smoke-test the Docker Compose service in hosted CI, including health and API-key behavior.
- [x] Inspect effective Docker runtime user, root filesystem, capabilities, security options, and loopback-only host binding in CI.
- [x] Cover backup, verification, and restore CLI commands end to end.
- [x] Protect API data routes with an optional API key and default to localhost binding.
- [x] Map only actual unique-key violations to duplicate conflicts and preserve rollback behavior for other integrity failures.
- [x] Add tests for behavior, validation, conflicts, authorization, and persistence.
- [x] Add Python packaging, CI, Docker, and Compose configuration.
- [x] Document setup, API usage, thresholds, architecture, security limits, and troubleshooting.
- [ ] Verify a fresh Git clone can install, build, test, and run using only this README (blocked by unavailable DNS resolution to github.com in this runtime).
- [x] Confirm hosted CI for the earlier hardening pass: run #7 passed Ruff and all 18 tests on Python 3.11, 3.12, and 3.13.
- [x] Confirm hosted CI for the third hardening pass: run #9 passed Ruff and all 22 tests on Python 3.11, 3.12, and 3.13.
- [x] Confirm hosted CI for the documentation follow-up: run #10 passed Ruff and all 22 tests on Python 3.11, 3.12, and 3.13.
- [x] Confirm hosted CI for the consistent-analysis snapshot: run #12 passed Ruff and all 23 tests on Python 3.11, 3.12, and 3.13.
- [x] Confirm hosted CI for backup and restore: run #14 passed Ruff and all 25 tests on Python 3.11, 3.12, and 3.13.
- [x] Confirm hosted CI for audit trail and guard verification: run #17 passed Ruff and all 28 tests on Python 3.11, 3.12, and 3.13.
- [x] Confirm hosted CI for schema migration: run #19 passed Ruff and all 30 tests on Python 3.11, 3.12, and 3.13.
- [x] Confirm hosted CI on Ubuntu and Windows with backup/restore CLI coverage: run #21 passed Ruff and all 31 tests across all six combinations.
- [x] Confirm hosted CI for audit pagination: run #22 passed Ruff and all 31 tests across all six combinations.
- [x] Confirm hosted CI for database readiness checks: run #23 passed Ruff and all 33 tests across all six combinations.
- [x] Confirm hosted CI for foreign-key integrity: run #25 passed Ruff and all 34 tests across all six combinations.
- [x] Confirm hosted CI for replacement-resistant audit guards: run #26 passed Ruff and all 36 tests across all six combinations.
- [x] Confirm hosted CI for integrity-error classification and rollback: run #29 passed Ruff and all 38 tests across the six Ubuntu/Windows combinations; Docker smoke passed.
- [x] Confirm hosted CI for backup-file permissions: run #30 passed Ruff and 39 Linux tests plus 38 Windows tests with one POSIX-only skip; Docker smoke passed.
- [x] Confirm hosted CI for Docker runtime security assertions: run #32 passed all six matrix jobs and the hardened Docker Compose smoke test.
- [x] Confirm hosted CI for Docker Compose build and restricted-container smoke test: run #27 passed all six Python/OS jobs and the container job.
- [ ] Create and push backup and release tags (tag/release creation is not exposed by the connected GitHub integration).

## Milestones

1. Foundation: package layout, configuration, SQLite repository, request schemas.
2. Core intelligence: graph construction, transparent signal rules, graph and investigation endpoints.
3. Quality gates: functional tests, lint configuration, CI workflow.
4. Operations and documentation: Docker image, local-only Compose binding, environment example, README, changelog, progress record.
5. Final verification: fresh clone, dependency installation, build, test, smoke run, and hosted CI review.

## Design decisions

- Use Python 3.11+ with FastAPI, NetworkX, and SQLite. SQLite keeps local setup simple and avoids requiring a database server.
- Keep the service local-first. The default listener is 127.0.0.1; non-local binding through main.py requires FORGE_API_KEY.
- Treat rule scores as deterministic triage aids, not probabilities, legal findings, or automated account decisions.
- Keep the demo dataset fictional and opt-in. Never ingest customer records as part of setup.
- Bound graph reads and analysis transaction windows to reduce accidental unbounded computation.
