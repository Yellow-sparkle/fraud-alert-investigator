"""Run the agent on the 50 scored alerts (evals/scored_alerts.json). No grading, no labels.

Usage: .venv/bin/python evals/run_scored.py --model haiku [--tag scored]
Saves answer JSON, note and transcript per alert in evals/runs/<model>+<tag>/scored/.
Runs already saved are skipped, so it can be stopped and started again.
"""
import argparse
import json
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from run_evals import NOTES, ROOT, RUNS, TRANSCRIPTS, run_agent, run_name  # noqa: E402

parser = argparse.ArgumentParser()
parser.add_argument("--model", required=True)
parser.add_argument("--tag", default="scored")
arguments = parser.parse_args()

name = run_name(arguments.model, None, arguments.tag)
folder = RUNS / name / "scored"
folder.mkdir(parents=True, exist_ok=True)
ids = json.loads((HERE / "scored_alerts.json").read_text())

total = 0.0
for number, transaction_id in enumerate(ids, 1):
    if (folder / f"{transaction_id}.json").exists():
        print(f"{number:>2}/50 skip {transaction_id} (already run)")
        continue
    note_path = NOTES / f"{transaction_id}.md"
    note_path.unlink(missing_ok=True)
    answer, wall = run_agent(name, {"transaction_id": transaction_id, "database": "main"})
    answer.setdefault("duration_ms", wall * 1000)
    (folder / f"{transaction_id}.json").write_text(json.dumps(answer, indent=2))
    if note_path.exists():
        (folder / f"{transaction_id}.md").write_text(note_path.read_text())
        note_path.unlink()
    transcript = TRANSCRIPTS / f"{answer.get('session_id', 'missing')}.jsonl"
    if transcript.exists():
        shutil.copyfile(transcript, folder / f"{transaction_id}.transcript.jsonl")
    total += answer.get("total_cost_usd") or 0.0
    print(f"{number:>2}/50 {transaction_id} ${answer.get('total_cost_usd') or 0:.3f} {wall:.0f} s "
          f"error={bool(answer.get('is_error'))} (running total ${total:.2f})", flush=True)
