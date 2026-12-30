# Road Reliability Engineering

The project is organized into three main areas:

- [`backend/`](./backend/) — FastAPI service, TomTom collector, analysis module,
  Python dependencies, tests, and Docker image definition.
- [`frontend/`](./frontend/) — React dashboard.
- [`deploy/`](./deploy/) — Docker Compose and Kubernetes deployment files.

See the [onboarding guide](./ONBOARDING.md) for the application flowchart,
endpoint overview, and detailed local and deployment steps.

## Full local architecture demo (no cloud account or API key)

With Docker Desktop running, start the complete local stack from the project
root in PowerShell:

```powershell
docker compose --profile demo -f deploy\docker\docker-compose.yml --project-directory . up --build
```

Open the dashboard at `http://127.0.0.1:5173` and the API docs at
`http://127.0.0.1:8000/docs`. This starts a local MongoDB with a persistent
Docker volume, the FastAPI service, an Nginx-served React dashboard, and a
synthetic simulator that seeds 14 days of history and then writes fresh
readings every 10 minutes. No cloud tenant, TomTom key, or external database
is used. Stop with Ctrl+C.

The local stack demonstrates the same application flow as the cloud diagram:
ingestion -> storage -> processing and prediction -> API -> dashboard. It is
not a drop-in simulation of managed Kafka/Flink, Kubernetes, cloud IAM, or
external data providers; it keeps those costly/integration-heavy components
out of the student's local demo. See [ONBOARDING.md](./ONBOARDING.md) for the
component mapping and the optional live-collection profile.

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

## Public demo deployment (Vercel + MongoDB Atlas)

Vercel can host the FastAPI backend as a Python Function and the React app as a
separate Vite project. The backend entrypoint is [`backend/app.py`](./backend/app.py);
the Vercel project root must be `backend`. The frontend project root is
`frontend`. Both projects can be imported from the same Git repository.

1. Push the repository to a Git provider and import it into Vercel twice. Set
   the first project's **Root Directory** to `backend` and the second one's
   to `frontend`. Vercel detects FastAPI from `backend/requirements.txt` and
   uses `backend/.python-version` (Python 3.12).
2. Create an Atlas database user and database, then copy its `mongodb+srv://`
   connection string. In Atlas Network Access, allow connections from anywhere
   (`0.0.0.0/0`) if required by Vercel's serverless egress; use a strong,
   database-scoped user and never put this URI in the frontend.
3. In the backend Vercel project's Production environment variables, set
   `MONGO_URI` to the Atlas connection string and `CORS_ORIGINS` to the
   frontend's stable production origin, e.g. `https://your-site.vercel.app`
   (scheme and hostname only). Do not set `TOMTOM_KEY` there; the API does not
   call TomTom.
4. Deploy the backend. Check `https://<backend-project>.vercel.app/health`.
   Set `VITE_API_BASE_URL` in the frontend Vercel project to that backend URL
   with no trailing slash, then redeploy the frontend.
5. Visit the frontend and verify that the dashboard reports the API online.
   The API requires readings in Atlas; an empty collection will not provide
   real corridor metrics.

**Free-plan limitation:** Vercel Hobby cron jobs can run only once per day,
not every ten minutes. The FastAPI API can be hosted on Hobby within its usage
allowances, but this does not keep the TomTom collector running. Run the
collector manually or choose a separate scheduler/worker for ongoing
collection.

The API is public and currently has no authentication or rate limiting. Treat
it as a public demo and do not store sensitive data in this database. Keep
MongoDB credentials only in the backend project's Vercel environment settings.

## Collect real traffic data locally

Set a valid `TOMTOM_KEY` in the ignored root `.env` file and configure the
corridors in `backend/roadrel/config.py`. If the demo simulator is already
running, stop it first. Start the MongoDB, API, dashboard, and live collector
profile from the project root:

```powershell
docker compose --env-file .env --profile live -f deploy\docker\docker-compose.yml --project-directory . up --build
```

Set `DATA_MODE=tomtom` and `MONGO_VOLUME=roadrel-live-data` in `.env` so the
dashboard identifies the feed correctly and live readings use a separate
MongoDB volume from the synthetic demo.
This profile calls TomTom and stores the returned readings in local MongoDB;
it does not incur cloud hosting costs, but it does use the TomTom service and
its terms/limits. The dashboard is at `http://127.0.0.1:5173` and the API is
at `http://127.0.0.1:8000`. For Kubernetes instructions, see the onboarding
guide and manifests in [`deploy/k8s/`](./deploy/k8s/).

Check TomTom's terms on storing data before collecting or publishing.
