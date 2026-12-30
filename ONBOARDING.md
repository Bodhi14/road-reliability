# Road Reliability: onboarding guide

## Project layout

```text
backend/
  roadrel/                 FastAPI app, collection, storage, metrics, prediction
  road_reliability.py      Route/leg reliability analysis and plots
  tests/                   Backend tests
  requirements.txt         Python dependencies
  Dockerfile               Backend application image
frontend/                  React dashboard
deploy/
  docker/docker-compose.yml
  k8s/app.yaml
.env                       Local secrets; ignored by Git
```

## Who is the FastAPI client?

FastAPI is the HTTP server; its client is any person or program making HTTP
requests to it. The React client is the `frontend/` app. It presents readings
and forecasts from the API; Swagger UI at `http://127.0.0.1:8000/docs`, curl, or
Postman can also make requests. The API is served by Uvicorn from
`roadrel.api:app`, with the working directory set to `backend/`.

| Endpoint | Purpose |
| --- | --- |
| `GET /health` | Process health check |
| `GET /freshness` | Age of the latest stored reading; returns HTTP 503 if collection is stale |
| `GET /reliability` | Reliability summary computed from stored readings |
| `GET /predict` | Cached congestion predictions, refreshed at most every 10 minutes |

## Program control flow

```mermaid
flowchart TD
    subgraph Collect["Collector (one pass, repeated by Compose every 10 minutes)"]
        A["Start roadrel.collector"] --> B{"TOMTOM_KEY set?"}
        B -- No --> C["Exit with Set TOMTOM_KEY"]
        B -- Yes --> D["Timestamp this polling run"]
        D --> E["For each corridor in roadrel.config.CORRIDORS"]
        E --> F["Call TomTom Routing API"]
        F --> G{"Request and response valid?"}
        G -- No --> H["Log corridor error; continue"]
        G -- Yes --> I["Record live and free-flow seconds"]
        H --> J{"Any successful readings?"}
        I --> J
        J -- No --> K["Exit: All requests failed"]
        J -- Yes --> L["storage.save(rows)"]
        L --> M{"MONGO_URI set?"}
        M -- Yes --> N["Insert into roadrel.readings"]
        M -- No --> O["Append to DATA_PATH CSV"]
    end

    subgraph Serve["API server (Uvicorn)"]
        P["Start uvicorn roadrel.api:app"] --> Q["HTTP client requests endpoint"]
        Q --> R{"Which endpoint?"}
        R -- "/health" --> S["Return process status"]
        R -- "/freshness" --> T["Load readings; calculate age"]
        R -- "/reliability" --> U["Load readings; compute metrics"]
        R -- "/predict" --> V{"Prediction cache older than 10 minutes?"}
        V -- Yes --> W["Load readings; predict and refresh cache"]
        V -- No --> X["Return cached prediction"]
        W --> X
    end

    N --> Y["MongoDB: roadrel.readings"]
    O --> Z["Local CSV"]
    Y --> AA["storage.load()"]
    Z --> AA
    AA --> T
    AA --> U
    AA --> W
    S --> AB["HTTP response to client"]
    T --> AB
    U --> AB
    X --> AB

    subgraph Analysis["Separate offline analysis: backend/road_reliability.py"]
        AC["Run python road_reliability.py from backend/"] --> AD{"MONGO_URI set?"}
        AD -- No --> AE["Generate standalone synthetic route/leg data"]
        AD -- Yes --> AF["Read configured MongoDB collection"]
        AE --> AG["Normalize columns; compute TTI and time buckets"]
        AF --> AG
        AG --> AH["Group by route and hour; bootstrap confidence intervals"]
        AH --> AI["Write CSV and per-route PNG plots to backend/outputs/"]
    end
```

### Data-shape note

The collector currently writes `ts`, `corridor`, `travel_s`, and `freeflow_s`
to the `roadrel.readings` collection (or the configured CSV). The standalone
analysis module expects route/leg-style fields and defaults to a
`route_snapshots` collection. To analyze collector data directly, map
`route_id` to `corridor`, `live_s` to `travel_s`, and `free_s` to `freeflow_s`
in `COLUMN_MAP` in `backend/road_reliability.py`; `leg_id` may be absent. Set
`MONGO_DB_NAME=roadrel` and `MONGO_COLLECTION=readings` when running against
the collector's MongoDB data.

## Run locally with sample data (no TomTom key or MongoDB needed)

Use Python 3.12, matching the version in the backend Docker image. From
PowerShell at the project root, create a virtual environment and install
backend dependencies:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
```

Start the API's sample data and server from `backend/`:

```powershell
Set-Location .\backend
..\.venv\Scripts\python.exe -m roadrel.synthetic
..\.venv\Scripts\python.exe -m uvicorn roadrel.api:app --reload
```

Open `http://127.0.0.1:8000/docs` to call the endpoints. Try `/health`,
`/reliability`, and `/predict`. The synthetic dataset is intentionally dated,
so `/freshness` can return HTTP 503; that endpoint expects recent collection
data. Stop the local server with Ctrl+C.

Run backend tests from a second terminal at the project root:

```powershell
Set-Location .\backend
..\.venv\Scripts\python.exe -m pytest
```

### Start the React client

Keep the API running in the first terminal. In a second PowerShell terminal,
from the project root:

```powershell
Set-Location .\frontend
npm install
npm run dev
```

Open the Vite URL shown in the terminal (normally `http://localhost:5173`).
The Vite development server proxies API calls to `http://127.0.0.1:8000`. Set
`API_PROXY_TARGET` before `npm run dev` if the API is listening elsewhere.
If the API is offline, the dashboard enters a clearly marked preview mode with
illustrative sample numbers. Start FastAPI to display actual results. The
client refreshes automatically once a minute; use **Refresh** to request the
current API results immediately.

Build the static client bundle with `npm run build` from `frontend/`. The built
files are written to `frontend/dist/`; hosting that bundle publicly requires
configuring the API URL and allowing browser requests from the frontend origin.

Run the standalone reliability-analysis sample pipeline from `backend/`:

```powershell
Set-Location .\backend
..\.venv\Scripts\python.exe road_reliability.py
```

It creates `backend/outputs/reliability_by_route_hour.csv` and one
`backend/outputs/reliability_<route_id>.png` per sample route.

## Run the API, collector, and local MongoDB with Docker Compose

1. In the ignored root `.env` file, replace the `TOMTOM_KEY` placeholder with
   a valid, rotated TomTom Routing API key. Do not commit `.env`.
2. Edit `CORRIDORS` in `backend/roadrel/config.py` to set the route endpoints
   you want to poll.
3. Make sure Docker Desktop is running, then run in PowerShell from the project
   root:

   ```powershell
   docker compose --env-file .env -f deploy\docker\docker-compose.yml --project-directory . up --build
   ```

Compose starts MongoDB, the FastAPI server, and a collector loop. The collector
calls TomTom for each configured corridor, stores successful readings in
MongoDB, then waits 10 minutes before the next pass. The API is bound to
`127.0.0.1:8000`; browse to `http://127.0.0.1:8000/docs`. Stop the services with
Ctrl+C. Compose uses its own MongoDB container, not Atlas.

To show the React client alongside Compose, open a second PowerShell terminal,
then run `Set-Location .\frontend; npm install; npm run dev` from the project
root. Open the Vite URL printed in the terminal.

## Kubernetes (kind)

From the project root, build and load the backend image, then apply the
manifests:

```powershell
docker build -t roadrel:local -f backend\Dockerfile backend
kind create cluster
kind load docker-image roadrel:local
kubectl create secret generic tomtom --from-literal=key=$env:TOMTOM_KEY
kubectl apply -f deploy\k8s\
kubectl port-forward svc/api 8000:8000
```

## Connect a shared FastAPI client

For other people or an application to use the API, deploy the API service to a
reachable host and configure it with the same database used by the collector.
Give clients the deployed base URL and endpoint paths. Keep MongoDB credentials
server-side; clients should call the FastAPI endpoints, not connect directly to
the database. The Compose port binding is local-only, so Compose as written is
for development on the same machine, not public hosting.

## Host a public demo (Vercel + MongoDB Atlas)

The repository includes a Vercel FastAPI entrypoint in `backend/app.py` and
React SPA configuration in `frontend/vercel.json`. Import the repository into
Vercel as two projects, each with a different root directory.

1. **MongoDB Atlas:** create a database user and database; copy the
   `mongodb+srv://` connection string. Vercel serverless functions may require
   allowing `0.0.0.0/0` in Atlas Network Access. Restrict the user to the
   project database and use a strong password. Never put the connection string
   in frontend settings or source files.
2. **Backend project:** import the repository into Vercel and set **Root
   Directory** to `backend`. Vercel detects FastAPI from `requirements.txt`,
   exports the app from `app.py`, and uses Python 3.12 from `.python-version`.
   Add Production environment variables `MONGO_URI` (Atlas connection string)
   and `CORS_ORIGINS` (the frontend's stable origin, scheme and hostname only,
   e.g. `https://your-site.vercel.app`). Deploy and test `/health`.
3. **Frontend project:** import the same repository again and set **Root
   Directory** to `frontend`. Vercel's Vite defaults use `npm run build` and
   output directory `dist`. Set Production `VITE_API_BASE_URL` to the backend
   deployment URL without a trailing slash, then redeploy.
4. Open the frontend and verify its API status. Real metrics require readings
   in Atlas; Vercel does not start the collector when deploying the API.

**Free-plan constraint:** Vercel Hobby supports cron schedules no more often
than once per day, so it cannot run this project's collector every ten
minutes. The backend API may fit the Hobby usage allowances, but continuous
TomTom collection needs a separate scheduler/worker, or the collector can be
run manually.

The API currently has no authentication or rate limiting. Treat the URL as a
public demo, do not store sensitive data in this database, and keep MongoDB
credentials only in the backend project's Vercel environment variables.
