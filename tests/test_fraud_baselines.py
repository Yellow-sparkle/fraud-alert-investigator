import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from fraud_baselines import measure, rule_e, threshold_for_recall


def test_rule_e_needs_night_or_a_risky_category():
    rows = pd.DataFrame({
        "amount": [100.0, 100.0, 300.0, 300.0],
        "amount_to_average": [4.0, 4.0, 1.0, 1.0],
        "is_night": [1, 0, 0, 0],
        "category": ["home", "home", "misc_net", "home"],
    })
    assert list(rule_e(rows)) == [True, False, True, False]


def test_measure_counts_precision_and_recall():
    result = measure("x", [True, True, False, False], [1, 0, 1, 0])
    assert (result["flagged"], result["caught"], result["frauds"]) == (2, 1, 2)
    assert (result["precision_pct"], result["recall_pct"]) == (50.0, 50.0)


def test_threshold_catches_the_target_share_of_frauds():
    scores = [0.9, 0.8, 0.7, 0.6, 0.5, 0.4]
    labels = [1, 0, 1, 1, 0, 1]
    assert threshold_for_recall(scores, labels, 0.75) == 0.6
