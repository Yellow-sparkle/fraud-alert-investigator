"""Stop hook: don't let Claude finish while a fresh case note fails the number check.

It blocks once. If the note still fails after that, Claude may finish, and you get
a warning, so it can never loop forever.
"""

import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RECENT_SECONDS = 30 * 60  # only notes written or changed in the last 30 minutes


def failing_notes():
    failures = []
    for note in sorted((ROOT / "reports" / "case-notes").glob("*.md")):
        if time.time() - note.stat().st_mtime > RECENT_SECONDS:
            continue
        check = subprocess.run(
            [str(ROOT / ".venv" / "bin" / "python"), str(ROOT / "src" / "verify_note.py"), str(note)],
            capture_output=True, text=True,
        )
        if check.returncode != 0:
            failures.append(f"{note.name}:\n{check.stdout}{check.stderr}")
    return failures


def main():
    call = json.load(sys.stdin)
    failures = failing_notes()
    if not failures:
        return
    if call.get("stop_hook_active"):  # we already blocked once
        print(json.dumps({"systemMessage": "WARNING: a case note still fails the number check."}))
        return
    print("Fix these case notes using only tool results:\n" + "\n".join(failures), file=sys.stderr)
    sys.exit(2)


if __name__ == "__main__":
    main()
