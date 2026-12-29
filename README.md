# Road Reliability Engineering

The project is organized into three main areas:

- [`backend/`](./backend/) — FastAPI service, TomTom collector, analysis module,
  Python dependencies, tests, and Docker image definition.
- [`frontend/`](./frontend/) — React dashboard.
- [`deploy/`](./deploy/) — Docker Compose and Kubernetes deployment files.
- [`render.yaml`](./render.yaml) — Render API and scheduled collector blueprint.

See the [onboarding guide](./ONBOARDING.md) for the application flowchart,
endpoint overview, and detailed local and deployment steps.

## Quick start (local sample data)

From the project root in PowerShell, create an environment and install backend
dependencies:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
```

Start the API with sample readings in one terminal:

```powershell
Set-Location .\backend
..\.venv\Scripts\python.exe -m roadrel.synthetic
..\.venv\Scripts\python.exe -m uvicorn roadrel.api:app --reload
```

Open `http://127.0.0.1:8000/docs` for the API, or start the React client in a
second terminal:

```powershell
Set-Location .\frontend
npm install
npm run dev
```

Use the Vite URL printed in the terminal (normally
`http://localhost:5173`). If the API is offline, the dashboard clearly labels
its illustrative preview values.

Run Python tests from `backend/`:

```powershell
Set-Location .\backend
..\.venv\Scripts\python.exe -m pytest
```

## Public demo deployment (Vercel + Render + MongoDB Atlas)

The React app is deployed as a Vercel Vite site. The FastAPI service and the
10-minute collector run as separate Render services, sharing a MongoDB Atlas
connection. They are configured in [`render.yaml`](./render.yaml). No database
or API credentials belong in the repository or Vercel frontend settings except
the public API base URL.

1. Push this repository to a Git provider account connected to Render and
   Vercel. The Render Blueprint and Vercel Git integration deploy from that
   repository.
2. Create an Atlas database user and database, then copy its `mongodb+srv://`
   connection string. Configure Atlas Network Access to allow the Render
   service's outbound IP ranges. Never put this value in frontend variables.
3. In Vercel, import the repo and set the project **Root Directory** to
   `frontend`. Deploy once without `VITE_API_BASE_URL` to get the public site
   URL; the dashboard will clearly show that the API is not connected yet.
   Vercel's Vite defaults use `npm run build` and `dist`.
4. In Render, create a **Blueprint** from the repository root using
   [`render.yaml`](./render.yaml). When prompted, provide `MONGO_URI` in the
   `road-reliability-shared` environment group, the rotated `TOMTOM_KEY` for
   the collector, and `CORS_ORIGINS` as the Vercel production origin (scheme
   and hostname only, e.g. `https://your-site.vercel.app`). Render Cron Jobs
   are billed separately (minimum $1/month plus compute usage); its free web
   service can spin down when idle, so the first API request may be slow.
5. Add `VITE_API_BASE_URL` to Vercel's Production environment variables with
   the deployed Render API URL (no trailing slash), then redeploy the frontend.
   Use a stable production domain for CORS; Vercel preview URLs change per
   deployment.
6. Visit the Vercel URL. Confirm `/health` works at the Render API URL and the
   dashboard reports the API online. After the first successful scheduled
   collection, the real corridor metrics will populate.

The API is public and currently has no authentication or rate limiting; share
the demo URL only with that limitation in mind. Keep TomTom and Atlas secrets
in Render's secret environment variables.

## Collect real traffic data locally

Set a valid `TOMTOM_KEY` in the ignored root `.env` file and configure the
corridors in `backend/roadrel/config.py`. Start the local MongoDB, API, and
collector from the project root:

```powershell
docker compose --env-file .env -f deploy\docker\docker-compose.yml --project-directory . up --build
```

The API is available at `http://127.0.0.1:8000`. For Kubernetes instructions,
see the onboarding guide and manifests in [`deploy/k8s/`](./deploy/k8s/).

Check TomTom's terms on storing data before collecting or publishing.
