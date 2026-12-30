# InsiderLens | ECE prototype 01

Extract the archive. Open the directory containing demo.py in VS Code. In PowerShell with Python 3.11 or 3.12 installed, run

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r ml/requirements.txt
.\.venv\Scripts\python.exe demo.py
.\.venv\Scripts\python.exe -m unittest -v
```

Tested with scikit-learn 1.8.0. Training happens locally on first use in each process. Run python ml/generate.py to regenerate the included synthetic history, then restart the process. The CSV has 30 active days per employee through 28 Dec 2026, 100 employees and five departments.

## First experiment

Read demo.py and compare the last scenario with approved_activity set to False. Keep the other inputs fixed. Run demo.py again to regenerate contracts/examples.json. Each scenario starts independently. The tests expect the original fixtures.

## Backend handoff

Copy ml/ and data/history.csv to the shared repository root. Install ml/requirements.txt and run the backend from that root. Read contracts/examples.json for five complete request and response pairs.

```python
from ml import analyze_activity, get_profile
# activity is a validated dictionary matching an example input
result = analyze_activity(activity)
baseline = get_profile(activity["user_id"])
```

Send a cumulative snapshot for the employee's local calendar day after each event. Count files, sensitive files, failed logins and MB once in the backend. Never add consecutive snapshots together. login_hour is the latest login hour in local time. timestamp is an ISO string with offset. Use a known user and matching department from history.csv. Handle ValueError as invalid input. Store and deduplicate event_id in the backend. The function is stateless.

Only the simulator or trusted backend should set approval after matching user, operation, scope and time to a verified approval. This module does not verify approvals. Device history also detects unfamiliar devices. Approval discounts volume points only, and is ignored with unknown devices, repeated failed logins, USB or permission violations.

## How to read the result

Each user's median is the midpoint of their historical daily values. The model looks at excess activity relative to those medians and deviation in login hour. Isolation Forest learns which combinations are uncommon across users. It contributes up to 25 points. Explicit rules add volume, device, time and policy points. The total is capped at 100. Explanations describe these contributions. Categories and recommendations are rule based. anomaly_detected means the combined score reached 30. Consider 60 for an investigation queue and 80 for urgent review.

Scores prioritise review. This is a synthetic demo with hand-selected weights, simple working hours and fixed profiles. It does not estimate breach probability, predict future actions or validate real-world accuracy. An observed download is not proof of data loss. No containment actions are executed.

## Next ECE experiment

Build a separate later period with ordinary variation, new authorised devices and approved work. Keep that period out of training. Compare model-only, rules-only and combined alerts at a fixed threshold. Report false alerts per 100 benign days and recall on labelled simulated incidents before tuning on a separate validation split.
