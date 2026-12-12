"""Score rules (rule E), logistic regression and the agent on the 50 scored alerts.

Usage: .venv/bin/python evals/score_sample.py --run haiku+scored
Reads labels from data/scored_sample_labels.csv (kept away from the agent). "Needs more info"
counts as not flagged for precision and recall, and is reported as its own rate.
"""
import argparse
import json
import math
import re
import sys
import tempfile
from pathlib import Path

import duckdb
import pandas as pd

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(HERE))

from features import INPUTS, build_features  # noqa: E402
from fraud_baselines import make_model, rule_e  # noqa: E402
from verify_note import check_note  # noqa: E402

COLS = ["trans_num", "trans_date_trans_time", "cc_num", "category", "amt", "is_fraud"]


def wilson(x, n, z=1.96):
    """95% interval for x of n."""
    p = x / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return 100 * (centre - half), 100 * (centre + half)


def pct(x, n):
    return f"{x} of {n} = {100 * x / n:.1f}%" if n else "0 of 0"


parser = argparse.ArgumentParser()
parser.add_argument("--run", required=True)
arguments = parser.parse_args()
folder = HERE / "runs" / arguments.run / "scored"

labels = pd.read_csv(ROOT / "data" / "scored_sample_labels.csv").set_index("trans_num")

# Baselines: features on train+test together, so a test alert has its card's earlier history.
train = pd.read_csv(ROOT / "data" / "fraudTrain.csv", usecols=COLS)
test = pd.read_csv(ROOT / "data" / "fraudTest.csv", usecols=COLS)
with tempfile.TemporaryDirectory() as temp:
    both = Path(temp) / "both.csv"
    pd.concat([train, test]).to_csv(both, index=False)
    rows = build_features(both)
old = rows[rows["time"] < "2020-06-21"]  # the training period only
model = make_model().fit(old[INPUTS], old["is_fraud"])
old_scores = model.predict_proba(old[INPUTS])[:, 1]
threshold = pd.Series(old_scores).quantile(1 - rule_e(old).mean())  # same flag share as rule E
sample = rows[rows["transaction_id"].isin(labels.index)].set_index("transaction_id")
sample["rules"] = rule_e(sample)
sample["logreg"] = model.predict_proba(sample[INPUTS])[:, 1] >= threshold

# Agent: read each saved note.
connection = duckdb.connect(str(ROOT / "data" / "sparkov.duckdb"), read_only=True)
agent = {}
for transaction_id in labels.index:
    note_file = folder / f"{transaction_id}.md"
    text = note_file.read_text() if note_file.exists() else ""
    rec = re.search(r"^\*\*Recommendation:\*\* (escalate|dismiss|needs more info)\s*$", text, re.M)
    conf = re.search(r"^\*\*Confidence:\*\* (low|medium|high)\s*$", text, re.M)
    # Cost, time and tokens, as reported by `claude -p` for this alert's run.
    run_file = folder / f"{transaction_id}.json"
    run = json.loads(run_file.read_text()) if run_file.exists() else {}
    usage = run.get("usage", {})
    agent[transaction_id] = {
        "rec": rec.group(1) if rec else "no note",
        "conf": conf.group(1) if conf else None,
        "numbers_ok": bool(text) and not check_note(connection, text),
        "cost_usd": run.get("total_cost_usd"),
        "seconds": round(run["duration_ms"] / 1000, 1) if "duration_ms" in run else None,
        "turns": run.get("num_turns"),
        "input_tokens": usage.get("input_tokens"),
        "cache_write_tokens": usage.get("cache_creation_input_tokens"),
        "cache_read_tokens": usage.get("cache_read_input_tokens"),
        "output_tokens": usage.get("output_tokens"),
    }
USAGE_COLUMNS = ["cost_usd", "seconds", "turns", "input_tokens", "cache_write_tokens",
                 "cache_read_tokens", "output_tokens"]
for column in ["rec", "conf", "numbers_ok"] + USAGE_COLUMNS:
    sample["agent" if column == "rec" else column] = pd.Series({k: v[column] for k, v in agent.items()})
sample["is_fraud"] = labels["is_fraud"]
sample["draw"] = labels["draw"]
sample["agent_flag"] = sample["agent"] == "escalate"

frauds = int(sample["is_fraud"].sum())
n = len(sample)
print(f"Sample: {n} alerts, {frauds} fraud ({100 * frauds / n:.0f}% fraud share by design)")
print("Non-fraud: 10 random, 15 flagged (S1 4, S2 4, S3 4->3, 2+ 4); see draw column in the labels file\n")
print(f"{'method':<20}{'flagged':>8}{'caught':>8}   recall                      precision")
for name, flag in (("rules (rule E)", sample["rules"]), ("logistic regression", sample["logreg"]),
                   ("agent (escalate)", sample["agent_flag"])):
    flagged = int(flag.sum())
    caught = int((flag & (sample["is_fraud"] == 1)).sum())
    low, high = wilson(caught, frauds)
    print(f"{name:<20}{flagged:>8}{caught:>8}   {pct(caught, frauds)} (95% {low:.0f}-{high:.0f}%)   "
          f"{pct(caught, flagged)}")

print("\nAgent recommendations:")
print(pd.crosstab(sample["agent"], sample["is_fraud"].map({1: "fraud", 0: "non-fraud"})))
nmi = int((sample["agent"] == "needs more info").sum())
print(f"\nNeeds more info rate: {pct(nmi, n)}")
print(f"No note saved: {int((sample['agent'] == 'no note').sum())}")

print("\nAccuracy by confidence level (escalate = fraud, dismiss = non-fraud; needs more info left out):")
decided = sample[sample["agent"].isin(["escalate", "dismiss"])].copy()
decided["right"] = (decided["agent"] == "escalate") == (decided["is_fraud"] == 1)
for level in ("high", "medium", "low"):
    part = decided[decided["conf"] == level]
    print(f"  {level:<7}{pct(int(part['right'].sum()), len(part))}")

print("\nEscalations that were fraud, by confidence level:")
escalated = sample[sample["agent"] == "escalate"]
for level in ("high", "medium", "low"):
    part = escalated[escalated["conf"] == level]
    print(f"  {level:<7}{pct(int(part['is_fraud'].sum()), len(part))}")

print("\nEscalations among the non-fraud, by how the alert was drawn:")
clean = sample[sample["is_fraud"] == 0]
print(pd.crosstab(clean["draw"], clean["agent"]))
print("\nConfidence of the agent's escalations on non-fraud:",
      clean[clean["agent"] == "escalate"]["conf"].value_counts().to_dict())

print(f"\nNote passes the number check: {pct(int(sample['numbers_ok'].sum()), n)}")
quiet = sample[(sample["is_fraud"] == 1) & (sample["agent"] != "escalate")]
print(f"Frauds not escalated ({len(quiet)}): " + ", ".join(
    f"{i[:8]} {r.agent}/{r.conf}" for i, r in quiet.iterrows()))

out = sample.drop(columns=[]).reset_index()[["transaction_id", "draw", "is_fraud", "rules", "logreg",
                                             "agent", "conf", "numbers_ok"] + USAGE_COLUMNS]
out.to_csv(folder.parent / "scored_results.csv", index=False)
print(f"\nSaved {folder.parent / 'scored_results.csv'}")
