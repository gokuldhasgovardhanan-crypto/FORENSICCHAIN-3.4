See README.md for version 2.1 Supabase setup. The following notes describe the earlier research build.
# 2.0 architecture

~~~mermaid
flowchart LR
 UI["React + TypeScript"] -->|"Same-origin HTTP API"| API["FastAPI /api/v1"]
 API -->|"Argon2id and opaque sessions"| DB[("Private PostgreSQL schema fc2")]
 API -->|"AES-256-GCM evidence bytes + SHA-256"| DB
 API -->|"Inspections / checkpoint outbox"| DB
 W["Persistent worker"] -->|"Leased jobs / receipt reconciliation"| DB
 W --> CV["OpenCV + optional Tesseract"]
 W -->|"Digest and opaque IDs only"| GW["Optional private Fabric Gateway"]
 GW -->|"Committed-state read"| HF["Hyperledger Fabric"]
 API --> H["Authorised human review and PDF extract"]
~~~

## Data model

~~~mermaid
erDiagram
 USERS ||--o{ SESSIONS : holds
 USERS ||--o{ MEMBERSHIPS : assigned
 CASES ||--o{ MEMBERSHIPS : authorises
 CASES ||--o{ EVIDENCE : holds
 CASES ||--o{ BLOBS : encrypts
 CASES ||--o{ PACKAGING : approves
 LOCATIONS o|--o{ EVIDENCE : records
 EVIDENCE ||--o{ SEALS : preserves
 EVIDENCE ||--o{ OBJECT_VIEWS : enrolls
 EVIDENCE ||--o{ EVENTS : logs
 EVIDENCE ||--o{ TRANSFERS : hands_off
 EVIDENCE ||--o{ INSPECTIONS : compares
 INSPECTIONS ||--|| JOBS : queues
 INSPECTIONS ||--o| EXCEPTIONS : raises
 EXCEPTIONS ||--o| REVIEWS : records
 EVENTS ||--|| OUTBOX : anchors
 USERS ||--o{ NOTIFICATIONS : receives
 CASES ||--o{ ACTIVITY : audits
~~~

Digest serialization is compact UTF-8 JSON with sorted keys, UTC datetime strings, sequence, actor UUID, data and prior digest. Database locks prevent two lifecycle updates from racing. A Fabric receipt is independent of the local digest check. The local chain has no external proof of tail completeness when no external anchor is configured.

## API

Live Swagger at **/api/v1/docs**; machine-readable API at **/api/v1/openapi.json**. Use browser or trusted API client with same-origin cookie, not a password in the URL.

| Route group | Operations |
|---|---|
| /auth, /users | Session, account setup, activation, supervised password reset, password change |
| /cases | Search, create, edit, case memberships and closure |
| /evidence, /digital-evidence, /physical-evidence | Case-scoped list/detail; encrypted registration; original download |
| /verification, /inspections, /seals | SHA-256 comparison; PEPTDS job and review images; seal replacement |
| /packaging, /storage, /custody | Approved rules, virtual storage movement, dual confirmation |
| /exceptions, /reviews | Case-scoped exceptions and supervisor decisions |
| /reports, /metrics, /notifications, /audit | PDF, real counters, notices, authorised audit log |
| /blockchain, /models, /health | Receipt view, explicit runtime/artifact readiness and application health |
