import os
from pathlib import Path

# Supabase Dashboard > Database Settings > SSL configuration. Keep hostname verification on.
os.environ.setdefault("FC2_SSL_ROOT_CERT", str(Path(__file__).resolve().parents[1] / "backend" / "prod-ca-2021.crt"))
os.environ.update(FC2_AUTH_PROVIDER="supabase", FC2_WEB_ONLY="1", FC2_LOCAL_HTTP="0",
                  FC2_ALLOW_LOCAL_CUSTODY="0", FC2_QUEUE_FABRIC="1", FC2_UPLOAD_MIB="1")
os.environ.setdefault("FC2_EMAIL_OTP", "0")
os.environ.setdefault("FC2_PUBLISHABLE_KEY", "sb_publishable_urtDU04f8PRSFT_Y_3tZ5g_T1z-9a13")
names = [os.getenv(k,"") for k in ("VERCEL_URL","VERCEL_PROJECT_PRODUCTION_URL","VERCEL_BRANCH_URL","FC2_ALLOWED_HOSTS")]
os.environ["FC2_ALLOWED_HOSTS"] = ",".join(filter(None,names))
if os.getenv("VERCEL_ENV")=="production":
    os.environ["FC2_RESET_URL"]="https://forensicchain-vercel-32.vercel.app/reset-password"
from backend.main import app
