from pathlib import Path
from functools import lru_cache
import json
import networkx as nx
import xgboost as xgb
import numpy as np
from ml.engine import train, features
from ml import analyze_activity as baseline

OUT = Path(__file__).parent / "results"
NAMES = [
    "file_excess",
    "download_excess",
    "sensitive_excess",
    "failed_logins",
    "hour_gap",
    "new_device",
    "off_hours",
    "permission_violation",
    "usb_connected",
    "approved_activity",
    "other_device_users",
    "isolation_score",
]


@lru_cache(None)
def history_graph():
    g = nx.Graph()
    for uid, p in train()[0].items():
        for device in p["devices"]:
            g.add_edge(uid, device)
    return g


def peers(a):
    g = history_graph()
    d = a["device_id"]
    return sorted(set(g.neighbors(d)) - {a["user_id"]}) if d in g else []


def matrix(events):
    profiles, forest = train()
    x = [features(a, profiles[a["user_id"]]) for a in events]
    scores = -forest.score_samples(x)
    return np.array(
        [
            f
            + [
                int(
                    a["new_device"]
                    or a["device_id"] not in profiles[a["user_id"]]["devices"]
                ),
                *[int(a[k]) for k in NAMES[6:10]],
                len(peers(a)),
                s,
            ]
            for a, f, s in zip(events, x, scores)
        ],
        dtype=float,
    )


@lru_cache(None)
def load():
    model = xgb.XGBClassifier(n_jobs=2)
    model.load_model(OUT / "model.json")
    return model, json.loads((OUT / "metrics.json").read_text())["cutoff"]


def analyze_activity(activity):
    result = baseline(activity)
    model, cut = load()
    x = matrix([activity])
    value = float(model.predict_proba(x)[0, 1])
    shap = model.get_booster().predict(xgb.DMatrix(x), pred_contribs=True)[0]
    result["v2"] = {
        "review": value >= cut,
        "classifier_score": value,
        "threshold": cut,
        "historical_device_peers": peers(activity),
        "base_log_odds": float(shap[-1]),
        "shap_log_odds": dict(zip(NAMES, map(float, shap[:-1]))),
    }
    return result
