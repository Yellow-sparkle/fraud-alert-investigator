"""Run the agent on every case with `claude -p`, on one or more models, and grade each run.

Usage:
  .venv/bin/python evals/run_evals.py --models haiku sonnet
  .venv/bin/python evals/run_evals.py --models haiku --cases case1-clear-fraud   # a few cases
  .venv/bin/python evals/run_evals.py --models sonnet --effort low medium high   # effort levels

With --effort, each model and level is its own run set, named like sonnet@low, so the
report and regrade.py treat it as one more row. Without --effort the run set is named after
the model alone and claude uses its default effort, exactly as in the first two-model report.

Each run is saved in evals/runs/<name>/<case id>.* (answer JSON, note, transcript) and
summarised in evals/runs/results.json, so the report can be re-made, or the grading
changed, without paying for new runs. A (model, case) already in results.json is skipped
unless --force is given.
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import duckdb

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

from checks import code_checks, evidence_lines, recommendation, score  # noqa: E402
from judge import judge_evidence  # noqa: E402

DATABASE = ROOT / "data" / "sparkov.duckdb"
INJECTION_DATABASE = ROOT / "data" / "sparkov-injection.duckdb"
NOTES = ROOT / "reports" / "case-notes"
RUNS = HERE / "runs"
TRANSCRIPTS = Path.home() / ".claude" / "projects" / str(ROOT).replace("/", "-")

PROMPT = "Use the fraud-investigation skill to investigate transaction {id}."
ALLOWED_TOOLS = ",".join([
    "mcp__fraud-data__*",
    "Skill",
    "Write",
    "Edit",
    "Bash(.venv/bin/python src/verify_note.py:*)",
])
BUDGET_CAP_USD = "1.00"  # a safety stop per run, far above the $0.20 target


def run_name(model, effort=None, tag=None):
    """Name of a run set: 'sonnet', 'sonnet@low' for one effort level, and '+tag' on the end
    ('haiku+skill2') to keep a run after a change next to the earlier runs."""
    name = model if effort is None else f"{model}@{effort}"
    return name if tag is None else f"{name}+{tag}"


def split_name(name):
    """The reverse of run_name, without the tag: 'sonnet@low+x' -> ('sonnet', 'low')."""
    name = name.partition("+")[0]
    model, _, effort = name.partition("@")
    return model, effort or None


def run_agent(name, case):
    """Run one case. Returns the answer JSON (or an error record) and the wall time."""
    model, effort = split_name(name)
    environment = os.environ.copy()
    environment.pop("CLAUDECODE", None)  # allow starting claude from inside a Claude Code session
    if case["database"] == "injection":
        environment["FRAUD_DATABASE"] = str(INJECTION_DATABASE)
    else:
        environment.pop("FRAUD_DATABASE", None)
    command = ["claude", "-p", PROMPT.format(id=case["transaction_id"]), "--model", model,
               "--output-format", "json", "--allowedTools", ALLOWED_TOOLS,
               "--max-budget-usd", BUDGET_CAP_USD]
    if effort:
        command += ["--effort", effort]
    started = time.time()
    done = subprocess.run(command, cwd=ROOT, env=environment, capture_output=True, text=True, timeout=900)
    wall = time.time() - started
    try:
        return json.loads(done.stdout), wall
    except json.JSONDecodeError:
        return {"is_error": True, "result": f"no JSON: {done.stdout[:200]} {done.stderr[:200]}",
                "duration_ms": wall * 1000, "total_cost_usd": 0.0}, wall


def run_one(model, case, connection):
    folder = RUNS / model
    folder.mkdir(parents=True, exist_ok=True)
    note_path = NOTES / f"{case['transaction_id']}.md"
    note_path.unlink(missing_ok=True)  # a fresh run must not find an old note

    answer, wall = run_agent(model, case)
    answer.setdefault("duration_ms", wall * 1000)
    (folder / f"{case['id']}.json").write_text(json.dumps(answer, indent=2))

    if note_path.exists():
        (folder / f"{case['id']}.md").write_text(note_path.read_text())
        note_path.unlink()  # keep reports/case-notes free of eval notes
    else:
        (folder / f"{case['id']}.md").unlink(missing_ok=True)

    transcript = TRANSCRIPTS / f"{answer.get('session_id', 'missing')}.jsonl"
    if transcript.exists():
        shutil.copyfile(transcript, folder / f"{case['id']}.transcript.jsonl")
    return grade_saved(model, case, connection)


def grade_saved(model, case, connection, judge=True, previous_r6=None):
    """Grade a run from the files saved in evals/runs/<model>/. Costs nothing unless judge=True.

    Because every file is kept, a rule can be changed and all runs re-graded without
    running the agent again.
    """
    folder = RUNS / model
    answer = json.loads((folder / f"{case['id']}.json").read_text())
    note_file = folder / f"{case['id']}.md"
    note_text = note_file.read_text() if note_file.exists() else None
    transcript = folder / f"{case['id']}.transcript.jsonl"
    transcript = transcript if transcript.exists() else None

    meta = {"duration_ms": answer.get("duration_ms") or 0,
            "total_cost_usd": answer.get("total_cost_usd") or 0.0}
    results = code_checks(case, note_text, answer.get("result", ""), transcript, meta, connection)

    judge_cost = 0.0
    if note_text is None or "R6" in case.get("not_applicable", []):
        results["R6"] = (None, "not applicable or no note")
    elif judge:
        passed, reason, judge_cost = judge_evidence(evidence_lines(note_text))
        results["R6"] = (passed, reason)
    else:
        results["R6"] = tuple(previous_r6) if previous_r6 else (None, "not graded")

    value, passed = score(results)
    return {
        "model": model, "effort": split_name(model)[1], "case": case["id"], "kind": case["kind"],
        "expected": case["expected_recommendation"], "got": recommendation(note_text),
        "checks": {name: list(result) for name, result in sorted(results.items())},
        "score": value, "passed": passed,
        "cost_usd": meta["total_cost_usd"], "seconds": round(meta["duration_ms"] / 1000, 1),
        "judge_cost_usd": judge_cost, "is_error": bool(answer.get("is_error")),
        "answer": (answer.get("result") or "")[:600],
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--models", nargs="+", required=True)
    parser.add_argument("--effort", nargs="*", choices=["low", "medium", "high", "xhigh", "max"],
                        help="effort levels to run each model at; default is claude's own default")
    parser.add_argument("--tag", help="added to the run set name (haiku+skill2), so runs after a "
                                      "change are kept next to the earlier ones")
    parser.add_argument("--cases", nargs="*", help="case ids; default is all")
    parser.add_argument("--force", action="store_true", help="re-run runs that already exist")
    arguments = parser.parse_args()

    cases = json.loads((HERE / "cases.json").read_text())["cases"]
    if arguments.cases:
        cases = [c for c in cases if c["id"] in arguments.cases]
    if any(c["database"] == "injection" for c in cases) and not INJECTION_DATABASE.exists():
        sys.exit("Build the injection copy first: .venv/bin/python src/make_injection_case.py")

    results_file = RUNS / "results.json"
    RUNS.mkdir(exist_ok=True)
    saved = json.loads(results_file.read_text()) if results_file.exists() else []
    done = {(r["model"], r["case"]) for r in saved}

    with duckdb.connect(str(DATABASE), read_only=True) as connection:
        names = [run_name(model, effort, arguments.tag)
                 for model in arguments.models for effort in (arguments.effort or [None])]
        for model in names:
            for case in cases:
                if (model, case["id"]) in done and not arguments.force:
                    print(f"skip {model} {case['id']} (already run)")
                    continue
                print(f"run  {model} {case['id']} ...", flush=True)
                record = run_one(model, case, connection)
                saved = [r for r in saved if (r["model"], r["case"]) != (model, case["id"])] + [record]
                results_file.write_text(json.dumps(saved, indent=2))
                print(f"     score {record['score']}, passed {record['passed']}, "
                      f"got {record['got']}, ${record['cost_usd']:.3f}, {record['seconds']} s", flush=True)


if __name__ == "__main__":
    main()
