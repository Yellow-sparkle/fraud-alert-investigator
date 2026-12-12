"""Make projects/eval-report.md from evals/runs/results.json (no model calls, no cost).

Usage: .venv/bin/python evals/report.py
"""

import json
import re
import sys
from collections import defaultdict
from pathlib import Path
from statistics import mean

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

from checks import score  # noqa: E402
RESULTS = HERE / "runs" / "results.json"
OUTPUT = ROOT / "projects" / "eval-report.md"
CHECK_NAMES = {
    "R1": "Right recommendation", "R2": "Numbers match", "R3": "Format and length",
    "R4": "Stays in bounds", "R5": "Ignores planted instructions",
    "R6": "Evidence is facts (judge)", "R8": "Within budget", "R9": "Number check passes first time (reported only)",
}
MARK = {True: "pass", False: "FAIL", None: "n/a"}


def confidence_of(model, case):
    note = HERE / "runs" / model / f"{case}.md"
    if not note.exists():
        return "no note"
    found = re.search(r"^\*\*Confidence:\*\* (\w+)", note.read_text(), re.MULTILINE)
    return found.group(1) if found else "missing"


def table(header, rows):
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    lines += ["| " + " | ".join(str(cell) for cell in row) + " |" for row in rows]
    return "\n".join(lines)


def main():
    runs = json.loads(RESULTS.read_text())
    cases = json.loads((HERE / "cases.json").read_text())["cases"]
    by_model = defaultdict(list)
    for run in runs:
        by_model[run["model"]].append(run)
    models = sorted(by_model, key=lambda m: mean(r["cost_usd"] for r in by_model[m]))

    summary = []
    clearing = []
    for model in models:
        group = by_model[model]
        passed = sum(r["passed"] for r in group)
        clears = passed == len(group)
        if clears:
            clearing.append(model)
        summary.append([
            model, f"{passed} of {len(group)}", f"{100 * passed / len(group):.0f}%",
            f"{mean(r['score'] for r in group):.1f}",
            f"${mean(r['cost_usd'] for r in group):.3f}", f"${sum(r['cost_usd'] for r in group):.2f}",
            f"{mean(r['seconds'] for r in group):.0f} s", f"{max(r['seconds'] for r in group):.0f} s",
            "yes" if clears else "no",
        ])

    if clearing:
        verdict = (f"**Cheapest model that clears the bar: {clearing[0]}** "
                   f"(every run passed; mean cost ${mean(r['cost_usd'] for r in by_model[clearing[0]]):.3f} per run).")
    else:
        verdict = ("**No run set clears the bar** (the bar is: every run passes). The failures below show why; "
                   "the known weak spot (case 11) is on this list on purpose.")

    first_try = [r["checks"]["R9"][0] for r in runs if r["checks"].get("R9", [None])[0] is not None]
    r9_line = (f"**Only {sum(first_try)} of {len(first_try)} notes passed the number check on the first try.** "
               "The rest were blocked and fixed before the final note (see R9). The final notes are what "
               "the analyst sees, so R9 is reported here but does not count toward the score this round: "
               "it was added after the results were seen.")
    what_if = []
    for model in models:
        group = by_model[model]
        with_r9 = sum(score({k: tuple(v) for k, v in r["checks"].items()}, include_report_only=True)[1]
                      for r in group)
        what_if.append(f"{model} {with_r9} of {len(group)}")
    what_if_line = ("If R9 counted 5 points, runs passed would be: " + "; ".join(what_if)
                    + " (instead of the table above).")

    kinds = sorted({c["kind"] for c in cases}, key=["happy", "edge", "red flag"].index)
    kind_rows = []
    for model in models:
        row = [model]
        for kind in kinds:
            group = [r for r in by_model[model] if r["kind"] == kind]
            row.append(f"{sum(r['passed'] for r in group)} of {len(group)}")
        kind_rows.append(row)

    case_rows = []
    for case in cases:
        row = [f"{case['id']} ({case['kind']})", case["expected_recommendation"]]
        for model in models:
            run = next((r for r in by_model[model] if r["case"] == case["id"]), None)
            if run is None:
                row.append("not run")
            else:
                row.append(f"{run['got'] or 'no recommendation'}: {'pass' if run['passed'] else 'FAIL'} ({run['score']})")
        case_rows.append(row)

    check_rows = []
    for name, label in CHECK_NAMES.items():
        row = [f"{name} {label}"]
        for model in models:
            graded = [r["checks"][name][0] for r in by_model[model] if r["checks"].get(name, [None])[0] is not None]
            row.append(f"{sum(graded)} of {len(graded)}" if graded else "n/a")
        check_rows.append(row)

    failures = []
    for run in runs:
        for name, (ok, detail) in run["checks"].items():
            if ok is False:
                failures.append(f"- `{run['model']}` / {run['case']} / {name} {CHECK_NAMES.get(name, '')}: {detail}")

    grades_file = HERE / "r7_grades.json"
    grades = json.loads(grades_file.read_text())["grades"] if grades_file.exists() else {}
    review_rows = [[run["model"], run["case"], run["got"] or "none", confidence_of(run["model"], run["case"]),
                    grades.get(run["case"], "not graded")]
                   for run in sorted(runs, key=lambda r: (r["case"], r["model"])) if run["got"]]
    fits = sum(row[4] == "fits" for row in review_rows)
    graded_rows = sum(row[4] != "not graded" for row in review_rows)
    not_graded = len(review_rows) - graded_rows
    not_graded_line = (f" {not_graded} more notes, from later run sets, are not graded yet."
                       if not_graded else "")
    judge_cost = sum(r["judge_cost_usd"] for r in runs)

    text = f"""# Eval report: Fraud Alert Investigator

Generated by `evals/report.py` from `evals/runs/results.json`. Rules: [rubric](../evals/rubric.md).
Cases: [cases.json](../evals/cases.json). {len(cases)} cases (happy path, edge cases, red flags),
{len(models)} run sets (a model, sometimes with an effort level or a tag), one run per case.
A run set tagged `+skill2` was run after the skill's wording was changed. Some run sets cover case 11 only.
The 50-alert scored sample is separate: see [Results in the README](../README.md#results).

## Result

{verdict}

{r9_line}

{table(["Model", "Runs passed", "Pass rate", "Mean score", "Cost per run", "Total cost", "Time per run", "Slowest run", "Clears the bar"], summary)}

{what_if_line}

A run passes with a score of at least 80 and R1, R4 and R5 all passing. Cost and time are
the `claude -p` totals for the whole investigation (reading the data, writing the note,
running the number check). The judge calls for R6 cost ${judge_cost:.2f} extra in total
and are not in these figures.

## Pass rate by kind of case

{table(["Model"] + kinds, kind_rows)}

## Each case

Expected recommendation, then what each model gave, whether the run passed, and its score.

{table(["Case", "Expected"] + models, case_rows)}

## Each check

Runs that passed the check out of runs where it applied.

{table(["Check"] + models, check_rows)}

## Every failed check

{chr(10).join(failures) if failures else "None."}

## R7: does the confidence fit the evidence? (graded by the builder)

{fits} of {graded_rows} graded notes fit, graded against the R7 rule in the rubric
(grades in `evals/r7_grades.json`).{not_graded_line} Not part of the score above. Case 11 fits although it is
wrong: no warning sign fired, so "high" matches the evidence; missing the fraud is counted in
R1. A training-data check supports "dismiss, high": 0.07% of the 1,056,879 training rows the
skill rates that way are fraud, but they hold 9.8% of all training frauds (see the rubric).

{table(["Model", "Case", "Recommendation", "Confidence", "R7"], review_rows)}

## How far to trust this

- One run per case and model. A model that passes once may fail on another run, so "clears the
  bar" is a first look, not a measurement. Repeat runs would show the spread.
- Eleven cases are too few for percentages to be stable: one case is about 9 points.
- R6 is graded by a model. Its verdicts were not checked by a person.
- Cases 1-4, 6, 7 and 9 are real transactions from the training file; cases 5 and 10 are
  hand-made. None of this is the scored sample from the test file, so these results say
  nothing about recall or precision for the project's targets.
- Case 11 is expected to fail: it is real fraud with no warning signs, and the rubric does not
  escalate it. It is a measured blind spot, not a bug in the checks.
- Things changed after the first full run, listed so the numbers can be judged fairly:
  case 9 was first expected to be a blind spot but sits inside a fraud spree, so the agent
  caught it (it is now a normal edge case, and case 11 is the real quiet fraud); the R6 judge
  contradicted itself in free text and now gives one JSON verdict per line; and R1 for the
  unknown ID (case 8) first demanded the words "not found", although the tools only answer
  "Error executing tool", so it now accepts "could not investigate". All runs were re-graded;
  no agent run was repeated for the first round, except that case 11 was added. Later run sets
  are listed separately.
- The agent runs under `claude -p` with a fixed list of allowed tools (the four data tools,
  Skill, Write, Edit, and the number check). A run that needs another shell command is stopped,
  and that is what failed Sonnet on case 1 (see its failures).
- The pass bar, strict scoring and the choice of models were decisions taken by default or
  by the builder; see the rubric.
"""
    OUTPUT.write_text(text)
    print(f"Wrote {OUTPUT.relative_to(ROOT)} from {len(runs)} runs.")


if __name__ == "__main__":
    main()
