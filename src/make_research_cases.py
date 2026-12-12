"""Builds six research case files from the training data (Demo 2).

4 fraud and 2 unusual-but-legitimate transactions, each on a different card,
each with only that card's earlier transactions. Uses a fixed random seed.

Usage: python3 src/make_research_cases.py
"""

import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "data-analysis"))

from common import load  # noqa: E402

SEED = 7
MIN_HISTORY = 100   # earlier transactions a case needs
RECENT = 15         # earlier transactions listed row by row
DAY = 86400


def add_history_columns(df):
    by_card = df.groupby("card_id")["amt"]
    df["prior_n"] = df.groupby("card_id").cumcount()
    df["prior_avg"] = (by_card.cumsum() - df["amt"]) / df["prior_n"].where(df["prior_n"] > 0)
    counts = pd.Series(0, index=df.index)
    for _, group in df.groupby("card_id"):
        times = group["unix_time"].to_numpy()
        start = times.searchsorted(times - DAY, side="left")
        counts.loc[group.index] = range(len(times)) - start
    df["prior_24h"] = counts
    return df


def choose(df):
    enough = df[df["prior_n"] >= MIN_HISTORY]
    chosen, cards, categories = [], set(), set()
    fraud = enough[enough["is_fraud"] == 1].sample(frac=1, random_state=SEED)
    for index, row in fraud.iterrows():
        if row.card_id not in cards and row.category not in categories:
            chosen.append((index, "fraud", "random fraud, new card and category"))
            cards.add(row.card_id)
            categories.add(row.category)
        if len(chosen) == 4:
            break
    legit = enough[(enough["is_fraud"] == 0) & ~enough["card_id"].isin(cards)]
    large = legit[legit["amt"] >= 5 * legit["prior_avg"]].sample(1, random_state=SEED)
    chosen.append((large.index[0], "legitimate", "random legitimate amount at least 5 times the card's earlier average"))
    busy = legit[(legit["prior_24h"] >= 10) & (legit["card_id"] != large["card_id"].iloc[0])].sample(1, random_state=SEED)
    chosen.append((busy.index[0], "legitimate", "random legitimate purchase after at least 10 others in 24 hours"))
    return chosen


def line(row):
    return f"| {row.time} | {row.category} | {row.merchant} | {row.amt:.2f} |"


def case_file(df, index, label, reason, number):
    row = df.loc[index]
    history = df[(df["card_id"] == row.card_id) & (df.index < index)]
    day = history[history["unix_time"] >= row.unix_time - DAY]
    night = history["time"].dt.hour.isin([22, 23, 0, 1, 2, 3])
    same = history[history["category"] == row.category]
    header = ["| Time | Category | Merchant | Amount |", "|---|---|---|---|"]
    text = [
        f"# Case {number}",
        "",
        f"Known outcome (research only): **{label}**. Chosen as: {reason}.",
        "",
        "## Transaction under review",
        "",
        *header,
        line(row),
        "",
        "## Earlier history of this card",
        "",
        f"- Earlier transactions: {len(history)}",
        f"- Average amount: {history.amt.mean():.2f}",
        f"- Median amount: {history.amt.median():.2f}",
        f"- Largest amount: {history.amt.max():.2f}",
        f"- This amount divided by the earlier average: {row.amt / history.amt.mean():.2f}",
        f"- Share made 22:00-03:59: {100 * night.mean():.1f}%",
        f"- Earlier purchases in this category: {len(same)}, largest {same.amt.max():.2f}",
        f"- Purchases in the previous 24 hours: {len(day)}, total {day.amt.sum():.2f}",
        "",
        f"## Last {RECENT} earlier transactions, oldest first",
        "",
        *header,
        *[line(r) for r in history.tail(RECENT).itertuples()],
    ]
    return "\n".join(text) + "\n"


def main():
    df = add_history_columns(load())
    out = ROOT / "research"
    out.mkdir(exist_ok=True)
    for number, (index, label, reason) in enumerate(choose(df), start=1):
        (out / f"case-{number}.md").write_text(case_file(df, index, label, reason, number), encoding="utf-8")


if __name__ == "__main__":
    main()
