See README.md for version 2.1 Supabase setup. The following notes describe the earlier research build.
# FORENSICCHAIN 2.0 — implementation status

This is a **testable research build**, not completion of the full specification or a production-ready release. Tests used only generated fictional data and isolated PostgreSQL. The live v0.2 Vercel deployment was left unchanged.

| Area | Implemented | Not verified or not implemented |
|---|---|---|
| Foundation | React/TypeScript/Vite and FastAPI; private PostgreSQL migrations; seven roles; Argon2id, cookies, lockout, account activation/reset | No MFA or email-based self-service reset. Direct Psycopg + SQL migrations rather than SQLAlchemy/Alembic. |
| Cases and vault | Case access/search/status, digital originals encrypted using AES-256-GCM, SHA-256 compare, original retrieval, PDF extract | No Whisper, full media indexing, storage URL issuance, large object store or operational-load validation. |
| PEPTDS | Serialized seal registration and supervisor replacement; up to two enrolled object views; persistent inspections, before/after photos, measured change boxes, review reasons | No claim of physical authenticity. No calibrated dataset for camera/lighting, no trained seal detector or model heatmap. |
| Custody and storage | Request + named recipient confirmation, exclusive active transfer, local-only label, notifications, virtual capacity/location tracking, immutable evidence timeline | No actual locker control, automated inventory reconciliation, or statutory archival/deletion workflows. |
| Worker | PostgreSQL durable leased jobs, bounded retries for inspection, retry action, receipt reconciliation logic | No Redis or MinIO service; private PostgreSQL storage deliberately retained for the research profile. PDF generation currently synchronous and capped. |
| Ledger | Go digest contract, TypeScript client, recursive/ordered outbox processing, live commit required for hosted custody | No live network validated, no independent transaction types/private data collections or individual Fabric signing identities; the optional test-network wrapper was not run here. |
| Monitoring/UI | Database-derived dashboard, timeline, seal/inspection detail, review, inbox, user access, audit and receipt explorer | Not a one-to-one implementation of the requested 34 separate pages. No external alerts or production telemetry/load metrics. |
| Deployment | Docker Compose source, Windows launcher, setup instructions, Supabase/Vercel separation, compatible legacy snapshot | Docker images/startup not verified here. New app not deployed to Vercel or connected to production Supabase. |

## Ten PEPTDS modules

| Module | Ready in this research profile? |
|---|---|
| AERE | **MODEL_NOT_READY.** Uses a human-confirmed category; no MobileNet predictions. |
| IPA | **Ready.** Case-specific, supervisor-recorded packaging rules with guideline reference; otherwise qualified review. |
| IQAE | **Baseline.** OpenCV estimates resolution, blur, exposure, glare and contrast. It does not detect every obstruction. |
| ASRE | **Optional baseline.** Tesseract when installed, or clearly-labelled manual reading. PaddleOCR not loaded. |
| ASTDE | **Baseline.** Aligned or same-framing SSIM with measured difference regions. PatchCore and YOLO not loaded. |
| AIVE | **Baseline.** ORB/SIFT feature matches and geometric inliers. Siamese embeddings and calibration not trained. |
| PCCD | **Baseline.** Geometric alignment, SSIM, change boxes and operator notes. No deep segmentation or damage diagnosis. |
| ICAD | **Rules.** Transfer restrictions and count-based frequency checks. No Isolation Forest predictions. |
| IERAE | **Rules.** Highest severity prevails with explicit reasons; critical results require supervisor review. |
| XAAE | **Ready.** Provenance includes input SHA-256s, algorithm version and source checksum, timestamps, measurements and decisions. |

## Acceptance checks

| Spec check | Evidence |
|---|---|
| 1–8 (identity, permissions, case, digital registration and checks, physical registration, unique seals) | Isolated PostgreSQL/API tests. |
| 9 (seal recognition) | Manual serial handling tested; Tesseract is optional, no installed PaddleOCR. |
| 10–14 (visible anomalies, object comparison/mismatch, quality, condition) | Synthetic baseline tests and worker tests; not validated on real objects or seals. |
| 15–19 (authorised/blocked transfer, seal history, exception, review) | PostgreSQL/API tests. |
| 20 (Fabric commitment) | **Open.** Go contract logic tests use an in-memory stub. No network receipt has been verified. |
| 21–25 (history, PDF, dashboard, notification, AI-job recovery) | PostgreSQL/API tests; dashboard counts come from the database. |
| 26 (interrupted ledger recovery) | Tested the worker with an isolated adapter stub. Actual peer interruption/replay remains open. |

### Reproduce development checks

~~~sh
pip install -r requirements-test.txt
python -m pytest -q tests
cd frontend && npm ci && npm run build
cd ../blockchain/gateway && npm ci && npm run build
cd ../chaincode && go test ./...
~~~

The optional Chromium smoke test is in **tests/browser_smoke.py**. It starts the app, worker and disposable PostgreSQL, signs in as a seeded fictional user, then tries the digital vault and mobile PEPTDS screens. It needs Playwright and a usable Chromium executable (set **FC2_CHROMIUM** if using an installed browser). No credentials from the earlier deployment or external services are required.
