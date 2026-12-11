"""Grade every saved run again with the current checks and judge, without running the agent.

Use it after changing a check, the judge or cases.json. Runs of cases that are no longer in
cases.json are dropped from results.json (their files stay on disk).

Usage:
  .venv/bin/python evals/regrade.py              # code checks and the judge again
  .venv/bin/python evals/regrade.py --no-judge   # code checks only; R6 is kept as it was
"""

import argparse
import json
import sys
from pathlib import Path

import duckdb

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from run_evals import DATABASE, RUNS, grade_saved  # noqa: E402


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--no-judge", action="store_true")
    arguments = parser.parse_args()

    cases = {c["id"]: c for c in json.loads((HERE / "cases.json").read_text())["cases"]}
    saved = json.loads((RUNS / "results.json").read_text())
    regraded = []
    with duckdb.connect(str(DATABASE), read_only=True) as connection:
        for run in saved:
            case = cases.get(run["case"])
            if case is None:
                print(f"drop {run['model']} {run['case']} (not in cases.json)")
                continue
            record = grade_saved(run["model"], case, connection, judge=not arguments.no_judge,
                                 previous_r6=run["checks"].get("R6"))
            if arguments.no_judge:
                record["judge_cost_usd"] = run.get("judge_cost_usd", 0.0)
            changed = "" if record["passed"] == run["passed"] else f"  (was {run['passed']})"
            print(f"{run['model']:7} {run['case']:36} score {record['score']:5} passed {record['passed']}{changed}")
            regraded.append(record)
    (RUNS / "results.json").write_text(json.dumps(regraded, indent=2))


if __name__ == "__main__":
    main()
