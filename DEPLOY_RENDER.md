# Deployment package

This repository can be deployed as **one FastAPI + React service**. The Docker image builds the React interface and FastAPI serves it from the same HTTPS domain, keeping login sessions reliable.

## Render deployment

1. Put this folder in a GitHub repository.
2. In Render, choose **New → Blueprint** and select that repository. Render reads `render.yaml`.
3. Before the first deploy, change `SIH_CORS_ORIGINS` to the final `https://` domain Render assigns, then redeploy.
4. Set `VITE_PLATFORM_VIDEO_URL` as a Docker build argument only if you have your own YouTube embed URL.
5. Open `/` after deployment. The landing page provides the 18-step tour and password-free evaluation workspaces. Actual officer sign-in remains at `/login`.

The included persistent disk stores the SQLite evaluation database and evidence files. For a multi-site production deployment, complete the existing PostgreSQL/Supabase migration before storing real operational data.
