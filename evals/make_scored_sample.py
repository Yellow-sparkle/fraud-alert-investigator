"""Draws the scored sample: 50 alerts from the TEST file, fixed seed.
Run once: .venv/bin/python evals/make_scored_sample.py
Writes evals/scored_alerts.json (ids only, shuffled) and data/scored_sample_labels.csv (labels, never shown to the agent).
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

SEED = 20261212
ROOT = str(Path(__file__).resolve().parents[1]) + "/"
COLS = ["trans_num", "trans_date_trans_time", "cc_num", "category", "amt", "is_fraud"]

train = pd.read_csv(ROOT + "data/fraudTrain.csv", usecols=COLS)
test = pd.read_csv(ROOT + "data/fraudTest.csv", usecols=COLS)
test_ids = set(test.trans_num)
d = pd.concat([train, test], ignore_index=True)      # history comes from both files, like the database
d["t"] = pd.to_datetime(d.trans_date_trans_time)
d = d.sort_values(["cc_num", "t"]).reset_index(drop=True)
g = d.groupby("cc_num")
d["n_prior"] = g.cumcount()
d["avg_prior"] = g.amt.transform(lambda s: s.expanding().mean().shift())
d["ratio"] = d.amt / d.avg_prior
night = (d.t.dt.hour >= 22) | (d.t.dt.hour < 4)
d["s1"] = (d.ratio > 3) & night
d["s2"] = (d.amt > 250) & d.category.isin(["shopping_net", "misc_net", "grocery_pos"])
big = (d.amt > 5 * d.avg_prior).astype(float)
s3 = []
for _, idx in g.groups.items():
    rolled = pd.Series(big.loc[idx].values, index=d.loc[idx].t.values).rolling("24h").sum().values
    s3.extend(rolled - big.loc[idx].values)           # earlier purchases only
d["s3"] = np.array(s3) >= 2
d["n_sig"] = d.s1.astype(int) + d.s2.astype(int) + d.s3.astype(int)
d["group"] = np.select(
    [d.n_sig >= 2, d.s1 & (d.n_sig == 1), d.s2 & (d.n_sig == 1), d.s3 & (d.n_sig == 1)],
    ["2+ signals", "S1 only", "S2 only", "S3 only"], "no signal")

pool = d[d.trans_num.isin(test_ids) & (d.n_prior >= 10)]   # test rows the skill can judge
fraud = pool[pool.is_fraud == 1]
clean = pool[pool.is_fraud == 0]

picked = [fraud.sample(25, random_state=SEED).assign(draw="fraud")]
picked.append(clean.sample(10, random_state=SEED).assign(draw="random non-fraud"))
for grp, n in (("S1 only", 4), ("S2 only", 4), ("S3 only", 3), ("2+ signals", 4)):
    picked.append(clean[clean.group == grp].sample(n, random_state=SEED).assign(draw=f"flagged: {grp}"))
sample = pd.concat(picked).drop_duplicates("trans_num")
assert len(sample) == 50, len(sample)                      # a random draw could repeat a flagged row

sample = sample.sample(frac=1, random_state=SEED)          # shuffle so order gives nothing away
json.dump(sample.trans_num.tolist(), open(ROOT + "evals/scored_alerts.json", "w"), indent=1)
sample[["trans_num", "is_fraud", "draw", "group", "s1", "s2", "s3"]].to_csv(
    ROOT + "data/scored_sample_labels.csv", index=False)
print(sample.groupby(["draw", "is_fraud"]).size())
