---
name: run-project
description: Commands to set up, test and run this project. Use when installing dependencies, running tests, opening the notebook, building the DuckDB database, running the data check or an exercise.
---

# Run the project

Run from the project root.

| Task | Command |
|---|---|
| Create the environment (once) | `python3 -m venv .venv` |
| Install dependencies | `.venv/bin/python -m pip install -r requirements.txt` |
| Open the notebook | `.venv/bin/jupyter lab data-analysis/explore.ipynb` |
| All tests | `.venv/bin/python -m pytest -q` |
| One test | `.venv/bin/python -m pytest -q tests/test_baseline.py::test_sample_file_findings` |
| Build `data/sparkov.duckdb` | `.venv/bin/python src/build_database.py` |
| Compare the fraud baselines (rule E and logistic regression) | `.venv/bin/python src/fraud_baselines.py` |
| Check that a case note's numbers match a re-run | `.venv/bin/python src/verify_note.py reports/case-notes/<transaction_id>.md` |
| Data check on a CSV (writes to `reports/`; about 2 minutes on the training file) | `python3 src/baseline_profile.py samples/orders_sample.csv` |
| One exploration exercise (1-5) | `python3 data-analysis/explore.py 1` |
| Build the database copy with planted instructions (once, before the test cases) | `.venv/bin/python src/make_injection_case.py` |
| Run the 11 test cases (paid model calls) | `.venv/bin/python evals/run_evals.py --models haiku` |
| Make the eval report from saved runs | `.venv/bin/python evals/report.py` |
| Run the agent on the 50-alert sample (paid model calls) | `.venv/bin/python evals/run_scored.py --model haiku --tag scored` |
| Score the sample | `.venv/bin/python evals/score_sample.py --run haiku+scored` |

No linter or build step is configured.
