# FORENSICCHAIN 3.4 · Email codes

Supabase mode supports passwordless sign-in alongside passwords. This is an alternative login method, not two-factor authentication. Existing MFA-enrolled accounts remain blocked until the app supports their additional factor. The isolated local demo keeps its original password login.

1. In the FORENSICCHAIN Supabase project open Authentication → Email templates. Back up the current Magic Link or OTP template. For existing confirmed accounts add the following line to its body. Keep any links required by other clients.

   <pre>&lt;p&gt;Your FORENSICCHAIN sign-in code is {{ .Token }}. Do not share this code.&lt;/p&gt;</pre>

2. Verify email delivery configuration. Use a dedicated SMTP provider for recipients outside the Supabase project team. Review provider quotas and code expiry. No SMTP credentials belong in the browser or source repository.
3. Deploy the updated API and frontend together. The paired stack and Vercel build default to disabled. Enable FC2_EMAIL_OTP=1 on the API only after testing the numeric template. For paired Compose set this in .env.gateway. Set FC2_EMAIL_OTP=0 in the API environment and restart if delivery is unavailable. No schema migration is needed.
4. Select Email code and the assigned role. Use an existing confirmed address linked to an active application account. Choose Send code, check the inbox, then enter the latest 6–10 digit code in the app. Preserve leading zeros. Never share codes in chat.
5. Verify that the expected account and cases appear. Sign out. A used code must fail on a second attempt. If only a link arrives, check the template. If no mail arrives, check the assigned role, linked identity, spam folder, Auth logs and SMTP limits. Wait at least 60 seconds before requesting a new code.

Requests do not create users. A generic acknowledgement is not evidence of delivery. Verification requires a confirmed identity matching the application UUID and role. The local browser test uses a simulated inbox response. The 18 December 2026 live test reached the linked inbox with a sign-in link. There was no numeric token in the message.

[Supabase email OTP documentation](https://supabase.com/docs/guides/auth/auth-email-passwordless) · [SMTP configuration](https://supabase.com/docs/guides/auth/auth-smtp)
