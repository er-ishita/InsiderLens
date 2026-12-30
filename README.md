# InsiderLens

InsiderLens is a cybersecurity dashboard for investigating unusual employee activity. It compares synthetic activity with historical behaviour, explains why an account was flagged, and lets analysts compare four possible responses before recording a simulated decision.

Built for **Project Doomsday: The Multiverse Protocol**. Risk scores indicate review priority, not proof of malicious intent. No action affects real accounts or devices.

## Contents

- [Features](#features)
- [Tech stack](#tech-stack)
- [Run locally](#run-locally)
- [Try the demo](#try-the-demo)
- [Tests](#tests)
- [Deployment](#deployment)

## Features

- **Live monitoring:** Replay activity for 100 synthetic employees across five departments. Search events and filter by risk level.
- **Behavioural profiles:** Compare login times, downloads and sensitive file access with personal and departmental baselines.
- **Explainable risk scores:** Inspect Isolation Forest signals, XGBoost review decisions and SHAP contributions.
- **Incident investigation:** Explore connections between accounts, devices and resources. Track notes, case status and decisions.
- **Multiverse Simulator:** Compare no intervention, reauthentication, download restrictions and temporary isolation. Adjust the balance between security and business continuity.

## Tech stack

| Component | Technologies |
| --- | --- |
| [Frontend](frontend/) | React, Vite, Tailwind CSS, Recharts, React Flow |
| [Backend](backend/) | Python, FastAPI, Pydantic, SQLAlchemy, SQLite |
| [ML engines](AIML%20models/) | scikit-learn, XGBoost, SHAP contributions, NetworkX |
| [Deployment](render.yaml) | Render, Uvicorn |

## Run locally

Install **Python 3.13** and **Node.js 24** with npm. Open PowerShell in the repository root. The synthetic history and trained XGBoost model are included, so no separate training step is required.

**1. Install dependencies**

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
npm.cmd --prefix frontend ci
```

**2. Start the API**

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

**3. Start the frontend** in a second PowerShell terminal from the same directory.

```powershell
npm.cmd --prefix frontend run dev -- --host 127.0.0.1
```

Open the [dashboard](http://127.0.0.1:5173) or [interactive API docs](http://127.0.0.1:8000/docs). The API creates and seeds SQLite on first startup. These development servers have no login; keep them on localhost.

## Try the demo

1. Click **Start live** on the dashboard, then open **Simulation Controls**.
2. Select `EMP_042` and trigger **Data exfiltration**.
3. Open the incident notification. Compare the observed activity with the employee’s baseline and explore the relationship graph.
4. Select **Simulate Futures**. Compare projected additional exposure, containment time, residual risk and disruption. Record a simulated choice.
5. Trigger **Authorised bulk backup** for the same employee to see how approval and device familiarity affect the assessment.

## Tests

Run both test suites and check the frontend production build from the repository root:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s 'AIML models' -v
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
npm.cmd --prefix frontend run build
```

## Deployment

Currently deployed at: https://insiderlens-gvwz.onrender.com/

Create a Render Blueprint from [render.yaml](render.yaml) at the repository root. It builds the frontend and serves it alongside the API and ML engines under one URL.

| Environment variable | Purpose |
| --- | --- |
| `INSIDER_AUTH_ENABLED` | `true` (default) requires login. `false` opens the shared public demo. |
| `INSIDER_PASSWORD` | Password for `analyst`. Required when login is enabled; use at least 20 printable ASCII characters. |

Set these values in Render, not in Git. For a local hosted build, copy [.env.example](.env.example) to `.env`, configure it, build the frontend and run `backend.hosted:create_app` with Uvicorn’s `--factory` option.

**Public demo:** Visitors share notes and incident data. Reset is disabled and writes are rate-limited. Use synthetic data only. SQLite data on ephemeral storage does not survive a service restart or redeploy.
