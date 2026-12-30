"""Run python test_v2.py from the project root after python -m v2.run."""

import csv
import json
import unittest
from collections import Counter
import numpy as np
import xgboost as xgb
from demo import cases
from ml import analyze_activity as v1
from v2.engine import OUT, NAMES, matrix, load, analyze_activity


def read_csv(name):
    with (OUT / name).open(newline="") as f:
        return list(csv.DictReader(f))


def parse(row):
    a = dict(row)
    for k in (
        "new_device",
        "off_hours",
        "approved_activity",
        "usb_connected",
        "permission_violation",
    ):
        a[k] = {"True": True, "False": False}[a[k]]
    for k in ("login_hour", "files_accessed", "failed_logins", "sensitive_files"):
        a[k] = int(a[k])
    a["download_mb"] = float(a["download_mb"])
    return a


class V2Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = read_csv("labelled.csv")
        cls.test = [parse(r) for r in cls.rows if r["split"] == "test"]
        model, cls.cut = load()
        x = matrix(cls.test)
        cls.scores = model.predict_proba(x)[:, 1]
        cls.flags = cls.scores >= cls.cut
        cls.shap = model.get_booster().predict(xgb.DMatrix(x), pred_contribs=True)

    def test_dates(self):
        groups = [
            [r["timestamp"] for r in self.rows if r["split"] == s]
            for s in ("train", "validation", "test")
        ]
        self.assertEqual(list(map(len, groups)), [1800, 600, 600])
        self.assertLess(max(groups[0]), min(groups[1]))
        self.assertLess(max(groups[1]), min(groups[2]))
        self.assertEqual(len(set(r["event_id"] for r in self.rows)), len(self.rows))

    def test_saved_predictions(self):
        saved = read_csv("test_predictions.csv")
        self.assertEqual(
            [r["event_id"] for r in self.test], [r["event_id"] for r in saved]
        )
        np.testing.assert_allclose(
            self.scores, [float(r["v2_score"]) for r in saved], atol=1e-6
        )
        np.testing.assert_array_equal(
            self.flags, [r["v2_review"] == "True" for r in saved]
        )

    def test_shap(self):
        self.assertEqual(self.shap.shape, (600, len(NAMES) + 1))
        np.testing.assert_allclose(
            1 / (1 + np.exp(-self.shap.sum(axis=1))), self.scores, atol=1e-5
        )

    def test_backend(self):
        for name, a in cases.items():
            result = analyze_activity(a)
            json.dumps(result, allow_nan=False)
            extra = result.pop("v2")
            self.assertEqual(result, v1(a))
            self.assertEqual(extra["review"], extra["classifier_score"] >= self.cut)
            self.assertEqual(
                extra["review"], name in ("Failed logins", "Bulk download")
            )

    def test_counts(self):
        counts = Counter()
        by_kind = Counter()
        for r, flag in zip(self.test, self.flags):
            key = ("t" if bool(int(r["label"])) == flag else "f") + (
                "p" if flag else "n"
            )
            counts[key] += 1
            by_kind[r["scenario"], key] += 1
        metrics = json.loads((OUT / "metrics.json").read_text())["v2"]
        for k in ("tn", "fp", "fn", "tp"):
            self.assertEqual(counts[k], metrics[k])
        if __name__ == "__main__":
            print("Scenario           TN  FP  FN  TP")
            for s in sorted({r["scenario"] for r in self.test}):
                print(
                    f"{s:17}", *(f"{by_kind[s,k]:3}" for k in ("tn", "fp", "fn", "tp"))
                )
            print("Mean absolute TreeSHAP contribution (log odds)")
            for value, name in sorted(
                zip(abs(self.shap[:, :-1]).mean(axis=0), NAMES), reverse=True
            ):
                print(f"{name:22} {value:.3f}")


if __name__ == "__main__":
    unittest.main(verbosity=2)
