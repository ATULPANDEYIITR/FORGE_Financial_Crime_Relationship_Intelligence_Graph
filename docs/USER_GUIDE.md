# FORGE Analyst Workbench User Guide

## 1. Open the application

Start FORGE using the local installation or Docker Compose instructions in the root README. Open:

- Workbench: http://127.0.0.1:8000/
- API reference: http://127.0.0.1:8000/docs
- Health: http://127.0.0.1:8000/api/v1/health

The workbench and API share the same origin and use the same database.

## 2. Connect

When API-key protection is enabled, choose **API connection**, enter the configured `FORGE_API_KEY`, and connect. The workbench keeps the key in JavaScript memory only. It is not written to browser local storage or session storage, and a page reload requires reconnecting. When local API-key protection is disabled, leave the key field blank.

A successful connection loads summary metrics, entity records, transaction records, rule signals, and the initial graph snapshot. The connection indicator reports API connectivity, not a named analyst identity.

## 3. Add entities

Open **Entities** and provide a unique identifier, display name, entity type, and optional jurisdiction. Identifiers must meet the API schema: 1–80 characters using letters, digits, underscore, period, colon, or hyphen. Duplicate identifiers are rejected.

The register displays the first 1,000 records returned by the API and provides local search and paging over that loaded set. It is not a server-side full-text search.

## 4. Add transactions

Open **Transactions**, select existing source and destination entities, and enter a unique transaction identifier, positive amount, uppercase three-letter currency code, ISO date/time, channel, and status.

A transaction cannot transfer from an entity to itself. Both referenced entities must exist. Posted transactions participate in graph signals. Pending and reversed transactions remain stored but are excluded from the current relationship analysis rules.

## 5. Review signals

The **Signals** view displays explainable rules for high-value transactions, high transaction velocity, shared-counterparty hubs, and short circular flows. Use the minimum-score filter to narrow the returned signals.

Open a related investigation from a signal. Review the explanation and transaction references, then validate the source records and context independently. A score is a triage point, not a probability or legal finding.

## 6. Explore the graph

The **Relationship graph** view displays a bounded directed graph. Select a node by mouse or keyboard to open an entity investigation. The graph is limited by the API's configured node and edge caps and the workbench's display limits. Read the truncation status before relying on graph completeness.

## 7. Investigate an entity

Select a subject entity and choose one or two relationship hops. The result includes the subject, connected entities, related signals, and matching transactions available in the analysis snapshot. The view also reports when results are truncated.

## 8. Audit trail

The **Audit trail** view displays recent entity-creation, transaction-creation, and investigation-view events with request correlation IDs. These IDs correlate API activity; the shared API key does not identify an individual analyst. The SQLite triggers protect against ordinary update/delete/replace operations, but an administrator with direct database access can alter the file or schema.

## 9. Limitations

- The workbench displays the first 1,000 loaded entities and transactions; search is local to those records.
- No individual analyst accounts, role-based permissions, case assignment, or collaborative annotations are implemented.
- CSV ingestion is currently an operator-run CLI workflow, not a browser upload.
- The local SQLite audit trail is not a tamper-proof enterprise audit service.
- No signal should trigger an adverse customer action without independent evidence and appropriate human review.
