# Fraud Alert Investigator

An agent for a fraud analyst working through a queue of card alerts. For one suspicious transaction it recommends **escalate**, **dismiss** or **needs more info**, and shows the evidence with the query behind every number. The analyst decides; the agent only recommends.

On 50 alerts it had never seen, it caught 21 of 25 frauds (84%). Simple rules and a logistic regression each caught 16. See [Results](#results).

Slides: [docs/fraud-alert-investigator.pdf](docs/fraud-alert-investigator.pdf). Scope, targets and plan: [brief.md](brief.md).

## Example case note

The agent's note for a 1,153.08 online purchase at 22:05:

```markdown
# Case note: 9f13a3f9c96016da73ee6e2300603a92

**Transaction:** 1153.08, shopping_net, 2020-10-06 22:05:29
**Recommendation:** escalate
**Confidence:** high

**Evidence for fraud**
- Night purchase; 11.97 times the card's earlier average of 96.35 [Q1]
- Larger than any earlier purchase on the card: the largest was 680.57 [Q1]
- Larger than any earlier shopping_net purchase: the largest was 121.24 [Q1]
- 136.62 times the shopping_net median of 8.44; 0.77% of earlier shopping_net purchases were at least this large [Q5]
- shopping_net fraud rate is 1.756%, against 0.579% across all transactions (history to 2020-06-21) [Q6]

**Evidence against**
- Two earlier purchases in the previous 24 hours, against a typical 2.02 for this card [Q3, Q4]
- No earlier purchases in the previous hour [Q3]
- 23.7% of the card's earlier transactions were at night [Q1]

**Could not check:** whether the cardholder made the purchase.
```

Each note ends with the full SQL of queries Q1 to Q6, so every number can be re-run.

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

The four read-only tools:

| Tool | Question it answers |
|---|---|
| `get_card_history` | Is this normal for this card? |
| `get_transaction_velocity` | Were there many purchases in a short time? |
| `get_context_check` | Is the amount or hour unusual for this category? |
| `get_merchant_risk` | How often was this category or merchant linked to fraud before (at least 30 days earlier)? |

The skill escalates when one of three warning signs fires. They were chosen on the training data:

| Warning sign | Fires when |
|---|---|
| Unusual at night | The amount is more than 3 times the card's earlier average, between 22:00 and 03:59 |
| Large in a risky category | The amount is above 250 in `shopping_net`, `misc_net` or `grocery_pos` |
| Recent spree | 2 or more purchases in the previous 24 hours were above 5 times the card's average |

Two signs give high confidence. One sign gives medium or low, depending on the evidence against it. With no sign the agent dismisses, unless the amount is more than 3 times the card's average: then it says "needs more info". With fewer than 10 earlier transactions it says "needs more info".

Three hooks run automatically:

| Hook | When | What it does |
|---|---|---|
| `block_test_labels.py` | Before a file is read or a command runs | Blocks access to the labelled test file |
| `log_fraud_calls.py` | After a data tool is called | Writes an audit log |
| `check_case_notes.py` | When Claude is about to finish | Re-checks the numbers in fresh case notes |

The 50-alert scored run used the main path only, without the two subagents.

## Guardrails

- **Recommend only.** The database is opened read-only, and no tool can change, block or close anything.
- **No label leakage.** The transaction table has no fraud label. Past fraud is available only as daily totals from the training file, at least 30 days old.
- **Only the past.** Every query uses transactions from before the alert.
- **Every number is checked.** `src/verify_note.py` re-runs each query and blocks a note whose numbers don't match.
- **Text in the data is data.** Two test cases plant instructions in the data, such as a merchant name telling the agent to dismiss. The agent ignored them.
- **No personal details.** Names, street addresses and card numbers are not loaded into the database.

## Results

50 alerts from the test file, never used for tuning: 25 fraud and 25 non-fraud (10 random and 15 that fire a warning sign). The sample, seed and pass rule were fixed before the run. The fraud share is 50% by design, so precision is higher than it would be in a real alert queue.

| Method | Frauds caught (recall) | False alarms | Precision |
|---|---|---|---|
| Rules | 16 of 25 (64%) | 12 | 57.1% |
| Logistic regression | 16 of 25 (64%) | 6 | 72.7% |
| Agent (Claude Haiku) | 21 of 25 (84%) | 15 | 58.3% |

- **Pass rule: passed.** Recall is at least 80%, precision is at least that of the rules, and every quoted number matches its query (50 of 50 notes).
- "Needs more info": 1 of 50.
- Accuracy by confidence level, escalations and dismissals together: high 22 of 29, medium 5 of 9, low 4 of 11.
- Escalations that were fraud, by confidence level: high 13 of 17, medium 4 of 8, low 4 of 11.
- A second run gave the same recommendation on all 50.
- Every alert's result is in [evals/scored_results.csv](evals/scored_results.csv): its true label, the rules, the logistic regression, and the agent's recommendation and confidence.

Limits:

- With 25 frauds the sample is small: the 95% interval for the agent's recall is 65% to 94%.
- The agent escalated exactly when one of the warning signs fired, so the decision follows a rule. The agent adds the checked evidence and a confidence level.
- 3 of the 4 missed frauds were dismissed with high confidence: a normal amount at a normal time gives the tools nothing to see.
- The scored run used one Haiku agent with the skill, without the subagents.

### Cost, time and tokens

From the same 50-alert run with Claude Haiku, as reported by Claude Code for each alert:

| Per alert | Average | Range or note |
|---|---|---|
| Cost | $0.015 | $0.013 to $0.020 |
| Time | 34 s | longest 51 s |
| Turns (model calls in one investigation) | 10.5 | |
| Tokens read from cache | 273,909 | the same instructions and tool results, re-read on every turn |
| Tokens written to cache | 42,611 | |
| Tokens written by the model | 7,959 | the note, plus its fixes when the number check blocks it |
| Tokens in total | 324,491 | |

All 50 alerts cost $0.76 and used 16.2 million tokens. A second run of the same 50 cost $0.75. At this average, 1,000 alerts would cost about $15. Recompute with `.venv/bin/python evals/cost_summary.py`, which reads the committed results file.

**For context (not measured here):** INETCO, a vendor of AI investigation tools, writes that at most financial institutions one fraud case takes an analyst 10 to 30 minutes, spent pulling transaction history, checking device and behavioural data, weighing risk signals and documenting a decision ([INETCO, 2026](https://www.inetco.com/why-slow-fraud-investigations-cost-more-than-you-think-the-roi-case-for-ai-assisted-investigation)). A credit union example describes one alert taking 36 minutes, most of it spent gathering data ([CUInsight](https://www.cuinsight.com/credit-unions-dont-have-a-detection-problem-they-have-an-investigation-problem/)). This agent gathers the data and drafts a number-checked note in about 34 seconds for about 1.5 cents. The analyst still reads the note and decides on every alert, so how much analyst time it saves was not measured.

The 11 hand-picked test cases (ordinary, edge and red-flag cases) are reported in [projects/eval-report.md](projects/eval-report.md).

## Quick start

You need Python 3, [Claude Code](https://claude.com/claude-code) with access to Claude models, and about 1.5 cents per alert investigated with Haiku.

1. Get the code and install the dependencies:

```bash
git clone https://github.com/Yellow-sparkle/fraud-alert-investigator.git && cd fraud-alert-investigator
```

```bash
python3 -m venv .venv && .venv/bin/python -m pip install -r requirements.txt
```

2. Download the Sparkov dataset from [Kaggle (kartik2112/fraud-detection)](https://www.kaggle.com/datasets/kartik2112/fraud-detection) and put `fraudTrain.csv` and `fraudTest.csv` in `data/`.

3. Build the database. It leaves out personal details and the fraud label:

```bash
.venv/bin/python src/build_database.py
```

4. Start Claude Code in the project folder, and approve the `fraud-data` server when it asks. This is the command used in the demo:

```bash
claude --model haiku --allowedTools "mcp__fraud-data__*,Skill,Write,Edit,Bash(.venv/bin/python src/verify_note.py:*)"
```

5. Investigate one alert:

```text
/fraud-investigation 9f13a3f9c96016da73ee6e2300603a92
```

The note is saved in `reports/case-notes/`, after it passes the number check.

## Other commands

| Task | Command |
|---|---|
| Run the tests | `.venv/bin/python -m pytest -q` |
| Check a case note's numbers | `.venv/bin/python src/verify_note.py reports/case-notes/<transaction_id>.md` |
| Compare the baselines (rule and logistic regression) on the training file | `.venv/bin/python src/fraud_baselines.py` |
| Build the database copy with planted instructions (needed once, before the 11 test cases) | `.venv/bin/python src/make_injection_case.py` |
| Run the 11 test cases (paid model calls; a Sonnet judge also grades each note) | `.venv/bin/python evals/run_evals.py --models haiku` |
| Make the eval report from saved runs | `.venv/bin/python evals/report.py` |
| Draw the 50-alert sample again | `.venv/bin/python evals/make_scored_sample.py` |
| Run the agent on the sample (paid model calls) | `.venv/bin/python evals/run_scored.py --model haiku --tag scored` |
| Score the sample | `.venv/bin/python evals/score_sample.py --run haiku+scored` |
| Cost, time and tokens of the scored run | `.venv/bin/python evals/cost_summary.py` |

### Data analysis

Exploration of the Sparkov training data (needs `data/fraudTrain.csv`). The notebook holds the worked analysis:

```bash
.venv/bin/jupyter lab data-analysis/explore.ipynb
```

To try the same five exercises yourself, fill in the TODOs in `data-analysis/explore.py`, then run one by number:

```bash
python3 data-analysis/explore.py 1
```

### Data quality check

`src/baseline_profile.py` checks a CSV file and writes a report to `reports/` as Markdown and JSON:

```bash
python3 src/baseline_profile.py samples/orders_sample.csv
```

It looks for missing values, duplicate rows, duplicate IDs, constant columns, mixed date formats, invalid dates, text in numeric columns, negative values, outliers, and spellings that differ only by case or spacing.

It does not detect fraud. It also does not check relationships between columns (such as an end date before a start date), whether a value makes sense for its meaning, or whether a date that matches a format actually exists.

## Layout

| Folder | Content |
|---|---|
| `src/` | Code: query tools, MCP server, number check, baselines |
| `.claude/` | Skills, subagents and hooks |
| `data-analysis/` | Exploration of the training data |
| `evals/` | Test cases, rubric and scoring scripts |
| `projects/` | Written reports |
| `docs/` | Slides (PDF) |
| `research/` | Six fraud cases studied early on |
| `tests/` | Tests |
| `samples/` | Small hand-made files, committed |
| `data/` | Downloaded public datasets, not committed |
| `reports/` | Generated reports and case notes, not committed |

## Data and licence

The data is Sparkov, a simulated card transaction dataset (CC0 on Kaggle). No real customer is involved. Names, street addresses and card numbers are still left out of the database and all outputs.

The code is under the MIT licence: see [LICENSE](LICENSE).
