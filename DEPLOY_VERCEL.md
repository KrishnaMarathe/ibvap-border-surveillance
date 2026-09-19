# IBVAP deployment: Vercel + FastAPI

The React interface is deployed on Vercel. The FastAPI service must be deployed separately because live camera ingestion, YOLO inference and RTSP streams need a continuously running Python process.

## 1. Deploy the backend

Deploy this repository to Render as a Docker web service using `render.yaml`. Set these private environment variables in Render:

```ini
DATABASE_URL=postgresql+psycopg://...
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_SERVICE_ROLE_KEY=your-secret-key
SUPABASE_STORAGE_BUCKET=ibvap-evidence
SIH_HTTPS_ONLY=1
SIH_SESSION_SAME_SITE=none
SIH_CORS_ORIGINS=https://your-vercel-domain.vercel.app
```

After deploy, confirm `https://your-backend-domain/api/health` returns `database_engine: postgresql`.

## 2. Deploy the frontend to Vercel

Import this repository in Vercel and set the **Root Directory** to `frontend-react`.

Add the environment variable:

```ini
VITE_API_BASE_URL=https://your-backend-domain
```

Vercel detects the Vite build automatically. The `vercel.json` file preserves React routes when a page is refreshed.

## 3. Update backend CORS

Once Vercel gives you the final domain, replace `SIH_CORS_ORIGINS` on Render with that exact HTTPS domain and redeploy the backend.

Never add `SUPABASE_SERVICE_ROLE_KEY` or `DATABASE_URL` to Vercel; both remain backend-only secrets.
