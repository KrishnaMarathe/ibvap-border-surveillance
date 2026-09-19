# IBVAP Supabase and deployment

## Supabase setup

1. Create a new Supabase project and keep its database password private.
2. In **SQL Editor**, run `database/supabase_schema.sql`.
3. In **Storage**, create a **private** bucket called `ibvap-evidence` for snapshots and clips.
4. Copy `backend/.env.example` to `backend/.env` and set:

```ini
DATABASE_URL=postgresql+psycopg://postgres:<password>@db.<project-ref>.supabase.co:5432/postgres
SUPABASE_URL=https://<project-ref>.supabase.co
SUPABASE_SERVICE_ROLE_KEY=<service-role-key>
SUPABASE_STORAGE_BUCKET=ibvap-evidence
```

The service-role key is backend-only. It must never be added to `frontend-react/.env` or committed to Git.

## Deployment shape

- Deploy `frontend-react` to Vercel or Netlify.
- Deploy FastAPI to Render, Railway, or a Docker VM with access to the required cameras.
- Use a secure HTTPS domain for the API and configure the frontend API base URL to that domain.
- Set `VITE_API_BASE_URL=https://your-api-domain.example` in the frontend host settings.
- Set `SIH_CORS_ORIGINS=https://your-frontend-domain.example` in the backend host settings.
- Keep RTSP camera ingest near the camera network. Browser hosting cannot directly ingest protected RTSP feeds.

## Before going live

- Move the SQLite data with a tested one-time migration after connecting FastAPI to PostgreSQL.
- Set a long `SIH_SESSION_SECRET`.
- Enable Supabase backups and private evidence retention rules.
- Configure CORS only for the deployed frontend domain.
- Run a real webcam and RTSP test after deployment.
