# InsiderLens

**Predict the Threat. Simulate the Consequences. Prevent the Damage.**

Local hackathon prototype for Track 1 — Project Doomsday: The Multiverse Protocol. Investigate a synthetic employee activity snapshot, inspect model evidence, then compare four possible responses before recording a simulated decision. Nothing here changes real accounts, permissions, devices or files.

## Deploy on Render with optional authentication

The [Render Blueprint](render.yaml) builds React and runs the API and both ML engines as **one web service**. [The hosted entry point](backend/hosted.py) serves the dashboard and its assets from the same HTTPS origin as the API. No separate frontend project, CORS configuration or database server is needed.

1. Commit and push the deployment changes to your GitHub repository. Keep the repository root as the build directory. Confirm GitHub includes `render.yaml`, `frontend/package-lock.json`, `backend/hosted.py` and the model artifacts listed below. Do not commit a password or `.env` file.
2. In the [Render dashboard](https://dashboard.render.com/), choose **New → Blueprint**, connect the GitHub repository, name the Blueprint `insiderlens`, choose `main` and leave the Blueprint path at `render.yaml`.
3. Set `INSIDER_AUTH_ENABLED` to `true` for login or `false` for public access. For `INSIDER_PASSWORD`, generate a unique 32-character alphanumeric password. You can leave it configured in both modes; public mode ignores it. Check the plan and click **Deploy Blueprint**.
4. Once Live, open the assigned HTTPS URL in a private window. Protected mode prompts for username `analyst` and your password. Public mode opens directly. Check Overview and trigger a synthetic scenario. `GET /api/health` is always public.

**Existing Render service:** After deploying this code, open the service → Environment → Environment Variables → Edit. Add or update both keys manually; Blueprint updates do not populate `sync: false` values. Choose **Save and deploy** after changing modes. No source edit is needed. See [Render environment variables](https://render.com/docs/configure-environment-variables).

**GitHub Actions alternative:** Repository → Settings → Secrets and variables → Actions → New repository secret. Store `INSIDER_PASSWORD` there and use the Variables tab for `INSIDER_AUTH_ENABLED`. GitHub does not forward either to Render automatically. This repository uses a direct Blueprint deployment, not a workflow that synchronises settings, so set them on Render for this deployment. Never use a `VITE_` prefix for secrets.

**Access rules:** Hosted mode defaults to `true` if the flag is missing. Invalid values stop startup. Protected mode requires at least 20 printable ASCII characters and allows reset. Public mode disables reset on the server and in the UI and limits all visitors together to 30 write requests per rolling minute (HTTP 429 with `Retry-After`). Visitors share the same state and can read notes, edit incidents and trigger scenarios. Use synthetic data only. Hosted writes require `X-InsiderLens: dashboard`, supplied by React; this header is not authentication.

**Storage and cold starts:** [Render Free](https://render.com/docs/free) spins down after 15 minutes without inbound traffic. Its local SQLite file is lost on spin-down, restart or redeploy. The app automatically seeds fresh demo data. Open the site before judging and keep a local fallback. For durable SQLite, change the Blueprint to a paid web plan, attach a [persistent disk](https://render.com/docs/disks) mounted at `/var/data`, and set `INSIDER_DB=sqlite:////var/data/insiderlens.sqlite` before recording important data. Keep one instance and one worker.

To try the hosted build locally, install the backend and frontend dependencies below, then stop any other API using the same database. Copy [.env.example](.env.example) to `.env` in the repository root if it does not exist. Set `INSIDER_AUTH_ENABLED=false` or set it to `true` and fill in `INSIDER_PASSWORD`. The root `.env` is Git-ignored. Process environment variables override file values. Restart the hosted server after edits. The separate development server (`backend.main:app`) does not apply these protections.

```powershell
npm.cmd --prefix frontend run build
.\.venv\Scripts\python.exe -m uvicorn backend.hosted:create_app --factory --host 127.0.0.1 --port 8080 --workers 1
```

Open `http://127.0.0.1:8080` locally. Use HTTPS outside loopback. See [Blueprint setup](https://render.com/docs/infrastructure-as-code).

## Run locally (Windows 11 / PowerShell)

Install Git, Python 3.13 x64 and Node.js 24 LTS with npm. Open the repository root in VS Code. Keep the supplied `AIML models` directory next to `backend` and `frontend`, including `data/history.csv`, `v2/results/model.json` and `v2/results/metrics.json`. No model training, API key, cloud service or standalone database server is needed.

First installation, from the repository root (skip the first line if `.venv` already exists):

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
npm.cmd --prefix frontend ci
```

Terminal 1 — start the API, leave it running and wait for application startup:

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Terminal 2 — start the dashboard:

```powershell
npm.cmd --prefix frontend run dev -- --host 127.0.0.1
```

Open [Overview](http://127.0.0.1:5173), [interactive API docs](http://127.0.0.1:8000/docs) or [engine status](http://127.0.0.1:8000/api/ml/status). Use the port Vite prints if 5173 is busy. Stop each process with Ctrl+C. Restarting preserves data but pauses replay. Use one API worker; replay state and write coordination are in process. Keep both servers on loopback: this demo has no authentication or production access controls.

## Demonstration and manual checks

1. **Overview:** first startup seeds 100 pseudonymous employees across Engineering, Finance, Operations, HR and IT Administration, with 24 scored routine snapshots. Start live replay. Check activity volume, department risk and the active count. Active means seen since reset, not currently logged in. Distribution, mean and high-risk counts use the latest snapshot per active employee; open critical counts Open and Investigating cases.
2. **Live Monitoring:** change speed, search for a device or filter severity, then pause. The browser polls every two seconds. Replay generates a routine snapshot every `3 / speed` seconds, independently of the browser. Manual triggers work while paused.
3. **Simulation Controls:** choose `EMP_042`. Trigger Normal activity, Midnight login, Account compromise and Data exfiltration in order. Look for changing scores and new case notifications. Compromise summarises failed attempts followed by login in one daily snapshot. Exfiltration includes a confidential archive, unusual device, USB and permission signals. The timestamp is replay time; `login_hour` is the simulated login hour.
4. **Behavioural Intelligence:** select the employee and compare daily personal and departmental medians, known devices, sensitive-file history, login distribution and score progression. Daily counters are independent synthetic snapshots, **not deltas**. Do not sum downloads across snapshots.
5. **Threat Investigation:** open the exfiltration incident. Mark it Investigating, expand SHAP, add a note and compare the timeline with the baseline. Repeat the same trigger to test grouping. Matching user and threat category within 15 minutes of the last flagged ingestion reuse an Open or Investigating case. Other statuses close the grouping window.
6. **Relationship Graph:** pan, zoom, select a node and filter by case. Animated red edges flag context for review. Peer links come from historical device use. Server names and resource associations are synthetic context, not verified data transfers or evidence of peer misconduct.
7. **Multiverse Simulator:** select the case, click **Simulate Futures**, hover the timeline, compare the four cards or expand the table. Change the security weight, delay or rate and rerun. Record a simulated choice. For a login without downloads, enter a hypothetical rate to explore nonzero exposure.
8. **Incident History:** search the case, open it, inspect saved forecasts and audit entries, add resolution details as a note and choose Reviewed, False positive or Resolved. A recorded decision does not automatically close the case.
9. Trigger **Authorised bulk backup** for the same employee. Compare with exfiltration: the known device and approval reduce volume penalties, but unusual activity stays visible and may still warrant review. Approval is a synthetic input, not an independently verified authorisation service.

**Reset demo data** clears all local events, cases, notes, decisions and forecasts and reseeds the database. The UI asks for confirmation; the API reset is immediate. It does not change the supplied models or historical CSV.

## Workflow and architecture

```mermaid
flowchart LR
  UI[React dashboard] <-->|Vite proxy /api| API[FastAPI + Pydantic]
  Replay[Scenario generator] --> Ingest[Snapshot ingestion]
  API --> Ingest
  Ingest --> Adapter[Python ML adapter]
  Adapter --> V2[V2 XGBoost + TreeSHAP + NetworkX]
  V2 --> V1[V1 profiles + Isolation Forest + rules]
  V1 --> History[Historical CSV]
  Ingest -->|snapshot + scores + grouped case| DB[(SQLite / SQLAlchemy)]
  API <--> DB
  API -->|frozen case snapshot| Futures[Four counterfactuals]
  Futures -->|forecast and decision| DB
```

The interface uses React, Vite, Tailwind CSS and custom CSS, Lucide, Recharts, React Flow and Framer Motion. The dark operations dashboard opens directly into monitoring. Cyan actions, labelled severity chips and separate observed, model and forecast panels distinguish evidence from estimates. Polling replaces WebSockets for a single-machine demo.

| Location | Responsibility |
| --- | --- |
| [backend/main.py](backend/main.py) | API, lifespan, background replay and transaction coordination |
| [backend/database.py](backend/database.py) | Relational schema, foreign keys and local `backend/demo.sqlite` |
| [backend/service.py](backend/service.py) | Automatic seed, ingestion, incident grouping and graph construction |
| [backend/ml_adapter.py](backend/ml_adapter.py) | Validated input, scenarios, baseline import and model boundary |
| [backend/simulator.py](backend/simulator.py) | Counterfactual calculations and recommendation |
| [frontend/src](frontend/src) | App shell, overview, investigations, graph, forecasts and shared API/chart components |
| [AIML models](AIML%20models) | Supplied [V1](AIML%20models/README.md), [V2](AIML%20models/v2/README.md), data, model artifacts and tests |
| [tests/test_api.py](tests/test_api.py) | Integration tests using isolated temporary SQLite databases |

```mermaid
erDiagram
  DEPARTMENTS ||--o{ USERS : includes
  USERS ||--o{ PROFILES : has
  USERS ||--o{ ACTIVITIES : generates
  DEVICES ||--o{ ACTIVITIES : identifies
  RESOURCES ||--o{ ACTIVITIES : referenced
  USERS ||--o{ INCIDENTS : concerns
  INCIDENTS o|--o{ ACTIVITIES : groups
  ACTIVITIES ||--|| RISK_HISTORY : scored
  RISK_HISTORY ||--o{ RISK_FACTORS : explains
  INCIDENTS ||--o{ SIMULATIONS : compares
  INCIDENTS ||--o{ NOTES : documents
  INCIDENTS ||--o{ AUDIT : records
```

## Model contract

The adapter uses real inference, not a mock. V2 calls V1 internally. V1 fits a cached Isolation Forest on the supplied historical data and combines the anomaly signal with contextual rules. The priority bands are Low 0–29, Moderate 30–59, High 60–79 and Critical 80–100. V2 adds a separate XGBoost classifier output, threshold, review flag, historical device peers and native TreeSHAP contributions in log-odds. SHAP explains the classifier, **not** V1 points. A V1 anomaly or V2 review flag opens or updates a case. No score represents confirmed malicious intent or a validated forecast of future behaviour.

The engine is required at startup; missing artifacts should be restored, not silently replaced by invented scores. The backend requirements cover inference and tests; the ML team's own environment files are separate. Restart and reseed after changing historical baselines to avoid mixing old and new profiles.

## REST contract

All paths below start with `/api`. See [OpenAPI](http://127.0.0.1:8000/openapi.json) for request schemas. Invalid inputs return 422, missing records 404 and duplicate event IDs or repeated choices 409.

| Method | Path | Meaning |
| --- | --- | --- |
| GET | `/health`, `/ml/status`, `/scenario/status` | Service, engine mode/cutoff, replay state |
| GET | `/dashboard`, `/dashboard/statistics` | Combined UI state or counters |
| GET | `/users`, `/users/{id}`, `/users/{id}/profile`, `/users/{id}/risk-history` | Roster, identity, baseline and newest-first scores |
| GET | `/activities?limit=200` | Newest snapshots, maximum 1000 |
| POST | `/analyze`, `/activities` | Score only or score and persist; use a [sample input](AIML%20models/contracts/examples.json) entry's `input` object. `resource` and `event_id` are optional. Use a timezone-aware timestamp. |
| GET | `/incidents`, `/incidents/{id}` | Queue or full investigation with events, notes, audit and saved runs |
| PATCH | `/incidents/{id}` | `{"status":"Investigating"}` |
| POST | `/incidents/{id}/notes` | `{"text":"Reviewed evidence"}` |
| GET | `/graph`, `/graph/{user_id}?incident_id=1` | Organisation or employee nodes and edges; case filter optional |
| POST | `/scenario/start?speed=1`, `/scenario/pause`, `/scenario/reset` | Replay controls, speed 1–6 |
| POST | `/scenario/trigger` | `{"user_id":"EMP_042","scenario":"exfiltration"}`; also `normal`, `midnight`, `compromise`, `backup` |
| POST | `/simulate` | `{"incident_id":1,"minutes":30,"delay":1,"remaining_mb":20000,"security":70}`; optional `rate` in MB/min |
| GET | `/simulations/{id}` | Stored snapshot, settings, outcomes, recommendation and choice |
| POST | `/simulations/{id}/select` | `{"index":2}`; zero-based A–D, one decision per run |

## Counterfactual assumptions

These are transparent demo rules, not trained effect estimates. Each run freezes the latest flagged event of one case. Previously observed MB are shown separately and never included in **additional** exposure. All branches use the same constant attempted rate `r` (override or observed MB / assumed 10-minute burst), horizon `T`, remaining capacity `M` and sensitivity `s = sensitive_files / max(1, files_accessed)`.

| Universe | Extra delay | Effectiveness `e` | Disruption cost |
| --- | ---: | ---: | ---: |
| A · No intervention | No control | 0 | 0 |
| B · Force reauthentication | 2 min | 0.72 | 15 |
| C · Restrict downloads | 1 min | 0.97 | 35 |
| D · Temporary isolation | 0 min | 1 | 95 |

For each minute `t`, exposure is `min(M, r × (t − e × max(0, t − d)))` where `d` is configured delay plus extra delay. Control onset at or beyond the horizon means no containment in the window. Prevented fraction `p` is `1 − exposure / exposure_A`, or zero when the baseline is zero.

Active fraction `a = max(0, 1 − d/T)`. Disruption is `cost × a`. Residual priority is `risk × (1 − e × a × coverage)`; coverage is `0.2 + 0.8s` for download restriction and 1 otherwise. Security loss is `(residual + 100 × (1 − p) × s) / (1 + s)` when baseline exposure is positive, otherwise just residual. With slider fraction `w`, the minimum `w × security_loss + (1 − w) × disruption` wins. The analyst can choose a different branch.

## Verification and roadmap

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s 'AIML models' -v
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
npm.cmd --prefix frontend run build
```

Verified locally: 11 supplied ML tests, 4 API integration tests and 4 hosted-mode tests passed. Hosted tests cover both authentication modes, configuration precedence, public write throttling, reset permissions, assets and API access. Passing synthetic tests is not a real-world accuracy claim. The frontend build produces `frontend/dist`; serving it separately requires forwarding `/api` to FastAPI.

Single-developer handoff: verify installation and seed → rehearse the nine checks above → reset before recording the demo → capture the investigation, graph and four futures. Before any non-demo use, add authentication, authorisation, trusted approval sources, retention limits, migrations, monitoring and independent model validation. Do not expose this prototype to an enterprise network.
