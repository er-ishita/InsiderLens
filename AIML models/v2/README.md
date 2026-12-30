# InsiderLens V2 add-on

Place v2 beside demo.py in the existing ECE folder. From that folder with the virtual environment active run

    python -m v2.run
    python -m unittest -v

Requires V1 and its history.csv, NetworkX and XGBoost. Tested with CPU XGBoost 3.5.0. Run the first command again after changing history or model inputs and restart the backend. It overwrites only v2/results. No saved model is required before running it.

## Reading the experiment

The simulator creates 30 more days of synthetic snapshots for the same 100 employees. Days 1–18 train XGBoost, 19–24 select the threshold by validation F1 and 25–30 measure performance once. V1 uses its existing review threshold of 60. V1 history is frozen before all three periods. Scenario and label are excluded from model inputs. The task is to detect current simulated compromise or exposure. These results cannot establish real-world performance, generalisation to new users or prediction of future events.

Open results/test_predictions.csv and filter label=1 with v2_review=False to inspect misses. For false alarms use label=0 and v2_review=True. See metrics.json for counts, labelled.csv for input rows and examples.json for demo responses. These files are created locally. The included reference_metrics.json is from the original run.

## Backend

After generating results, use from v2.engine import analyze_activity in the adapter. Call it with the same dictionary as V1. Keep the original import for V1-only mode. The original score and explanations remain unchanged. Extend the response schema for the nested v2 object if necessary. Keep results/model.json and results/metrics.json together. The classifier score is uncalibrated. review is an independent flag. NetworkX lists other historical users of this device. The base history has one device per person, so this mostly illustrates unfamiliar device reuse. XGBoost native TreeSHAP contributions explain only its own margin. Positive values raise that margin and negative values lower it. The runner checks the reconstructed scores against model output for all five demo cases. V1's approval flag must still come from the trusted simulator or backend.
