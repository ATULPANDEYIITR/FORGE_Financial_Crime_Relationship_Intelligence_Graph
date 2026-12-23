# FORGE progress

## Current state

Second hardening pass is complete. Graph construction is capped before graph algorithms run, alert evidence is traceable, API readiness returns HTTP 503 when the database check fails, and non-local binding requires a strong non-placeholder API key. Latest implementation commit `3dfb23ca1bb056881c2f950956a5ea9167dd2530` passed the hosted CI matrix.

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
- Changed failed database readiness checks to HTTP 503.
- Required non-local listeners to use a non-placeholder API key of at least 32 characters and changed .env.example to leave the key blank until configured.
- Added .dockerignore to keep Git metadata, local data, secrets, and build/test artifacts out of the Docker build context.
- Published directly to main using fast-forward Git-data commits. No force push, history rewrite, visibility change, or license change was made.
- Verified main points to the published delivery commit and backup-before-agent still points to the original commit. The published repository tree contains the application, tests, CI, container files, and documentation.

## Validation results

- Baseline starter: python -m pytest -q -> 1 passed (assertion-only test).
- Previous implementation: python -m pytest -q -> 14 passed.
- Current hardening pass: GitHub Actions run #7 (`51229521552`) passed on Python 3.11, 3.12, and 3.13. All three matrix jobs passed `ruff check .` and `pytest -q`; each reported 18 passing tests.
- Earlier source baseline: `python -m compileall -q src tests main.py` passed. Latest source was installed, linted, imported, and tested by the hosted Python 3.11-3.13 matrix.
- python -m pip install --no-build-isolation -e . -> editable package build/install passed after adding python-dotenv.
- forge seed-demo -> 7 synthetic entities and 8 synthetic transactions created; test confirms a second run creates 0 duplicates.
- Live Uvicorn smoke test -> health endpoint returned ok, authenticated summary returned successfully, and unauthenticated data route returned HTTP 401.
- GitHub repository tree and key files were read back after publication. No real API key or production credential was committed.

## External verification blockers

- Earlier implementation: the local 14-test suite passed after the `.env` configuration fix. The expanded 18-test suite is verified by hosted CI on Python 3.11-3.13.
- Local Git clone and Git push are unavailable from this execution environment because DNS resolution for github.com fails. Repository commits and branch updates were made using the connected GitHub Git-data API instead.
- Hosted CI run #7 passed on implementation commit `3dfb23ca1bb056881c2f950956a5ea9167dd2530`; the documentation follow-up will also trigger CI.
- Ruff could not be run in the local runtime, but the hosted Ruff lint step passed on all three supported Python versions.
- Docker is not installed in this runtime, so image build and Compose deployment could not be executed here.
- A clean network clone cannot be completed while github.com DNS resolution is unavailable.
- The GitHub integration can create backup branches and commits, but does not expose tag or release creation. backup-before-agent is a verified backup branch; no backup or release tag is claimed.
- No deployment credentials or existing hosting configuration were available or used. No live URL exists.

## Decisions and limits

- SQLite is used by default to avoid a mandatory database service.
- The service binds to localhost by default; main.py refuses non-local binding without FORGE_API_KEY.
- Rule scores are triage points, not probabilities or findings. Nominal high-value thresholds are applied per stated currency without conversion.
- Demo records are synthetic. No customer, account-holder, or production case data was added.
- No external service, paid resource, secret, hosting environment, or production data store was provisioned.

## Remaining work

1. Verify a fresh clone installation, build, test, and run on a networked machine. This runtime cannot resolve `github.com` for a conventional clone.
2. Build and run the Docker/Compose deployment in an environment with Docker installed.
3. Create backup/release tags using a tag-capable GitHub operation.
4. Deploy only after reviewed production hosting, authentication, privacy, encryption, monitoring, and backup configuration exists.
