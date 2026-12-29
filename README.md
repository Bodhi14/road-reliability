# Road Reliability Engineering

The project is organized into three main areas:

- [`backend/`](./backend/) — FastAPI service, TomTom collector, analysis module,
  Python dependencies, tests, and Docker image definition.
- [`frontend/`](./frontend/) — React dashboard.
- [`deploy/`](./deploy/) — Docker Compose and Kubernetes deployment files.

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

## Collect real traffic data

Set a valid `TOMTOM_KEY` in the ignored root `.env` file and configure the
corridors in `backend/roadrel/config.py`. Start the local MongoDB, API, and
collector from the project root:

```powershell
docker compose --env-file .env -f deploy\docker\docker-compose.yml --project-directory . up --build
```

The API is available at `http://127.0.0.1:8000`. For Kubernetes instructions,
see the onboarding guide and manifests in [`deploy/k8s/`](./deploy/k8s/).

Check TomTom's terms on storing data before collecting or publishing.
