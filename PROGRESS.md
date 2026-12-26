# FORGE progress

## Current state

Latest hardening pass is complete. Schema version 1 is applied transactionally, unsupported future versions are rejected, and readiness/backup verification checks SQLite integrity, required schema, all three audit guards, and foreign-key consistency. Audit writes and reads are transactionally correlated; event replacement is blocked; paginated responses distinguish total events from page size. Only primary-key/unique conflicts are reported as duplicates; other SQLite integrity failures propagate and roll back the original record plus its audit event. POSIX backup and restore files are published with mode 0600. The CI matrix runs on Ubuntu and Windows with Python 3.11, 3.12, and 3.13. Docker Compose CI checks the effective non-root identity, read-only root filesystem, dropped capabilities, no-new-privileges, loopback binding, health, and API-key behavior. Workflow commit `fa43f60958cc355c8ff14d0bdd48bf947b3b3f36` passed hosted CI run #32: Linux jobs passed 39 tests, Windows jobs passed 38 tests with one POSIX-only test skipped, and the hardened Docker Compose smoke test passed.

The local installation path loads .env files using python-dotenv while preserving explicit process-environment overrides.

The original repository was a starter: a placeholder main.py, a README title only, an empty dependency list, and one test containing only assert True.

## Completed

- Verified repository read and push permissions for the connected ATULPANDEYIITR GitHub account.
- Preserved the original main commit (ef3ead8d1322d8465b7b05188147973ae4094e79) in branch backup-before-agent.
- Implemented validated entity and transaction ingestion with strict schemas, duplicate conflict handling, referential checks, and SQLite persistence.
- Implemented a directed NetworkX graph and explainable rules for high-value transactions, transaction velocity, high-degree counterparties, and two-to-four-node circular flows.
- Added bounded graph and transaction analysis, graph evidence references, summary/alert/health endpoints, and one- or two-hop entity investigations.
- Added optional X-API-Key protection, an OpenAPI security scheme, and a localhost-by-default startup guard.
- Added a repeatable fictional demo dataset and idempotent forge seed-demo command.
- Added automatic local .env loading and a regression test confirming process environment variables take precedence.
- Added automated tests, package metadata, dependency manifests, CI workflow, Dockerfile, Compose configuration, .env.example, README, PLAN, and CHANGELOG.
- Enforced graph-edge limits during snapshot creation and included supporting transaction IDs for velocity, hub and circular-flow signals; evidence lists are capped at 100 IDs with an explicit evidence_truncated flag.
- Centralized truncation detection so summary, alert, graph, and investigation endpoints report omitted records consistently.
- Resolved Ruff type-annotation and import findings reported by the initial hardening CI runs.
- Added bounded offset pagination to entity and transaction list endpoints, preserving deterministic entity-ID and timestamp/transaction-ID ordering.
- Added an explicit SQLite read transaction for analysis snapshots so bounded records, total counts, and investigation subject lookup share one consistent view.
- Added SQLite online backup creation, integrity and required-schema verification, and safe restore to a new destination path. Existing backup and restore destinations are never overwritten.
- Added request-correlated audit events for entity creation, transaction creation, and investigation views. Entity and transaction writes store their audit record in the same transaction; SQLite triggers reject ordinary updates and deletes.
- Added a paginated API route for audit events, server-generated X-Request-ID response headers, and API-key protection for audit-log access.
- Made backup verification check the audit append-only triggers and added tests for missing guards and unauthorized audit-log access.
- Restricted newly created backup and restore files to POSIX mode 0600; Windows uses the destination directory's inherited ACLs.
- Mapped only SQLite primary-key and unique constraint failures to duplicate-record conflicts. Other integrity failures are re-raised so entity/transaction inserts and their audit events roll back without a false HTTP 409 classification.
- Added a replacement-blocking audit trigger and made schema checks require all three append-only triggers.
- Added foreign-key checks to database readiness and backup verification; orphaned transactions now make both checks fail.
- Added Docker Compose configuration validation, image build, restricted-container startup, health-check verification, authenticated summary access, and unauthenticated-route rejection to hosted CI.
- Extended the Docker smoke test to inspect effective container settings: configured `forge` user and non-root UID, read-only root filesystem, all capabilities dropped, no-new-privileges, and host port bound to `127.0.0.1`.
- Added SQLite schema versioning with transactional DDL and a version-0 migration that preserves existing entity and transaction records; future schema versions are rejected.
- Extended readiness checks to validate SQLite quick integrity, the supported schema version, required tables, and audit-protection triggers.
- Made paginated audit reads return total event count and page result count from the same read transaction.
- Expanded GitHub Actions to Ubuntu and Windows on Python 3.11, 3.12, and 3.13, and added end-to-end CLI tests for backup, verification, and restore.
- Made investigation transaction output configurable from 1 to 1,000 records and added matched/returned counts plus explicit result-window and response truncation flags.
- Reused the same bounded transaction snapshot for investigation results to avoid an extra transaction read.
- Centralized Settings validation so direct construction and environment loading both enforce finite positive thresholds, positive integer limits, built-in caps, port range, host formatting, API-key rules and allowed log levels.
- Changed failed database readiness checks to HTTP 503.
- Required non-local listeners to use a non-placeholder API key of at least 32 characters and changed .env.example to leave the key blank until configured.
- Added .dockerignore to keep Git metadata, local data, secrets, and build/test artifacts out of the Docker build context.
- Published directly to main using fast-forward Git-data commits. No force push, history rewrite, visibility change, or license change was made.
- Verified main points to the published delivery commit and backup-before-agent still points to the original commit. The published repository tree contains the application, tests, CI, container files, and documentation.

## Validation results

- Baseline starter: python -m pytest -q -> 1 passed (assertion-only test).
- Previous implementation: python -m pytest -q -> 14 passed.
- Previous hardening pass: GitHub Actions run #7 (`51229521552`) passed on Python 3.11, 3.12, and 3.13 with 18 tests per job.
- Third hardening pass: GitHub Actions run #9 (`51230498153`) passed on Python 3.11, 3.12, and 3.13. Each job passed `ruff check .` and `pytest -q` with 22 tests passing.
- Documentation follow-up: GitHub Actions run #10 (`51230606934`) also passed on all three Python versions with Ruff clean and 22 tests passing.
- Consistent-analysis snapshot: GitHub Actions run #12 (`51232955593`) passed on Python 3.11, 3.12, and 3.13. Each job passed `ruff check .` and all 23 tests.
- SQLite backup and restore: GitHub Actions run #14 (`51233285326`) passed on Python 3.11, 3.12, and 3.13. Each job passed `ruff check .` and all 25 tests.
- Audit trail and guard verification: GitHub Actions run #17 (`51233933701`) passed on Python 3.11, 3.12, and 3.13. Each job passed `ruff check .` and all 28 tests.
- Schema migration: GitHub Actions run #19 (`51234453104`) passed on Python 3.11, 3.12, and 3.13 with Ruff clean and 30 tests per job.
- Cross-platform CI and CLI backup round trip: GitHub Actions run #21 (`51234688999`) passed on Ubuntu and Windows with Python 3.11, 3.12, and 3.13, with Ruff clean and 31 tests per job.
- Snapshot-consistent audit pagination: GitHub Actions run #22 (`51234861613`) passed on all six Ubuntu/Windows and Python combinations with Ruff clean and 31 tests per job.
- Database readiness hardening: GitHub Actions run #23 (`51234979932`) passed on all six Ubuntu/Windows and Python combinations with Ruff clean and 33 tests per job.
- Foreign-key integrity checks: GitHub Actions run #25 (`51235337595`) passed on all six Ubuntu/Windows and Python combinations with Ruff clean and 34 tests per job.
- Audit replacement protection: GitHub Actions run #26 (`51235471859`) passed on all six Ubuntu/Windows and Python combinations with Ruff clean and 36 tests per job.
- Integrity-error classification and atomic rollback: GitHub Actions run #29 (`51236433749`) passed on all six Ubuntu/Windows and Python combinations with Ruff clean and 38 tests per job; Docker Compose smoke test passed.
- Backup/restore file permissions: GitHub Actions run #30 (`51236774786`) passed on all six Ubuntu/Windows and Python combinations; Ubuntu jobs passed 39 tests, Windows jobs passed 38 with one POSIX-only permission test skipped. Docker Compose smoke test passed.
- Effective Docker runtime security checks: GitHub Actions run #32 (`51237299006`) passed all six Ubuntu/Windows and Python combinations. Linux jobs passed 39 tests, Windows jobs passed 38 with one POSIX-only test skipped; the hardened Docker Compose smoke test passed.
- Docker Compose build and runtime: GitHub Actions run #27 (`51235722991`) passed all six Python/OS jobs with 36 tests each and the Docker Compose smoke test.
- Earlier source baseline: `python -m compileall -q src tests main.py` passed. Latest source was installed, linted, imported, and tested by the hosted Python 3.11-3.13 matrix.
- python -m pip install --no-build-isolation -e . -> editable package build/install passed after adding python-dotenv.
- forge seed-demo -> 7 synthetic entities and 8 synthetic transactions created; test confirms a second run creates 0 duplicates.
- Live Uvicorn smoke test -> health endpoint returned ok, authenticated summary returned successfully, and unauthenticated data route returned HTTP 401.
- GitHub repository tree and key files were read back after publication. No real API key or production credential was committed.

## External verification blockers

- Earlier implementation: the local 14-test suite passed after the `.env` configuration fix. The expanded 18-test suite is verified by hosted CI on Python 3.11-3.13.
- Local Git clone and Git push are unavailable from this execution environment because DNS resolution for github.com fails. Repository commits and branch updates were made using the connected GitHub Git-data API instead.
- Hosted CI run #9 passed on the third-pass implementation commit; run #10 passed on the documentation follow-up. Both include Python 3.11, 3.12 and 3.13.
- Ruff could not be run in the local runtime, but the hosted Ruff lint step passed on all three supported Python versions.
- Docker is not installed in this local runtime. Hosted CI run #27 successfully validated Compose configuration, built the image, launched the restricted container, and verified health and API-key behavior. A manual deployment on a separate host remains untested.
- A conventional local clone could not be completed because this runtime could not resolve github.com. GitHub Actions checkout and CI succeeded; a fresh local setup by an operator remains unverified.
- The GitHub integration can create backup branches and commits, but does not expose tag or release creation. backup-before-agent is a verified backup branch; no backup or release tag is claimed.
- No deployment credentials or existing hosting configuration were available or used. No live URL exists.

## Decisions and limits

- SQLite is used by default to avoid a mandatory database service.
- The service binds to localhost by default; main.py refuses non-local binding without FORGE_API_KEY.
- Request IDs correlate requests with audit events but do not identify an individual analyst. The local SQLite audit trail is not tamper-proof against an administrator with direct file or schema access.
- Rule scores are triage points, not probabilities or findings. Nominal high-value thresholds are applied per stated currency without conversion.
- Demo records are synthetic. No customer, account-holder, or production case data was added.
- No external service, paid resource, secret, hosting environment, or production data store was provisioned.

## Remaining work

1. Verify a fresh clone installation, build, test, and run on a networked machine. This runtime cannot resolve `github.com` for a conventional clone.
2. Build and run the Docker/Compose deployment in an environment with Docker installed.
3. Create backup/release tags using a tag-capable GitHub operation.
4. Deploy only after reviewed production hosting, authentication, privacy, encryption, monitoring, and backup configuration exists.


## 2026-12-26 development pass: validated CSV ingestion

- Inspected the actual default-branch tree, API, CLI, configuration, Pydantic schemas, SQLite repository, graph-analysis implementation, tests, CI workflow, Docker configuration, README, changelog, and prior progress record.
- Confirmed that main commit `d8deca5bc1017bbfa7b0590bbade9b1626389eb2` passed hosted CI run #33 before this development pass.
- Created `feat/validated-csv-ingestion` from the inspected main head; no changes were made to main or the existing backup branch.
- Added CSV parsing through the existing Pydantic request schemas, strict headers, duplicate detection, safe row-level diagnostics, UTF-8/BOM handling, and a 50,000-row per-file cap.
- Added all-or-nothing SQLite batch imports with writer-lock preflight, foreign-key checks, audit correlation, and rollback-based dry runs.
- Added CLI coverage and documentation for entity/transaction CSV onboarding.
- Hosted pull-request CI run #37 (`51908696409`) passed on the final feature/test commit `2e14d53b6df9d19eadc19e676f21f301dd2cce46`: all six Ubuntu/Windows × Python 3.11, 3.12, and 3.13 jobs succeeded. Each Ubuntu job passed 50 tests; each Windows job passed 49 tests with one POSIX-only permission test skipped. Ruff passed in all six jobs.
- The same hosted run passed Docker Compose configuration validation, image build, and the restricted-container smoke test, including effective non-root execution, read-only root filesystem, all capabilities dropped, no-new-privileges, loopback-only binding, service health, authenticated access, and unauthenticated HTTP 401 behavior.
- Test runs reported one upstream Starlette/httpx deprecation warning each; this did not fail lint or tests and was not suppressed.


## 2026-12-26 application workbench and deployment refinement

- Expanded the local-first backend into a same-origin responsive analyst workbench served by FastAPI.
- Added overview metrics, entity creation/register/search, transaction creation/ledger search, rule-signal filtering, bounded SVG relationship graph, selectable entity investigations, and audit-event review.
- Connected the workbench to the existing API and database; no parallel data store or new runtime dependency was introduced.
- API-key entry is held in browser JavaScript memory only and is not persisted to localStorage or sessionStorage. Reconnection is required after page reload.
- Added Content-Security-Policy for the workbench/assets, no-store headers for API responses, and X-Content-Type-Options, X-Frame-Options, Referrer-Policy, and Permissions-Policy headers.
- Packaged HTML, CSS, and JavaScript assets with the Python distribution and bumped application/package version to 0.2.0.
- Hardened Compose with init, PID limit, memory/CPU limits, stop grace period, no-execute temporary filesystem, and rotating JSON logs.
- Added analyst user guide, deployment/backup/restore guide, and explicit production-readiness gates.
- Extended CI to check browser JavaScript syntax, build a wheel and verify all workbench assets are included, and exercise the root workbench and asset route in the container smoke test.
- Hosted CI run #40 (`51912204483`) passed on application commit `5505505148d30d82464578a0ef5b45ff1411e028`.
- All six Ubuntu/Windows × Python 3.11, 3.12, and 3.13 jobs passed Ruff, JavaScript syntax checking, pytest, and wheel packaging. Ubuntu jobs passed 53 tests each; Windows jobs passed 52 tests each with one POSIX-only permission test skipped.
- The Docker Compose job passed configuration validation, Docker image build, and runtime smoke test. It verified effective restricted-container settings, health, the workbench HTML route, JavaScript asset delivery, authenticated summary access, and unauthenticated HTTP 401 behavior.
- No public deployment was performed. No hosting credentials or institution-approved production environment were available.
- Production limitations remain: shared-key rather than named-user/RBAC identity; SQLite single-node constraints; no built-in at-rest encryption; local audit records are not tamper-proof against direct database administrators; no included TLS reverse proxy, central monitoring/log pipeline, automated backup scheduler, or institution-specific model validation.
- No representative performance benchmark or full browser-driven visual end-to-end test has been executed. The interface was tested through HTTP/API tests, JavaScript syntax checks, packaged-wheel checks, and container route smoke tests.
