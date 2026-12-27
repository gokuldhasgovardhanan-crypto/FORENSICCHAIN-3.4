# FORENSICCHAIN 3.4 • Hosted password recovery

This update adds a Supabase email reset link to the Vercel web app. It preserves the existing authentication roles, evidence data, and worker configuration.

## Deployment

1. Apply backend/migrations/004_recovery.sql once with the database owner after the existing schema and grants. The private fc2 schema must stay outside the Data API.
2. In Supabase Authentication, add https://forensicchain-vercel-32.vercel.app/reset-password as an exact redirect URL. Keep the default reset email with the Supabase confirmation link. This flow requires email delivery and consumes provider quota.
3. Deploy the matching web archive to the existing Vercel production project with the original two Production secrets. If migrating to another domain, update the fixed HTTPS destination in api/index.py and the Supabase allowlist together. The production route rewrites to index.html. Preview builds leave recovery disabled.
4. Run python -m scripts.hosted_check https://forensicchain-vercel-32.vercel.app from this source folder. This checks the route and public status. Complete the final step in the account owner's inbox to verify the password update.

## Safety and operation

The request endpoint responds generically to protect account privacy. Wait 90 seconds before resending. A send request can be accepted by the app even when the mail service declines it. Look for the PASSWORD_RECOVERY_REQUESTED event and check delivery before requesting another email.

The server sends a PKCE challenge and keeps an encrypted verifier for at most one hour of validity. Expired rows are removed on subsequent sends. The browser clears the callback code from the URL and requires the email plus a matching password pair. The API redeems the code with Supabase, checks the linked account and rejects accounts with verified second factors. A successful update revokes app sessions, resets the failed sign-in counter and records PASSWORD_RESET_COMPLETED. Do not share links or log codes or passwords.

## Repeat the local checks

Run python -m pytest tests/test_recovery.py with the web dependencies and pytest installed. Build frontend with npm ci and npm run build in frontend. From the project root run python -m tests.recovery_ui with Playwright and Chromium installed. Both tests simulate the authentication provider. They require no live email, users or evidence.
