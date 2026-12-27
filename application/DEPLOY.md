# FORENSICCHAIN 3.4 • Laptop and Render

Prepare the laptop first. Use synthetic data only. Both screens write to the same Supabase project. A change made in one is visible in the other. The officer account is already linked. No seed or migration is needed.

## 1 · Windows laptop

Install Python 3 and Docker Desktop with Linux containers. Extract the full archive into a private local folder. Keep this folder outside shared drives and source control.

1. Open https://supabase.com/dashboard/project/ubsimocadhuendyvyyvm and choose Connect. Copy the Session pooler hostname only, ending in .pooler.supabase.com. Use the session pooler on 5432.
2. Double-click START-LEDGER.cmd. Enter the host and the password for PostgreSQL role fc2_runtime in the hidden prompt. This is a separate database login. The Supabase dashboard password, app password and postgres administrator password cannot substitute for it. If unknown, contact the project owner to provision the runtime login before continuing.
3. If you already have .env.supabase, place it in the project folder before launch. Keep the same FC2_VAULT_KEY across all deployments. For a first setup with only the shipped synthetic files and no older vault key, press Enter at the key prompt and confirm NEW. All 1,000 files matched fixture identifiers when checked. A new key cannot decrypt previous user uploads. Back up .env.supabase privately. Never share or commit it.
4. Docker builds the application and worker. Open http://127.0.0.1:8100 and select Police officer. Use the confirmed app email and password. Check for 100 cases and 500 items of each type. Confirm http://127.0.0.1:8100/api/v1/health returns READY with profile supabase.
5. Stop both local services with docker compose --env-file .env.gateway -f compose.supabase.yaml -f compose.paired-ledger.yaml down. Relaunch using START-LEDGER.cmd. Keep the laptop running for automatic inspections and queue processing. The local launcher opens this guide for the separate Render step.

## 2 · Render free web service

1. For an optional Render deployment use the supplied Dockerfile.render and render.yaml. Prepare a clean source checkout with no environment files, archive secrets or local volume data. Create a private GitHub repository and upload its extracted contents at the repository root. Keep render.yaml, Dockerfile.render and the frontend, ai_engine and backend folders in their original layout. Never upload the laptop directory or .env files.
2. Run OPEN-RENDER.cmd or visit https://dashboard.render.com/blueprints. Create a Blueprint from that repository. Allow access only to the selected repo.
3. Enter FC2_DATABASE_URL and FC2_VAULT_KEY privately from .env.supabase. Copy the entire value after the first equals sign, including any trailing equals signs. The publishable client key is already configured. Do not use a storage secret on the web service.
4. Verify exactly one free web service and no paid resources. Stop if payment is required. Create the Blueprint. Use the actual HTTPS address displayed by Render. Check /api/v1/health for READY, then sign in and compare case counts. No public address exists until you deploy. Automatic redeploys are off.
5. The web service supports case review, uploads and queuing inspections. Its lightweight image omits neural training and local model weights. Use the laptop dashboard for training and model readiness. Free hosting has limited resources. Keep uploads small and use the laptop for large images.

## Boundaries and recovery

If the service is unhealthy, check the hostname, role password, shared key, certificate trust and Supabase connectivity. Keep TLS verification enabled. Test a new synthetic file on the laptop and verify its hash on Render to check key consistency. Never replace the vault key to fix a connectivity issue.

## 3 · Private backup and custody confirmation

Run ENABLE-ARCHIVE.cmd on the laptop to supply a dedicated Supabase server secret privately. Treat this as privileged access. Enable only if you want encrypted copies of every eligible verified file in fc22-evidence. Re-run START-LEDGER.cmd. CHECK-STATUS.cmd shows database receipts, queue counts and gateway configuration. Verify archived counts in Supabase as well. Configuration alone does not establish that a transaction committed. Keep .env.archive, .env.gateway and .env.supabase private.

Use START-LEDGER.cmd for the paired setup. It starts a three-organization local Fabric lab with persistent Docker state, the API and the worker. Keep this volume and the same network for this project. Never use down -v. Only one worker network should serve this database. START-BOTH.cmd runs without the gateway and cannot finish queued custody changes. START-FABRIC.ps1 remains a separate offline demo.

The Render API queues new events in Supabase. The laptop worker submits them to Fabric. The Render explorer can display recorded receipts. Run independent live three-peer verification in the laptop explorer. No inbound laptop ports or gateway credentials are required on Render. Historical offline records stay separate. Use fresh registrations for the paired test. A second confirmed user with the correct case membership is needed to accept a transfer. The shared service certificates attest to the organization. Individual human certificates are not issued.

## Acceptance test

1. Check READY in both profiles. Sign in as the linked officer.
2. Register one new synthetic file via Render. Check its SHA-256 from the laptop.
3. Check the registration transaction ID and run Verify evidence history locally.
4. After linking a second authorized account, request and accept transfer in separate sessions. Check custody changes only after a confirmed receipt. Check the matching ID in Render.
5. Check the archive receipt count and inspect failed jobs. Stop on any mismatch.

Do not use real evidence. The 3.4 release is a research build. The combined Windows Docker stack and hosted environment still require live testing.
