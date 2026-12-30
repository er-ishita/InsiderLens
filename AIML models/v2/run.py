import random, csv, json
from datetime import date, timedelta
from sklearn.metrics import (
    confusion_matrix,
    precision_score,
    recall_score,
    f1_score,
    average_precision_score,
)
import xgboost as xgb
import numpy as np
from demo import cases
from ml import analyze_activity as baseline
from ml.engine import train
from .engine import OUT, matrix, load, analyze_activity


def generate():
    rng = random.Random(83)
    # Draw scenario first. Benign and incident scenarios intentionally overlap.
    for day in range(30):
        for uid, p in train()[0].items():
            kind = rng.choices(
                ["ordinary", "travel", "backup", "busy", "compromise", "exposure"],
                [80, 6, 4, 6, 2, 2],
            )[0]
            compromise = kind == "compromise"
            exposure = kind == "exposure"
            busy = kind in ("busy", "backup", "exposure")
            night = rng.random() < dict(
                travel=0.4, compromise=0.62, exposure=0.32, backup=0.3
            ).get(kind, 0.04)
            new = rng.random() < dict(travel=0.6, compromise=0.7, exposure=0.25).get(
                kind, 0.04
            )
            device = rng.choice(p["devices"])
            if new:
                device = rng.choice([f"DEV_{rng.randint(1,100):03}", "NEW_" + uid])
            hour = (
                rng.choice([0, 1, 5, 21, 23])
                if night
                else round(p["login_hour"] + rng.gauss(0, 1))
            )
            factor = rng.lognormvariate(
                {"busy": 1.3, "backup": 2.9, "exposure": 2.2}.get(kind, 0),
                0.7 if busy else 0.4,
            )
            files = max(1, round(factor * p["files_accessed"]))
            failed = (
                rng.randint(2, 7)
                if rng.random() < (0.65 if compromise else 0.046)
                else rng.choice([0, 0, 0, 1])
            )
            a = dict(
                event_id=f"{day}_{uid}",
                user_id=uid,
                department=p["department"],
                device_id=device,
                timestamp=f"{date(2026,12,29)+timedelta(days=day)}T23:59:00+05:30",
                activity_type="daily_summary",
                files_accessed=files,
                download_mb=round(
                    factor * p["download_mb"] * rng.lognormvariate(0, 0.55), 2
                ),
                sensitive_files=int(
                    files
                    * rng.uniform(0, 0.85 if exposure or kind == "backup" else 0.48)
                ),
                failed_logins=failed,
                login_hour=hour,
                new_device=new,
                off_hours=night,
                permission_violation=rng.random()
                < (0.34 if compromise or exposure else 0.025),
                usb_connected=rng.random() < (0.32 if exposure else 0.08),
                approved_activity=rng.random() < (0.92 if kind == "backup" else 0.04),
            )
            yield dict(
                **a,
                scenario=kind,
                label=int(compromise or exposure),
                split="train" if day < 18 else "validation" if day < 24 else "test",
            )


def report(y, p, s):
    tn, fp, fn, tp = map(int, confusion_matrix(y, p, labels=[0, 1]).ravel())
    return dict(
        tn=tn,
        fp=fp,
        fn=fn,
        tp=tp,
        precision=precision_score(y, p, zero_division=0),
        recall=recall_score(y, p),
        f1=f1_score(y, p),
        average_precision=average_precision_score(y, s),
    )


def main():
    OUT.mkdir(exist_ok=True)
    rows = list(generate())
    with (OUT / "labelled.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0])
        w.writeheader()
        w.writerows(rows)
    x = matrix(rows)
    y = np.array([r["label"] for r in rows])
    model = xgb.XGBClassifier(
        n_estimators=90, max_depth=3, learning_rate=0.09, n_jobs=2, random_state=42
    )
    model.fit(x[:1800], y[:1800])
    model.save_model(OUT / "model.json")
    val = model.predict_proba(x[1800:2400])[:, 1]
    cut = max(
        [i / 100 for i in range(1, 100)], key=lambda t: f1_score(y[1800:2400], val >= t)
    )
    test = rows[2400:]
    scores = model.predict_proba(x[2400:])[:, 1]
    old = np.array([baseline(a)["risk_score"] for a in test])
    metrics = dict(
        cutoff=cut,
        v1_at_60=report(y[2400:], old >= 60, old),
        v2=report(y[2400:], scores >= cut, scores),
    )
    print(json.dumps(metrics, indent=2))
    (OUT / "metrics.json").write_text(json.dumps(metrics, indent=2))
    load.cache_clear()
    with (OUT / "test_predictions.csv").open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(
            ["event_id", "scenario", "label", "v1_score", "v2_score", "v2_review"]
        )
        for a, v, s in zip(test, old, scores):
            w.writerow([a["event_id"], a["scenario"], a["label"], v, s, s >= cut])
    examples = {}
    for name, a in cases.items():
        result = analyze_activity(a)
        examples[name] = result
        b = result["v2"]
        assert np.isclose(
            1 / (1 + np.exp(-b["base_log_odds"] - sum(b["shap_log_odds"].values()))),
            b["classifier_score"],
            atol=1e-5,
        )
        print(name, "V1:", result["risk_score"], "V2 review:", b["review"])
    (OUT / "examples.json").write_text(json.dumps(examples, indent=2))


if __name__ == "__main__":
    main()
