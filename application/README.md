# FORENSICCHAIN 3.4
 
Start with [START-HERE.md](START-HERE.md) for the 3.4 setup. See [RELEASE-3.4.md](RELEASE-3.4.md) for measured results, known limitations and reproducible commands.

For passwordless sign-in, see [Email setup](EMAIL-SETUP.md). The Supabase template must deliver a numeric code. Password login remains available.

## Changes in 3.1

Press ? to start or resume the tour and / to focus evidence search where available. Use the arrow keys outside text fields to move through steps. Esc pauses the main walkthrough for this account and screen in this browser tab. Finish or Restart resets progress. Questions and evidence content are never stored by the tour.

Copy the evidence ID on an item, compare registered and observed SHA-256 values in Verification, or copy the transaction ID or event hash in Fabric explorer. If clipboard access is unavailable, select the displayed text and use the system Copy command. Treat copied values as case information.

Open **Application guide** in the sidebar to search 12 tasks. Use the book icon in the header to open quick help without losing your current form. Press Escape or Close help to return. The sign-in page has a [printable PDF](frontend/public/FORENSICCHAIN-Guide.pdf). Edit frontend/src/guide.json and run python scripts/build_guide.py before rebuilding the frontend to keep both editions aligned.

## AI tour

Select **AI tour** above Operations after sign-in. On phones open the navigation menu first. Next and Back highlight the current workspace. Type a short question such as “How do I check a seal?” and press Enter. Follow the four guide cards or return to the previous step. Esc closes the tour. The tour never submits evidence forms.

Matching uses a local TF-IDF index and cosine similarity across 12 built-in topics. It retrieves written guidance, cannot inspect records or answer arbitrary questions, and sends no questions to a model provider. Use the Application guide if a match is incorrect. Role permissions still apply. Run python -m tests.guide_browser for the Chromium regression tests.

For paired operation start with START-LEDGER.cmd. See [DEPLOY.md](DEPLOY.md) for the shared Supabase launchers. The local demo below is separate.
## Tactical dark mode

Manrope is used for headings and IBM Plex Sans for navigation and body text. IBM Plex Mono distinguishes identifiers, timestamps in timelines, hashes and metrics. All three Latin fonts ship locally with their licenses in frontend/dist/licenses. No font service is required.

Green checks identify successful results. Blue clocks mark work in progress. Amber triangles flag conditions that need attention. Red alerts identify failures and mismatches. A different file hash alone does not establish why a file differs. Retain both files for review.

## Sign in by role

For the Windows local demo, extract the project and run `.\START-LOCAL.ps1` with Docker Desktop and Python 3 installed. Open http://127.0.0.1:8000 and select the assigned workspace role. Use the local FC2_DEMO_SEED_PASSWORD generated in .env. These fictional training accounts share that password. Keep this demo on loopback and never reuse these credentials for real users.

| Workspace role | Demo email | Primary shortcut or landing page |
|---|---|---|
| Police officer | officer@forensicchain.invalid | Cases |
| Investigator | investigator@forensicchain.invalid | Digital vault |
| Evidence custodian | custodian@forensicchain.invalid | Transfers |
| Forensic expert | expert@forensicchain.invalid | Physical inspection |
| Supervisor | supervisor@forensicchain.invalid | Exceptions |
| Judicial reviewer | judicial@forensicchain.invalid | Fabric explorer |
| Administrator | administrator@forensicchain.invalid | Account management |

For Supabase use your confirmed email, own password and assigned role. The default linking script assigns Police officer. The demo credentials above only apply to the local seed. No database migration is needed from 2.4. Rebuild both client and server together. API clients must include role in POST /api/v1/auth/login using the lowercase identifier before @ in the example addresses. A mismatch denies a new session. The application reads authorization from the stored user, memberships and clearance. Role selection never updates a user's privileges.

To reproduce the local role tour with Playwright and Chromium installed, run `python -m tests.roles_browser` from the project root. It creates temporary PostgreSQL data and refreshes both role screenshots. Historical Fabric measurements are from 2.4.

For the three-organization blockchain demo run `.\START-FABRIC.ps1` in a fresh extracted directory. See [Fabric setup and transfer walkthrough](docs/FABRIC.md) and [measured performance](docs/PERFORMANCE.md). The separate AI demo below uses local custody confirmation.

Research release for fictional evidence. This build uses the PostgreSQL backend from the research application, which matches the existing fc2 schema. The compiled React frontend requests case-scoped data from FastAPI. No snapshot, manual export or SQLite sync is needed. The separate local demo includes the same SYN26 and SYN22 examples plus a training case.

## Start the AI demo on Windows

Use an x86-64 PC with Docker Desktop running Linux containers and Python 3. The first build needs internet access for CPU PyTorch and OCR packages. Keep the private .env file outside any shared copy. Extract the entire ZIP and run this in PowerShell from the extracted folder.

~~~powershell
.\START-LOCAL.ps1
~~~

If script execution is disabled, use the Docker commands under **Open the local prototype on Windows** below. No Supabase credentials are needed for this demo.

1. Sign in at http://127.0.0.1:8000 as **supervisor@forensicchain.invalid** with the generated FC2_DEMO_SEED_PASSWORD from the local .env.
2. Go to **Model registry**. Inspect the synthetic test scores, loss chart, confusion matrices and false alarms. **Train and evaluate** creates a separate experiment. Wait for **Evaluation complete**.
3. Open **PEPTDS 2.0 → Sample wristwatch → Verification → Submit authorized inspection**. Use the supplied demo-photos/seal-reference.png and watch-reference.png for the first inspection, select Front and leave manual serial blank. Queue the inspection and refresh results. Expand the completed entry.
4. Repeat with seal-changed.png and watch-changed.png. Compare the anomaly, category and condition maps. Review the machine reading against the reference serial FC-DEMO101. The changed images are synthetic. Any discrepancy must be reviewed by a person.

See [model details and evaluation](docs/RELEASE-2.3.md), [training dashboard](training-preview.png) and [inspection heatmaps](inspection-preview.png). These models use synthetic drawings. PatchCore falsely flagged half of the unchanged test images. Do not use the scores as real-world forensic accuracy estimates.

## Dataset and previous release

The hosted project contains 100 synthetic cases, 1,000 evidence items and 1,000 custody transfers. The inventory is in SYN22-inventory.csv. The local demo adds one separate training case. Use the dashboard to see processing totals and open History for per-file results. The status report in docs/RELEASE-2.2.md covers the private archive, automated processing, test scope and remaining setup.

## Supabase on Windows

Use this profile to read and write the existing FORENSICCHAIN project. It requires Docker Desktop in Linux containers mode. No database migration or reseeding is needed. The launcher starts a local API and worker against the remote database. It does not publish a site.

1. In [Supabase Authentication](https://supabase.com/dashboard/project/ubsimocadhuendyvyyvm/auth/users), create and confirm a test user you control. Copy the UUID. The seeded test identities remain disabled.
2. Open scripts/link_supabase.sql in a text editor, replace REPLACE_WITH_CONFIRMED_USER_UUID with that UUID and review the role. Run it once in the project's [SQL Editor](https://supabase.com/dashboard/project/ubsimocadhuendyvyyvm/sql/new). It links the account as an officer with standard access to all 100 fictional cases. Repeat with separate confirmed users and appropriate roles for other tests. Never run the seed SQL on this project.
3. Copy .env.supabase.example to .env.supabase. Fill in FC2_DATABASE_URL for the existing fc2_runtime role and the project's sb_publishable_ key. Use the project's connection settings and percent-encode the password. If direct connectivity is unavailable, use its session pooler and the appropriate role plus project suffix. TLS host verification is required. If a custom CA is needed, mount its trusted root into both containers and set FC2_SSL_ROOT_CERT to the mounted path.
4. Set FC2_VAULT_KEY to the existing 32-byte Base64 vault secret. Only for a new vault with no non-fixture data, generate a key once with the command below and store it privately. Do not rotate an existing vault key. Never send credentials in chat.

~~~powershell
py -3 -c "import base64,secrets; print(base64.b64encode(secrets.token_bytes(32)).decode())"
~~~

5. Copy .env.archive.example to .env.archive. To enable private copying, set FC2_STORAGE_SECRET to a dedicated server-side Supabase secret key in that file only. Leave it blank to skip Storage uploads. This privileged key must stay on the worker. Never include the file in a shared ZIP.

6. Run the following commands from the extracted folder. The launcher also supports running .\START-SUPABASE.ps1 instead.

~~~powershell
docker compose -f compose.supabase.yaml up --build -d --wait
Start-Process http://127.0.0.1:8100/
~~~

Sign in using the confirmed email and password. Expect 100 open cases, 500 digital records and 500 physical records for the linked officer. Search for SYN26. Review a timeline or verify a digital original. Verification can append a real database event. To test transfers create new evidence under your own identity and assign a second active member. Disabled fictional identities cannot accept pending requests. The Supabase profile disables local-only custody changes. A final transfer requires configured Fabric services.

Stop with `docker compose -f compose.supabase.yaml down`. The remote data persists. Keep .env.supabase out of version control. The API binds to loopback. A hosted HTTPS deployment requires secure cookies, FC2_LOCAL_HTTP=0, trusted host settings, a reverse proxy and operational review.

## Identity and test boundaries

Supabase sign-in uses the project's password endpoint and verifies the returned identity at the user endpoint. Both UUID and confirmed email must match an active, explicitly linked fc2 user. There is no automatic registration or fallback to local passwords. The app keeps only a hashed, separate session identifier for up to 15 minutes. Logout ends the application session. Provider-side changes can take up to that interval to affect an existing session. Linked accounts with enrolled MFA are blocked until a second-factor workflow is implemented. Use provider controls for passwords and the private application's user activation controls for immediate session revocation.

The six original SYN26 files use a separate public test key limited to their specific blob IDs and filename prefix. All new uploads use the private vault key. Encrypted blobs stay in fc2.blobs. Supabase Storage migration remains separate.

Local tests passed against disposable PostgreSQL, including a simulated Supabase identity response, UUID mismatch rejection, all six fixture histories, three file verifications and three seal previews. Chromium passed with the local profile. The project schema, runtime grants and records were checked remotely. A live Auth login, Docker deployment, hosted writes and blockchain commitments were not tested. No credentials or active accounts are included.

## Open the local prototype on Windows

Prerequisites: **Docker Desktop** (running in Linux containers mode) and **Python 3**.

1. Extract this ZIP and open PowerShell in the extracted FORENSICCHAIN folder.
2. Run:

~~~powershell
py -3 scripts/local_env.py
docker compose up --build -d
docker compose --profile demo run --rm seed
~~~

3. Open **http://127.0.0.1:8000/**. Sign in as **officer@forensicchain.invalid** with **FC2_DEMO_SEED_PASSWORD** from the private **.env** file in this folder. The launcher **.\START-LOCAL.ps1** performs the same steps on machines that allow local scripts.
4. For a handoff or supervisor review, sign into a separate InPrivate window as **custodian@forensicchain.invalid** or **supervisor@forensicchain.invalid** using the local demo password. The seed creates all seven fictional accounts. Never use that shared demo password outside loopback development.
5. Run **docker compose down** to stop the services without deleting the database. Keep the local encryption key with backups; losing it makes encrypted evidence unreadable. Do not share **.env** or use **down -v** if you need to preserve the database.

The demo profile uses local PostgreSQL and a separate worker, exposes the UI **only on loopback**, and labels local handoffs as **Locally confirmed**, not blockchain commitments. The React bundle is already supplied. Without Docker, see [Deployment](docs/DEPLOYMENT.md) for running the Python app/worker with an existing PostgreSQL instance.

## Try the research workflow

- **Digital vault → Synthetic incident note → Verification:** verify the encrypted original, then upload a different text file to see **Hash mismatch**.
- **PEPTDS 2.0 → Sample wristwatch → Verification:** submit a fictional seal photograph. Matching a serial number alone does not establish authenticity. An authorized examiner or supervisor may also submit an object photograph. The worker retains hashes, actual baseline measurements, and decision reasons.
- **Chain of custody:** initiate as current custodian, then confirm from the recipient's own session. A local-only handoff is explicitly non-ledger. In the Fabric profile, acceptance remains pending until a real committed anchor is read from the ledger.
- **Exceptions & review:** Inspect the reason, open the visual evidence, and use a separate supervisor account for a reasoned decision. Download a PDF extract from an evidence record. In Settings, open Swagger documentation for all implemented API routes.

