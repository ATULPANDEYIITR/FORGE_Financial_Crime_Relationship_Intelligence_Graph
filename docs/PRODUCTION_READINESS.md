# Production Readiness Assessment

## Current status

FORGE 0.2.0 is a functional local-first analyst application and investigative decision-support prototype. It has a FastAPI API, SQLite persistence, bounded NetworkX relationship analysis, CSV CLI ingestion, a responsive same-origin workbench, audit-event records, backup/restore commands, Docker Compose controls, and a cross-platform CI matrix.

**It is not yet approved or represented as a production AML/financial-crime platform.** The presence of authentication middleware, audit tables, health checks, and container hardening does not establish regulatory compliance, enterprise identity, tamper-proof auditability, data-at-rest encryption, or production readiness.

## Verified engineering controls

- API request validation using the existing Pydantic schemas.
- Parameterized SQLite access and foreign-key enforcement.
- Unique identifiers and atomic CSV batch writes.
- Explicit graph and result-window caps with truncation indicators.
- Request-correlated audit events with SQLite update/delete/replace guards.
- Database integrity checks and versioned schema initialization.
- Verified SQLite backup and non-overwriting restore to a new path.
- API-key checks for protected data routes.
- Browser key held in memory only; no browser local/session storage.
- Same-origin static app with a restrictive content-security policy and browser security headers.
- Compose non-root user, read-only root filesystem, dropped capabilities, no-new-privileges, loopback binding, resource limits, and rotating logs.
- CI tests on Ubuntu and Windows for Python 3.11, 3.12, and 3.13 plus a Docker Compose smoke test.

## Required before production use

| Workstream | Current gap | Required decision or evidence |
|---|---|---|
| Identity and access | Shared API key, no named analyst identities or RBAC | Integrate an approved identity provider; define roles, least privilege, session lifecycle, and access reviews |
| Data platform | SQLite is a single-node local database | Evaluate PostgreSQL or another approved managed database, migrations, connection pooling, and recovery objectives |
| Data protection | No database/backup encryption built in | Define key management, encryption at rest/in transit, retention, deletion, and secure backup custody |
| Audit | Local append-only triggers, administrator can alter the DB file | Central, access-separated, tamper-evident audit service with retention and review controls |
| Network security | Compose is loopback-only; no reverse proxy is supplied | TLS termination, network segmentation, ingress restrictions, WAF/rate limiting, and tested proxy-header configuration |
| Monitoring | Health endpoint and container logs only | Central logs/metrics, alert routing, uptime monitoring, incident response, and operational ownership |
| Data governance | No institution-specific data classification/workflow | Privacy/legal approval, lawful basis, minimization, data lineage, retention, and controlled data access |
| Model governance | Transparent fixed rules; no institution-specific validation | Rule calibration, false-positive analysis, fairness/impact assessment, versioning, change approval, and human-review policy |
| Performance | No representative load benchmark | Dataset sizing, concurrency/load tests, query profiling, memory/CPU budgets, and defined SLOs |
| Resilience | Backup/restore primitives exist; no automated schedule | Scheduled encrypted off-host backups, retention, restore drills, RPO/RTO, disaster recovery, and failover decisions |
| Secure SDLC | CI lint/test and container smoke only | Dependency scanning, SBOM, image scanning, code review policy, release signing, and vulnerability remediation SLAs |

## Go-live gate

Production use should remain blocked until the organization has documented owners and evidence for each applicable item above, validated the rules on approved representative data, completed a privacy/security review, tested backup restoration and incident procedures, and approved a supported deployment architecture.

The system must remain advisory. Investigative signals and scores must not be interpreted as determinations of guilt or used for automated adverse decisions.
