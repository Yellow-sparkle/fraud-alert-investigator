"""The two fraud baselines: rule E and a logistic regression.

Both are scored on the newer part of the training file. The model learns only
from the older part, and its thresholds are chosen there too.
"""

import math
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import FunctionTransformer, OneHotEncoder, StandardScaler

from features import INPUTS, build_features

ROOT = Path(__file__).resolve().parents[1]
TRAIN_FILE = ROOT / "data" / "fraudTrain.csv"
REPORT = ROOT / "reports" / "baselines.csv"

# Rows before this date are for learning; rows from this date on are for scoring.
CUTOFF = "2020-03-01"
RISKY = ["shopping_net", "misc_net", "grocery_pos"]


def rule_e(rows):
    """True where rule E flags the transaction."""
    unusual_at_night = (rows["amount_to_average"] > 3) & (rows["is_night"] == 1)
    large_and_risky = (rows["amount"] > 250) & rows["category"].isin(RISKY)
    return unusual_at_night | large_and_risky


def make_model():
    """Prepare the columns, then fit a logistic regression."""
    # Amounts are very uneven (a few are huge), so take their logarithm first.
    uneven = make_pipeline(FunctionTransformer(np.log1p), StandardScaler())
    columns = ColumnTransformer([
        ("category", OneHotEncoder(handle_unknown="ignore"), ["category"]),
        ("uneven", uneven, ["amount", "amount_to_average", "count_prior_24h"]),
        ("night", "passthrough", ["is_night"]),
    ])
    return make_pipeline(columns, LogisticRegression(max_iter=1000))


def threshold_for_recall(scores, labels, target):
    """The highest score threshold that still catches the target share of frauds."""
    fraud_scores = np.sort(np.asarray(scores)[np.asarray(labels) == 1])[::-1]
    needed = math.ceil(target * len(fraud_scores))
    return fraud_scores[needed - 1]


def measure(name, flagged, labels):
    """Count what was flagged and caught, and turn it into precision and recall."""
    flagged = np.asarray(flagged, dtype=bool)
    labels = np.asarray(labels)
    caught = int(labels[flagged].sum())
    return {
        "method": name,
        "flagged": int(flagged.sum()),
        "caught": caught,
        "frauds": int(labels.sum()),
        "precision_pct": round(100 * caught / flagged.sum(), 2) if flagged.any() else 0.0,
        "recall_pct": round(100 * caught / labels.sum(), 2),
    }


def compare(rows, cutoff=CUTOFF):
    """Train on rows before the cutoff and score both baselines on the rest."""
    old = rows[rows["time"] < cutoff]
    new = rows[rows["time"] >= cutoff]

    model = make_model().fit(old[INPUTS], old["is_fraud"])
    old_scores = model.predict_proba(old[INPUTS])[:, 1]
    new_scores = model.predict_proba(new[INPUTS])[:, 1]

    # Threshold 1: flag the same share of transactions as rule E does.
    same_workload = np.quantile(old_scores, 1 - rule_e(old).mean())
    # Threshold 2: catch 80% of frauds, the project's recall target.
    target_recall = threshold_for_recall(old_scores, old["is_fraud"], 0.80)

    results = pd.DataFrame([
        measure("rule E", rule_e(new), new["is_fraud"]),
        measure("model, as many flags as rule E",
                new_scores >= same_workload, new["is_fraud"]),
        measure("model, aiming at 80% recall",
                new_scores >= target_recall, new["is_fraud"]),
    ])
    return old, new, results


def main():
    old, new, results = compare(build_features(TRAIN_FILE))
    for label, part in [("Learn from", old), ("Score on", new)]:
        print(f"{label}: {len(part):,} rows, {int(part['is_fraud'].sum()):,} frauds "
              f"({100 * part['is_fraud'].mean():.3f}%), "
              f"{part['time'].min()} to {part['time'].max()}")
    print()
    print(results.to_string(index=False))
    REPORT.parent.mkdir(exist_ok=True)
    results.to_csv(REPORT, index=False)
    print(f"\nSaved to {REPORT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
