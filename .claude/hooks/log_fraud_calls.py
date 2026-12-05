"""PostToolUse hook: keep an audit log of fraud tool calls. Never blocks."""

import json
import sys
from datetime import datetime
from pathlib import Path

LOG = Path(__file__).resolve().parents[2] / "reports" / "audit.log"


def main():
    call = json.load(sys.stdin)
    line = "\t".join([
        datetime.now().isoformat(timespec="seconds"),
        call.get("session_id", "")[:8],
        call.get("agent_type", "main"),
        call.get("tool_name", ""),
        call.get("tool_input", {}).get("transaction_id", ""),
    ])
    LOG.parent.mkdir(exist_ok=True)
    with LOG.open("a") as log:
        log.write(line + "\n")


if __name__ == "__main__":
    main()
