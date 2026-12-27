See README.md for version 2.1 Supabase setup. The following notes describe the earlier research build.
# Verified development checks

- **9 Python tests passed**, using real isolated PostgreSQL, a separate runtime role and FastAPI. Covers case/restricted access, immutable custody entries, encryption, SHA-256 verification, authorised and blocked handoffs, inspection/exception/replacement, loss/retry of a worker job, storage metadata and receipt reconciliation against an adapter stub.
- **Chromium end-to-end smoke passed** on the built UI at desktop and a 380 px mobile viewport. The browser signed in to the real local backend, read the database-derived dashboard, verified an original and rejected a modified working copy, downloaded the PDF, and submitted a synthetic inspection that the worker flagged with a visible critical result.
- **Frontend production build passed** (TypeScript typecheck and Vite).
- **Fabric Gateway TypeScript build passed**, and the Go chaincode tests for membership, entitlement, checkpoint ordering, duplicate handling and digest links passed. These tests do not establish Fabric network availability, a live commit, or deployment success.
- **Tesseract read the printed synthetic seal serial**. OpenCV comparison results for synthetic fixtures are recorded in synthetic-baseline-checks.json. These are fixture outcomes, not measured performance on forensic photographs.
- Compose configuration was parsed. Docker startup, external Supabase/Vercel hosting and a permissioned Fabric network were not tested. No forensic evidence, credentials or model weight files are included.
