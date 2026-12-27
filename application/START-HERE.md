# FORENSICCHAIN 3.4 • Seal study and custody review

This is a research prototype for synthetic evidence. Version 3.3 adds transfer holds and independent supervisor review to the 3.2 data model. It needs no new database migration. Upgrade the web API and every worker together before testing. Older versions do not apply all these checks. Review earlier mismatches separately because the update does not rewrite existing history.

## Recover your password on the live site

Select **Forgot password?** and enter your workspace email. Open the latest reset email, then enter that address again and choose a new password of 16 to 128 characters. Use the link promptly. The verification code expires within a few minutes after you click the link. Sign in again with your assigned role after the change. Never forward a reset email or share its link. This flow is independent of the numeric sign-in code setting.

The Vercel package includes the TLS root certificate and the recovery route. See PASSWORD-RECOVERY.md for configuration and tests. Local accounts still use the existing administrator workflow.

## What changed in 3.4

Open **Model registry → Seal inspection results**. Toggle the two error counts or choose **Study details** for the test design and local Fabric results. New inspections show the expanded detector alongside the earlier model. These scores never authorise a handover. The **Train and evaluate** button repeats the smaller drawing exercise. Use the separate study notebook to repeat the 900-view experiment.

See [RELEASE-3.4.md](RELEASE-3.4.md) for storage recovery, email and hosting status. This package contains the full local source and tested model weights. The training-only ZIP under research is the only input needed by the notebook.

## Try the workflow on Windows

1. Install Python 3 and start Docker Desktop with Linux containers. Extract the full project to a private folder. If you are upgrading an existing local installation, preserve its original private .env and Docker volumes. A new key cannot decrypt files created with the old key.
2. From PowerShell in that folder run `.\START-LOCAL.ps1`. The first build downloads dependencies. Use http://127.0.0.1:8000 once the services are ready.
3. Select **Police officer** and enter **officer@forensicchain.invalid**. The local training password is the value of FC2_DEMO_SEED_PASSWORD in the private .env file created at first launch. This password is shared by the local fictional users only.
4. Open **Digital vault → Synthetic incident note → Verification**. Leave the working copy blank and verify the original. Next, attach the included altered-copy.txt and verify again. Check that **Transfer on hold** appears and that **Custody** hides the request form. Keep the comparison file separately. Only its digest is recorded.
5. Open a private browser window and sign in as **Supervisor** using **supervisor@forensicchain.invalid** and the same local training password. In **Exceptions & review**, select the incident note. Examine both hashes. For this exercise, choose **Resolve**, enter “The supplied test file was the wrong working copy” and submit. The server must authenticate and rehash the original before it accepts the resolution.
6. Return to the officer window. Select **Refresh checks**, then **Custody**. Request transfer to the demo custodian. Use a separate **Evidence custodian** session with **custodian@forensicchain.invalid** to respond. Export the PDF and check the decision. Local-only confirmation is not a Fabric receipt.
7. Run `docker compose down` to stop the local services while retaining data. Use the separate START-FABRIC.ps1 setup for a Fabric lab. Stop the first stack before using the same port.

## What triggers a hold

- In an open case, a recorded SHA-256 mismatch creates a high-priority finding. Repeated comparisons against the same differing digest and source share the same active finding. All recorded comparisons remain in the event history. Judicial and closed-case comparisons remain read-only.
- A subsequent matching file alone does not clear a finding. A different authorised supervisor must review it. Upholding a high or critical finding keeps it blocked. No automatic expiry or reversal is provided for upheld findings.
- Queued and failed physical inspections block handover. Check Verification and retry failed jobs. The worker must be running.
- The recipient can still decline a request. If a hold exists when a pending ledger receipt arrives, the database retains the sender, records a held event and rejects the transfer. Investigate both records before making a new request.
- The PDF summarises review status, checks and findings. It is a research copy. A hash mismatch does not establish intent or prove who altered a file.

## Hosted testing

Use the separate Vercel ZIP for web deployment. The database must already have the 3.2 schema and linked accounts. Configure FC2_DATABASE_URL and the existing FC2_VAULT_KEY privately as server-side environment variables. Keep OTP disabled until the SMTP sender and numeric code template have been tested. The hosted build accepts up to 1 MiB per upload file. Use this release's paired laptop worker for advanced inspections and Fabric submissions. See DEPLOY.md for laptop configuration.

Verify /api/v1/health returns READY. Provision a second confirmed account with the appropriate role and case membership before trying a handoff. Include an independent supervisor with clearance before testing mismatches. Local demo accounts do not work on the hosted project. No hosted credentials are included.

## Reproduce development tests

Use Python 3.12 and the dependencies in requirements-test.txt. Install Playwright separately and set FC2_CHROMIUM to an installed Chromium executable, or install the Playwright Chromium browser. Build the frontend with npm ci and npm run build in frontend. From the project root run:

    python -m pytest -q tests
    python -m tests.browser_smoke
    python -m tests.guide_browser
    python -m tests.email_ui

The tests use temporary PostgreSQL and synthetic data. The ledger adapter and email provider are simulated in automated checks. Run the live end-to-end checks separately.
