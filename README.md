# Fraud Alert Investigator

An agent that investigates a suspicious transaction and recommends a decision, with evidence, for a fraud analyst. See [capstone-brief.md](capstone-brief.md).

## Status

Built and tested: four read-only query tools served over MCP, the `fraud-investigation` skill, two subagents (investigator and skeptic), three hooks, a number check for every note, 11 hand-picked test cases, and a scored sample of 50 alerts. Not built: tracing in Opik and the Tableau dashboard.

## How it works

```mermaid
flowchart TD
    A["Fraud analyst: transaction ID"] --> M["Main agent + fraud-investigation skill"]
    M -. "optional" .-> I["Subagent: alert-investigator (Haiku)<br/>drafts the note"]
    I -.-> S["Subagent: alert-skeptic (Sonnet)<br/>looks for innocent explanations"]
    S -.-> M
    M <--> T["fraud-data MCP server<br/>4 read-only tools"]
    I <--> T
    S <--> T
    T <--> D[("DuckDB<br/>no label on transactions")]
    M --> V["Number check: verify_note.py"]
    V -- "blocked: fix" --> M
    V -- "passed" --> N["Case note: escalate, dismiss or needs more info"]
    N --> E["Analyst decides"]
```

Three hooks run automatically:

| Hook | When | What it does |
|---|---|---|
| `block_test_labels.py` | Before a file is read or a command runs | Blocks access to the labelled test file |
| `log_fraud_calls.py` | After a data tool is called | Writes an audit log |
| `check_case_notes.py` | When Claude is about to finish | Re-checks the numbers in fresh case notes |

The 50-alert scored run used the main path only, without the two subagents.

## Results

50 alerts from the test file, never used for tuning: 25 fraud and 25 non-fraud (10 random and 15 that fire a warning sign). The sample, seed and pass rule were fixed before the run. The fraud share is 50% by design, so precision is higher than it would be in a real alert queue.

| Method | Frauds caught (recall) | False alarms | Precision |
|---|---|---|---|
| Rules | 16 of 25 (64%) | 12 | 57.1% |
| Logistic regression | 16 of 25 (64%) | 6 | 72.7% |
| Agent (Claude Haiku) | 21 of 25 (84%) | 15 | 58.3% |

- **Pass rule: passed.** Recall is at least 80%, precision is at least that of the rules, and every quoted number matches its query (50 of 50 notes).
- "Needs more info": 1 of 50.
- Accuracy by confidence level: high 22 of 29, medium 5 of 9, low 4 of 11.
- A second run gave the same recommendation on all 50.
- Cost: $0.76 for the 50 alerts, about 1.5 cents and 34 seconds each.

Limits:

- With 25 frauds the sample is small: the 95% interval for the agent's recall is 65% to 94%.
- The agent escalated exactly when one of the skill's warning signs fired, so the decision follows a rule. The agent adds the checked evidence and a confidence level.
- 3 of the 4 missed frauds were dismissed with high confidence.
- The scored run used one Haiku agent with the skill, without the subagents.

To repeat the sample and the scoring (needs both CSV files; `run_scored.py` makes paid model calls):

```bash
.venv/bin/python evals/make_scored_sample.py
```

```bash
.venv/bin/python evals/run_scored.py --model haiku --tag scored
```

```bash
.venv/bin/python evals/score_sample.py --run haiku+scored
```

The 11 test cases are reported separately in [projects/eval-report.md](projects/eval-report.md).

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

## Data analysis

Exploration of the Sparkov training data (needs `data/fraudTrain.csv`). The notebook holds the worked analysis. To try the same five exercises yourself, fill in the TODOs in `data-analysis/explore.py`, then run one by number:

```bash
python3 data-analysis/explore.py 1
```

Open the notebook, `data-analysis/explore.ipynb`:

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
| `.claude/` | Skills, subagents and hooks |
| `data-analysis/` | Exploration of the training data |
| `evals/` | Test cases, rubric and scoring scripts |
| `projects/` | Written reports |
| `research/` | Six fraud cases studied early on |
| `tests/` | Tests |
| `samples/` | Small hand-made files, committed |
| `data/` | Downloaded public datasets, not committed |
| `reports/` | Generated reports, not committed |
