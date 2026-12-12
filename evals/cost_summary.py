"""Cost, time and tokens per alert for the 50-alert scored run.

Reads the committed evals/scored_results.csv, so no data files or model calls are needed.
Usage: .venv/bin/python evals/cost_summary.py
"""
from pathlib import Path

import pandas as pd

RESULTS = Path(__file__).resolve().parent / "scored_results.csv"
TOKENS = ["input_tokens", "cache_write_tokens", "cache_read_tokens", "output_tokens"]

runs = pd.read_csv(RESULTS)
runs["total_tokens"] = runs[TOKENS].sum(axis=1)
n = len(runs)

print(f"Alerts: {n}")
print(f"Total cost: ${runs['cost_usd'].sum():.2f}")
print(f"Cost per alert: average ${runs['cost_usd'].mean():.3f}, "
      f"range ${runs['cost_usd'].min():.3f} to ${runs['cost_usd'].max():.3f}")
print(f"Time per alert: average {runs['seconds'].mean():.0f} s, longest {runs['seconds'].max():.0f} s")
print(f"Turns per alert: average {runs['turns'].mean():.1f}")
print("Tokens per alert (average):")
for column in TOKENS + ["total_tokens"]:
    print(f"  {column:<20}{runs[column].mean():>10,.0f}")
print(f"Tokens for all {n} alerts: {runs['total_tokens'].sum():,}")
print(f"At this average, 1,000 alerts would cost about ${1000 * runs['cost_usd'].mean():.0f}")
