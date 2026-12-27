# FORENSICCHAIN 2.2 • 14 December 2026

## Supabase verification

The fc2 schema contains 100 open cases, 500 digital notes, 500 physical-item records, 500 serial labels, 1,000 transfers and 2,903 events. Every current custodian matched the recorded transfer state. There were no broken previous-hash links and no confirmed blockchain anchors. The first three cases retain their original SYN26 prefix. The remaining 97 have SYN22 references. Synthetic users remain disabled.

SYN22-inventory.csv includes the case, item, type, seal, file, SHA-256, transfer state, custodian and final event hash. At release the local reproduction and hosted database matched on the SHA-256 of the concatenated item references, file hashes and final event hashes in item-reference order.

    7749383b381636c80b1b5cc10fb56cb34b521a6a196ef9fb142adc85754e5aaf

All 1,000 files were assessed from the matching fixture bytes in isolated PostgreSQL. Results were applied only where hosted blob IDs, case IDs, encrypted content digests, plaintext hashes, sizes and types matched. All 500 printed test labels triggered image retake flags. They are artificial, high-contrast patterns. No object photographs or trained-model accuracy measurements are implied. These samples exercise workflow and negative quality checks only.

## Cloud archive

The private fc22-evidence bucket exists. There were zero objects and 1,000 waiting copies at release. The encrypted originals remain in Supabase PostgreSQL. No live storage secret was available. The standard Supabase launcher starts a worker that processes this backlog once configured. The secret goes only in .env.archive. Keep the existing vault key separate. A Supabase secret is powerful and bypasses RLS. Use a trusted worker and revoke exposed keys promptly.

The worker checks that the bucket is private and uploads an encrypted envelope at CASE_UUID/BLOB_UUID.bin. Its bytes are the four ASCII bytes FC22, the 12-byte nonce and the original AES-GCM ciphertext including its tag. The upload disallows overwrite. A successful download and equal envelope digest are required before recording an archive receipt. The stored archive hash differs from the plaintext digest. The database remains the serving source. This is a secondary encrypted copy, with no automatic disaster recovery. Preserve the database, vault key and metadata backups together. The test-only fixture keys are public. Never use them for new evidence.

## Processing

A database trigger queues new encrypted files within their insertion transaction. An available worker checks authenticated decryption, SHA-256, byte length and type, then extracts text line counts or estimates image quality. A quality warning does not imply tampering. Full inspection and OCR still require a submitted inspection. Archive and intake have independent statuses, four-minute leases, delayed retries and a five-attempt limit for handled failures. The current custodian, expert or supervisor can retry failed jobs in History. Refresh status for updated counts. Background operation requires the worker process to remain running.

The migration backend/migrations/003_processing.sql and scripts/create_bucket.sql were applied in the hosted project. Do not reseed it. Local Docker uses a separate database and skips Storage. scripts/fixtures and scripts/expand.py are only for synthetic test databases. The Windows launchers use local-only ports.

## Tests

Twelve PostgreSQL and application tests passed. These included decrypting 1,000 files, checking 1,000 event chains, ingesting a file, recovering a lease and rejecting an incorrect archive download before a retry. Storage responses and Supabase Auth were simulated for tests. The Chromium test used real local PostgreSQL and the expanded dataset. It checked sign-in, dashboard, verification, PDF download, mobile inspection and exception handling. Live Auth sign-in, uploading to Storage, Docker execution and Fabric remain unverified.

To reproduce after installing requirements-test.txt and Python Playwright, use Python 3.12, Tesseract, FFmpeg, DejaVu Sans, PostgreSQL via pgserver and Chromium. Run python -m pytest -q. For the browser test set FC2_INCLUDE_SYN26=1, FC2_INCLUDE_SYN22=1 and FC2_CHROMIUM to the Chromium executable and run python -m tests.browser_smoke. Use the existing compiled UI or rebuild with npm ci and npm run build inside frontend.
