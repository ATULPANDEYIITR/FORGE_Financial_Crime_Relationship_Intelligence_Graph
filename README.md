# FORGE: Financial Crime Relationship Intelligence Graph

FORGE is a local-first relationship-analysis service for exploring synthetic or properly governed financial entity and transaction data. It stores entities and posted transactions in SQLite, builds a directed NetworkX graph, and returns transparent rule-based signals that help an analyst decide what to review.

> **Important:** FORGE is an investigative decision-support prototype. A graph relationship, score, or alert is not proof of financial crime, a probability of guilt, a sanctions match, or a substitute for legal, compliance, or human review. The default demonstration records are fictional. Do not load production customer or regulated data until your organization has approved the security, privacy, access-control, audit, retention, and deployment design.

## Features

- Entity records for people, organizations, accounts, devices, merchants, and unknown types.
- Validated transaction ingestion with currency, timestamp, channel, and status fields.
- SQLite persistence, foreign keys, unique identifiers, and query indexes.
- A directed transaction graph and evidence links from relationships to transaction IDs.
- Explainable rule signals for high-value transfers, transaction velocity, high-degree counterparties, and short circular flows.
- Summary, alert, bounded graph, health, and entity-investigation API endpoints.
- Stable offset pagination for entity and transaction lists, plus configurable bounded transaction detail in investigations.
- Optional API-key authentication, interactive OpenAPI documentation, and a synthetic sample-data command.
- Request-correlated audit events for entity creation, transaction creation, and investigation views.
- Automated tests, CI, Docker, and local-only Compose configuration.

## Analyst workbench

The FastAPI service serves a responsive analyst application at [http://127.0.0.1:8000/](http://127.0.0.1:8000/). The interface uses the existing REST API and database; it does not require a separate frontend server.

Workbench capabilities:
- Monitoring overview with entity, transaction, relationship, and investigative-signal counts.
- Entity creation, searchable entity register, and direct investigation actions.
- Transaction creation with entity selection and API-side validation.
- Filterable rule-based signals with explanations and supporting evidence references.
- Bounded SVG relationship graph; select a node to open an investigation.
- One- or two-hop investigations with connected entities, signals, and matching transactions.
- Latest audit-event review and request-correlation identifiers.

The workbench is served from the same origin as the API. When an API key is configured, enter it through the API connection dialog. The browser holds the key in JavaScript memory only; it is not written to localStorage or sessionStorage and is cleared when the page reloads or closes. Use HTTPS behind a TLS-terminating reverse proxy for remote access. A shared API key is not an analyst identity or an RBAC system.

## Requirements

- Python 3.11 or newer.
- pip.
- Docker Engine with the Compose plugin only for container deployment.

## Local installation

From the repository root:

~~~powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e ".[dev]"
Copy-Item .env.example .env
python -c "import secrets; print(secrets.token_urlsafe(48))"
~~~

Paste the generated value into FORGE_API_KEY inside .env. The key must contain at least 32 characters. The example file leaves it blank deliberately, so container startup fails safely until a real key is supplied. Do not commit .env. The application defaults to 127.0.0.1:8000.

Start the service:

~~~powershell
python main.py
~~~

Open http://127.0.0.1:8000/docs for the interactive API reference. The OpenAPI document is at /openapi.json. When FORGE_API_KEY is set, use the Swagger Authorize control or send the value in the X-API-Key header for data routes. The health endpoint does not require the key and returns HTTP 503 when SQLite integrity, the schema version, or required audit-protection triggers fail validation. Graph and analysis responses indicate when bounded snapshots omit relationships or records.

macOS/Linux activation and installation:

~~~bash
source .venv/bin/activate
python -m pip install -e ".[dev]"
cp .env.example .env
python main.py
~~~

## Synthetic demo dataset

With the virtual environment active and .env configured:

~~~bash
forge seed-demo
~~~

The command inserts fictional entities and transactions. It is idempotent: identifiers already present are not overwritten. The records intentionally exercise example graph signals and are not based on real people, accounts, or investigations.

## CSV data ingestion

Import governed entity and transaction datasets directly from UTF-8 CSV files. The command validates the complete input through the same Pydantic request schemas used by the API, then performs all selected inserts and their audit events in one SQLite transaction.

Run a dry run first. It executes database-level uniqueness and foreign-key checks, then rolls back without leaving entity, transaction, or audit rows:

```bash
forge import-csv --entities data/entities.csv --transactions data/transactions.csv --dry-run
```

Commit the validated batch:

```bash
forge import-csv --entities data/entities.csv --transactions data/transactions.csv
```

Either file may be omitted when importing only entities or only transactions. Transaction-only imports must reference entities already stored in FORGE. Entity and transaction identifiers must be unique both within the file and against the database; conflicts reject the entire batch rather than silently skipping or replacing data.

CSV headers:

| File | Required columns | Optional columns |
|---|---|---|
| Entities | `entity_id`, `name` | `entity_type`, `jurisdiction` |
| Transactions | `transaction_id`, `from_entity_id`, `to_entity_id`, `amount`, `currency`, `occurred_at` | `channel`, `status` |

The transaction timestamp must be ISO 8601. Currency must use three uppercase letters. Optional fields use the same defaults as API ingestion when omitted. UTF-8 with or without a byte-order mark is supported. Each CSV file is limited to 50,000 data rows; duplicate headers, unknown columns, malformed rows, and missing transaction references are rejected. Validation diagnostics identify row and field names without echoing input values. A successful import emits one correlated audit event per inserted record under the operation's `import_id`.

The import is atomic across both supplied files: any validation or database constraint failure prevents all batch records and audit events from being committed. Dry-run mode validates database constraints by running the inserts inside a transaction that is rolled back. CSV import is an operator-run CLI operation; it does not expose a file-upload endpoint or make files available over the API. Apply your organization's data authorization, minimization, retention, and handling rules before importing sensitive records.

## Database backup and restore

Create a consistent SQLite backup using the SQLite online backup API. The default destination is a timestamped file under backups/:

~~~bash
forge backup
forge backup --destination backups/forge-manual.sqlite3
~~~

Verify a backup before relying on it:

~~~bash
forge verify-backup backups/forge-manual.sqlite3
~~~

Restore only to a new destination. FORGE refuses to overwrite an existing file and checks SQLite integrity plus the required FORGE tables before and after copying:

~~~bash
forge restore backups/forge-manual.sqlite3 --destination data/forge-restored.db
~~~

For a controlled recovery, stop the running FORGE process, restore to a new path, validate the restored database, and then start FORGE with FORGE_DATABASE_PATH set to that path. The restore command never replaces the active database automatically. Backups contain the full database and are not encrypted by FORGE; store them in access-controlled, encrypted storage and apply your retention policy. On POSIX systems, newly created backup and restored files are set to permission mode `0600`. On Windows, the destination directory's access-control rules apply, so create backups in a directory restricted to authorized service and operations accounts.

Check service health:

~~~bash
curl http://127.0.0.1:8000/api/v1/health
~~~

Example authenticated requests:

~~~bash
export FORGE_API_KEY="$(python -c 'from dotenv import dotenv_values; print(dotenv_values(".env")["FORGE_API_KEY"])')"
curl -H "X-API-Key: $FORGE_API_KEY" http://127.0.0.1:8000/api/v1/analytics/summary
curl -H "X-API-Key: $FORGE_API_KEY" http://127.0.0.1:8000/api/v1/alerts
curl -H "X-API-Key: $FORGE_API_KEY" http://127.0.0.1:8000/api/v1/graph
curl -H "X-API-Key: $FORGE_API_KEY" http://127.0.0.1:8000/api/v1/investigations/ACC-01
~~~

PowerShell can use Invoke-RestMethod with -Headers @{ "X-API-Key" = $env:FORGE_API_KEY }.

## API reference

All data endpoints are under /api/v1.

| Method | Path | Purpose |
|---|---|---|
| GET | /health | Database and service health |
| POST | /entities | Create an entity |
| GET | /entities | List entities; limit 1-1000, offset 0-1,000,000 |
| GET | /entities/{entity_id} | Retrieve one entity |
| POST | /transactions | Create a transaction between existing entities |
| GET | /transactions | List transactions; limit 1-1000, offset 0-1,000,000 |
| GET | /audit-events | List audit events; limit 1-1000, offset 0-1,000,000 |
| GET | /analytics/summary | Counts and alert summary |
| GET | /alerts | Explainable signals; min_score 0-100 |
| GET | /graph | Graph nodes and directed edges; bounded node/edge limits |
| GET | /investigations/{entity_id} | One- or two-hop investigation; transaction_limit 1-1000 (default 200) |

Creation returns HTTP 201. Primary-key and unique-identifier conflicts return 409, missing referenced entities return 404, and invalid input returns 422. Other SQLite integrity failures are not mislabeled as duplicate records; failed writes and their audit events roll back together. Unknown request fields are rejected. Transaction amounts must be positive; currency must contain three uppercase letters; timestamps are normalized to UTC; and self-transfers are rejected. Entity lists are ordered by entity ID. Transaction lists are ordered newest first, with transaction ID as a stable tie-breaker. Both list endpoints support bounded offset pagination. Investigation responses report matched and returned transaction counts and explicitly flag result truncation, including when the underlying analysis window is capped.

Every API response includes a server-generated X-Request-ID header. The audit endpoint records entity creation, transaction creation, and successful investigation views with a timestamp, action, object identifier, and request ID. It does not store names, amounts, currencies, or full request payloads. Audit events are paginated and protected by the same API-key gate as the other data routes. The response reports `total_events` across the audit table separately from `returned` for the current page; both values use one consistent SQLite read snapshot.

Audit events are append-only at the application database level: SQLite triggers reject UPDATE, DELETE, and replacement of an existing event ID. Health and backup checks verify these guards and run a foreign-key consistency check. This is not tamper-proof storage because an administrator with direct database access can still alter the file or schema. The shared API key does not identify an individual analyst; request IDs provide request correlation, not user attribution. Production deployments should forward audit events to a separately controlled, immutable logging service and use per-user authentication.

### Entity example

~~~json
{
  "entity_id": "ACC-1001",
  "name": "Example Account",
  "entity_type": "account",
  "jurisdiction": "IN"
}
~~~

### Transaction example

~~~json
{
  "transaction_id": "TX-1001",
  "from_entity_id": "ACC-1001",
  "to_entity_id": "ACC-1002",
  "amount": "12500.00",
  "currency": "INR",
  "occurred_at": "2026-12-23T10:00:00Z",
  "channel": "bank-transfer",
  "status": "posted"
}
~~~

## Signal rules

| Signal | Default rule | Points |
|---|---|---:|
| HIGH_VALUE_TRANSACTION | Posted transfer meets the configured nominal amount threshold | 25 |
| HIGH_TRANSACTION_VELOCITY | Entity is involved in at least 5 posted transfers within the configured rolling window | 20 |
| SHARED_COUNTERPARTY_HUB | Entity has at least 4 distinct direct counterparties | 15 |
| SHORT_CIRCULAR_FLOW | Directed cycle of two to four entities exists in posted transfers | 30 |

Points are additive per entity and capped at 100. They are deterministic rule points, not calibrated probabilities. High-value thresholds apply to the numeric amount in the transaction's stated currency. FORGE does not convert currencies or compare exchange-rate-adjusted values. Configure thresholds for the dataset before interpreting results. Pending and reversed transactions are excluded from graph signals.

## Configuration

| Variable | Default | Description |
|---|---|---|
| FORGE_HOST | 127.0.0.1 | Bind address; non-local binding through main.py requires an API key |
| FORGE_PORT | 8000 | HTTP port, 1-65535 |
| FORGE_API_KEY | unset | Optional on localhost; at least 32 characters when set; required for non-local binding |
| FORGE_DATABASE_PATH | data/forge.db | SQLite database file |
| FORGE_HIGH_VALUE_THRESHOLD | 100000 | Nominal amount threshold |
| FORGE_VELOCITY_COUNT | 5 | Minimum involved transactions for velocity signal |
| FORGE_VELOCITY_WINDOW_SECONDS | 3600 | Velocity rolling window |
| FORGE_HIGH_DEGREE_THRESHOLD | 4 | Minimum distinct counterparties |
| FORGE_MAX_ANALYSIS_TRANSACTIONS | 20000 | Maximum recent transactions in one analysis request |
| FORGE_MAX_GRAPH_NODES | 1000 | Maximum entities loaded into an analysis snapshot |
| FORGE_MAX_GRAPH_EDGES | 5000 | Maximum directed relationships included in each analysis snapshot |
| FORGE_LOG_LEVEL | info | Uvicorn log level |

Settings are validated whether loaded from environment variables or constructed directly in Python. Thresholds must be positive and finite, count and limit fields must be positive integers, ports must be 1-65535, and graph/transaction limits cannot exceed the built-in safety caps. The graph edge cap applies before graph algorithms run; truncated analysis is flagged in summary, alert, graph and investigation responses. Velocity, counterparty-hub and circular-flow alerts include supporting transaction IDs, capped at 100 per alert with an evidence_truncated flag.

## Architecture

~~~text
Client / Analyst
      |
      v
FastAPI routes + optional X-API-Key guard
      |
      +---- Pydantic request validation
      |
      v
SQLite repository (foreign keys, unique IDs, indexes)
      |
      v
Bounded analysis snapshot
      |
      v
NetworkX directed graph
      |
      +---- Transparent rule signals
      +---- Entity risk-point aggregation
      +---- Investigation neighbourhoods
      |
      v
JSON API responses + OpenAPI documentation
~~~

The package is divided into configuration, request schemas, persistence, graph analysis, HTTP routes, and command-line utilities. SQLite avoids a mandatory external database service. Each summary, alert, graph, and investigation response reads entity records, transaction records, and source counts inside one explicit SQLite read transaction. This gives each response a consistent database view while retaining bounded entity and recent-transaction windows; the graph endpoint also enforces explicit node and edge limits. The database tracks its schema with SQLite `PRAGMA user_version` (currently version 1). Startup applies the version-0-to-version-1 schema migration in a transaction while preserving existing rows, and refuses to open a database marked with a newer unsupported version.

## Tests and CI

Run locally:

~~~bash
python -m pytest -q
ruff check .
python -m compileall -q src tests main.py
~~~

GitHub Actions runs lint and tests on Ubuntu and Windows with Python 3.11, 3.12, and 3.13 for pushes and pull requests to main. The test suite includes end-to-end backup, backup verification, restore, schema migration, audit, and database integrity coverage. A separate Docker Compose job validates the deployment file, builds the image, starts the restricted container, inspects the effective runtime security settings, checks health, and verifies authenticated and unauthenticated API behavior.

## Docker deployment

Set FORGE_API_KEY to a unique high-entropy value in .env first. Do not use the example placeholder.

~~~bash
docker compose up --build -d
docker compose ps
docker compose logs -f forge
~~~

Compose binds the API only to 127.0.0.1:8000 on the host and stores SQLite data in the named forge-data volume. The container runs as a non-root user, drops Linux capabilities, uses a read-only root filesystem, has a health check, a no-execute temporary filesystem, a PID limit, bounded CPU and memory, and rotating JSON logs. Hosted CI inspects the running container and verifies the effective non-root user/UID, read-only root filesystem, all-capabilities-dropped setting, no-new-privileges option, and loopback-only host binding. Stop it with docker compose down. The named volume remains in place; the project does not delete it automatically. GitHub Actions performs a Docker Compose smoke test on every push after the Python matrix passes; this verifies image build and container startup but does not deploy the service to a public host.

Do not expose the port publicly without a reviewed TLS-terminating reverse proxy, strong secrets management, access controls, audit logging, encryption, backup/restore procedures, and operational monitoring.

## Security and responsible use

- Bind to localhost by default. Non-local binding is rejected unless FORGE_API_KEY contains at least 32 characters. Known example placeholders are rejected.
- Keep .env and database files out of version control. Rotate the API key if exposed.
- The API key is a shared-secret gate, not a user identity system, role model, or enterprise authentication solution.
- The local audit trail improves traceability but is not a tamper-proof or independently administered audit system. The shared API key cannot attribute actions to an individual user.
- SQLite does not encrypt data at rest. Protect the filesystem and backups.
- Backup files contain entity and transaction records. FORGE does not encrypt backup files; protect them with encrypted storage, restrictive access permissions, and retention controls.
- POSIX backup and restore files are created with mode `0600`. On Windows, secure the destination directory with restrictive ACLs because files inherit its access controls.
- Do not ingest customer or case data until privacy review, lawful basis, data minimization, retention, encryption, access controls, auditability, and incident response are addressed.
- The rules are intentionally transparent and incomplete. No alert should trigger an adverse customer decision without independent review and corroborating evidence.
- This code is not a regulatory compliance certification, production AML platform, or substitute for institution-specific model validation.

## Troubleshooting

- Startup refuses a non-local bind: set a non-empty FORGE_API_KEY first.
- HTTP 401: include the configured secret in the X-API-Key header.
- HTTP 409: entity and transaction identifiers are unique; use a new identifier.
- HTTP 404 for a transfer: create both entities before posting the transaction.
- HTTP 422: check the schema, uppercase three-letter currency, positive amount, timestamp, and identifier format.
- Database locked or unavailable: stop duplicate local processes, verify data-directory write permissions, and check disk space. SQLite uses a 10-second busy timeout. The health endpoint returns HTTP 503 when the database integrity check fails.
- No alerts: confirm transactions have status posted and tune rule thresholds. No alerts is not proof of low risk.

## Project documentation

- [Analyst workbench user guide](docs/USER_GUIDE.md)
- [Deployment and backup/restore guide](docs/DEPLOYMENT.md)
- [Production-readiness assessment and go-live gates](docs/PRODUCTION_READINESS.md)

## License

No license has been added or changed. All rights remain with the repository owner unless a license is added separately.
