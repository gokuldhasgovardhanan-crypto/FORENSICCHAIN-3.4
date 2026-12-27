# FORENSICCHAIN 3.4 • Validation record

18 December 2026 · Synthetic research build

Start with START-HERE.md for the Windows launch instructions. Keep the existing database and vault key. Upgrade the API and every worker together. There is no new database migration. Hosted setup and live email remain separate checks.

## 1. Dataset

The CVAT archive contains 900 JPG files, annotations.xml, labels.json and manifest.csv. The same manifest and tags are under research/cvat. These are generated views of 150 simulated packages. Label provenance is automatic. No human annotation session or real case data was used.

To review locally in CVAT, create an image task with two tag labels named intact and changed. Upload the images using their base filenames. Import annotations.xml using CVAT for images 1.1. Review one tag per image and export the reviewed XML. The input directory should contain images/, manifest.csv and annotations.xml. The labels were parsed and checked with the included loader. A live CVAT workspace import was not performed.

For a new staged study, use fictional package IDs. Keep item_id, filename, view, split and sha256 columns. Use train, validation or test as split. Only use consented mock items. Keep related views in the same split and have reviewers check visually similar duplicates. The loader rejects exact duplicates, altered bytes, inconsistent tags and cross-split IDs. It cannot identify the same physical object relabelled with a different ID.

## 2–4. Training, calibration and tracking

Open research/Seal_Study.ipynb in Colab and select research/FC34_Training_Input.zip when prompted. This smaller ZIP contains training code and public research weights. Keep the full project out of cloud notebooks. Local CPU execution of the study cells reproduced the results. Colab and CUDA have not been tested. No remote jobs were started.

The original comparison uses the shipped 3.3 bank and threshold. The second comparison holds the model fixed and selects a threshold by minimising the false alarm rate plus twice the missed change rate on validation examples. This weighting is a research choice. The third comparison learns a new 512-patch memory bank with a frozen MobileNetV3 Small backbone and calibrates it on the expanded validation split. All three use the same held-out package IDs.

| Study | Intact flagged | Changes missed | F1 |
| --- | ---: | ---: | ---: |
| Original 3.3 detector | 90 / 90 | 0 / 90 | 0.667 |
| Recalibrated detector | 8 / 90 | 0 / 90 | 0.957 |
| Expanded study | 0 / 90 | 0 / 90 | 1.000 |

90 packages trained the model, 30 calibrated it and 30 were held out. Only the 270 intact training views entered the new bank. Every package has six views. Examples come from one renderer and are correlated within a package. Perfect scores on this small controlled test do not establish real-world performance. Use a separately collected set with new materials, cameras, glare, partial obstructions, replacements and damaged seals before making field claims.

The older 40-view exercise is separate. Recalibration reduced its false alerts from 10/20 to 0/20 while retaining all 20 changed examples. The app shows both studies independently. The older drawing run also trains the object classifier and pair projection. Neither seal score changes custody decisions.

For local reproduction use Python 3.12 with the full requirements and DejaVu Sans Bold installed. Use a new output folder for every run.

```sh
python -m pip install -r requirements.txt -r research/requirements.txt
python -m research.dataset mock --generate
python -m research.study mock run01 --synthetic
python -m research.track run01 --local mlruns --export model01
```

For new staged data, omit --synthetic and keep the study local. Three MLflow runs were written and read back. The summary, tracking IDs and per-image error review are in research/results/expanded. For the optional local dashboard, install the matching full MLflow distribution. For the file backend set MLFLOW_ALLOW_FILE_STORE=true and use mlflow ui --backend-store-uri ./mlruns --host 127.0.0.1.

The private-model-export directory contains the synthetic model card, summary and weights. Publication requires an existing private Hugging Face model repository and HF_TOKEN in a secure shell. The optional command below checks repository visibility before uploading only the three export files. No remote publication occurred.

```sh
python -m research.track research/results/expanded --private-repo OWNER/REPOSITORY
```

## 5. Database and private storage

Live read-only checks found 100 cases, 1,000 evidence items, 1,000 verified intake records, a private bucket and zero archived files. The authenticated worker can make encrypted copies after local setup. The worker compares the returned ciphertext, authenticates AES-GCM, decrypts and checks the original byte count and SHA-256 before recording success. VERIFY-ARCHIVE.cmd independently rechecks existing receipts with the worker. A missing, incomplete or corrupt archive must fail. All 1,000 local fixture copies passed a separate offline restore test. This is not a hosted backup result.

Configure the worker through ENABLE-ARCHIVE.cmd on the trusted laptop. Keep the storage secret out of Vercel, the browser and Git. Start the paired worker using START-LEDGER.cmd, monitor CHECK-STATUS.cmd and finally run VERIFY-ARCHIVE.cmd. The optional positive integer FC34_BLOB_BUDGET_BYTES on the API sets a ceiling on aggregate original file sizes plus encryption overhead. Leave headroom for other PostgreSQL data. Set the same limit on all API instances. The project continues to retain encrypted originals in the database. Do not delete them.

## 6. Email

The linked inbox received a sign-in link with no numeric code. Keep the hosted code option off until the Magic Link or OTP template is configured with the numeric token. Follow EMAIL-SETUP.md, then test delivery, role binding, expiry and replay. The UI code test uses simulated provider responses.

## 7. Interface

Open Model registry and compare false alarms and missed changes. Study details opens an accessible Radix dialog with the split and local Fabric benchmark. The Recharts panel loads on demand. The figures are static study results, independent of the current service status. Physical inspections also include the expanded detector and heatmap when that model is available.

## 8. Blockchain

A local three-organisation Fabric 2.5.12 network ran the existing contract with police, lab and judicial identities. Valid commits confirmed the handover. Replaying an identical event returned its first receipt and an altered digest failed verification. A loopback-only patch included in blockchain/native was used when building the peer in this restricted test environment. No public ledger or real records were used.

Caliper 0.6.0 used one worker and alternated police and lab registrations. At target rates of 2 and 6 TPS it completed 24/24 and 24/24 writes at 2.1 and 5.5 TPS, with mean latencies of 0.32 and 0.29 seconds. A distinct serial application test committed 24 writes with p95 of 568.02 ms. These short local runs cannot estimate production capacity. The accompanying Caliper report preserves the data tables with unused chart scripts removed.

To repeat on a Linux x86-64 research machine, put the Fabric and CA binaries on PATH with their config folder adjacent. Install Go matching blockchain/chaincode/go.mod, Node 24 and PyYAML. Use a new private FC24_HOME for each fresh isolated lab. Run from the project root.

```sh
npm ci --prefix blockchain/gateway
npm run build --prefix blockchain/gateway
npm ci --prefix blockchain/benchmark
export FC24_HOME="$HOME/fc34-isolated"
python blockchain/native/network.py python -m tests.live_fabric
python blockchain/native/network.py python blockchain/benchmark/run.py
```

Never distribute FC24_HOME or the identities in it. The development certificate keys stay in that folder. Refer to research/results/fabric.json and research/results/caliper.html for the measured runs.

## 9. Release checks

The production frontend built successfully. Thirty Python tests passed on temporary PostgreSQL. Chromium covered seven roles, guided help, simulated email codes, seal comparison controls, mobile layout, training and evidence checks. The Vercel package passed local checks for anonymous access denial, expected missing-secret response, host validation, static assets, live endpoint and disabled email code option. Docker Desktop on Windows and an authenticated Vercel deployment remain unverified.

Use the separate Vercel ZIP at project root. Configure the existing FC2_DATABASE_URL and FC2_VAULT_KEY privately, never as frontend variables. The web API needs TLS and the existing fc2_runtime login. Prefer the Supabase transaction pooler for serverless requests. Keep the laptop worker on the session pooler. The web build has a 1 MiB per-file limit. It queues inspections and ledger operations for the separate worker. A live address must pass the unauthenticated checks below followed by sign-in, a two-user synthetic handoff, an independent hold review and ledger receipt verification.

```sh
python -m scripts.hosted_check https://YOUR-APP-HOST
```
