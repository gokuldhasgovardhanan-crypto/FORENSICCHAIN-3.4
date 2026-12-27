# Run and deploy

## Local profile (tested components, Docker recipe supplied)

Use README.md for Windows/Compose. For Linux/macOS with an existing PostgreSQL instance, install Python 3.12, Node 24 if you need to rebuild the frontend, and optionally Tesseract (English) and FFmpeg. The ZIP includes the built frontend.

1. Create a separate database and an application login role named **fc2_runtime**. Use a trusted migration session with **FC2_ADMIN_DSN**; optionally pass the private role password as **FC2_ROLE_PASSWORD** to create that role if absent.
2. Set **FC2_DATABASE_URL** to the connection string for that role and **FC2_VAULT_KEY** to the Base64 encoding of 32 random bytes. For a local loopback demo alone set **FC2_AUTH_PROVIDER=local**, **FC2_LOCAL_HTTP=1**, **FC2_ALLOW_LOCAL_CUSTODY=1**, **FC2_ENABLE_DEMO_SEED=1**, and a unique **FC2_DEMO_SEED_PASSWORD** of at least 16 characters. Supply these via private environment variables, never a URL in chat.
3. Run these commands from the project root in separate terminal sessions as noted:

~~~sh
python -m venv .venv
# Activate the environment in this shell and in the worker shell.
pip install -r requirements.txt
python -m scripts.setup migrate
python -m scripts.setup seed   # local test data only
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --no-access-log
# Separate long-running worker shell, with the same runtime environment:
python -m backend.worker
~~~

If rebuilding the UI: run **npm ci** and **npm run build** in **frontend/** before starting the backend. For an empty, non-seeded deployment, use **python -m scripts.setup user --email USER_ADDRESS --name "Account Administrator" --role administrator** with a private **FC2_NEW_USER_PASSWORD**.

