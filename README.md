# Fraud Alert Investigator

An agent that investigates a suspicious transaction and recommends a decision, with evidence, for a fraud analyst. See [capstone-brief.md](capstone-brief.md).

## Status

In progress: data checked and explored, two fraud baselines (a rule and a logistic regression) compared, four query tools served over MCP, and a first investigation skill. Subagents and evals are not built yet.

## Run

```bash
python3 -m venv .venv
```

```bash
.venv/bin/python -m pip install -r requirements.txt
```

```bash
python3 src/baseline_profile.py samples/orders_sample.csv
```

The report is written to `reports/` as Markdown and JSON.

## Exercises

Exploration of the Sparkov training data (needs `data/fraudTrain.csv`). Fill in the TODOs in `data-analysis/explore.py`, then run one by number:

```bash
python3 data-analysis/explore.py 1
```

Or work in the notebook, `data-analysis/explore.ipynb`:

```bash
.venv/bin/jupyter lab data-analysis/explore.ipynb
```

## Fraud baselines

Compares a fixed rule with a logistic regression on the newer part of the training file (needs `data/fraudTrain.csv`):

```bash
.venv/bin/python src/fraud_baselines.py
```

## Query tools (MCP)

Build the database once (needs both Sparkov CSV files in `data/`). It leaves out personal details. Transactions carry no fraud label; past labels are kept only as daily totals from the training file:

```bash
.venv/bin/python src/build_database.py
```

`.mcp.json` registers the `fraud-data` server for Claude Code. It has four tools, each returning the SQL behind its numbers: `get_card_history` (a card's earlier activity), `get_transaction_velocity` (how busy the card was shortly before, and how large those purchases were), `get_context_check` (the amount and hour compared with the category, and the distance from home) and `get_merchant_risk` (past fraud rates for the merchant and category, at least 30 days old).

In a Claude Code session in this folder, `/fraud-investigation <transaction_id>` writes a case note to `reports/case-notes/`.

## Check a case note

Re-runs the queries and blocks the note if a quoted number is not in the query it cites:

```bash
.venv/bin/python src/verify_note.py reports/case-notes/<transaction_id>.md
```

## Test

```bash
.venv/bin/python -m pytest -q
```

## What the data check covers

Missing values, duplicate rows, duplicate IDs, constant columns, mixed date formats, invalid dates, text in numeric columns, negative values, outliers, and spellings that differ only by case or spacing.

It does not detect fraud. It also does not check relationships between columns (such as an end date before a start date), whether a value makes sense for its meaning, or whether a date that matches a format actually exists.

## Layout

| Folder | Content |
|---|---|
| `src/` | Code |
| `tests/` | Tests |
| `samples/` | Small hand-made files, committed |
| `data/` | Downloaded public datasets, not committed |
| `reports/` | Generated reports, not committed |
