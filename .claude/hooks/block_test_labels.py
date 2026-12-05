"""PreToolUse hook: stop any attempt to read the labelled test file.

Exit code 2 blocks the tool call, and the message is shown to Claude.
"""

import json
import re
import sys
from pathlib import Path


def reason_to_block(tool, given):
    if tool == "Read":
        text = given.get("file_path", "")
    elif tool == "Grep":
        text = f"{given.get('path', '')} {given.get('glob', '')}"
        if Path(given.get("path") or ".").name == "data":
            return "searching the data folder would read the test labels"
    elif tool == "Bash":
        text = given.get("command", "")
        if re.search(r"\bdata/\S*[*?\[]", text):
            return "a wildcard in data/ could include the test file"
    else:
        return None
    if "fraudtest" in text.lower():
        return "fraudTest.csv holds the labels of the alerts to be scored"
    return None


def main():
    try:
        call = json.load(sys.stdin)
        reason = reason_to_block(call["tool_name"], call.get("tool_input", {}))
    except Exception:
        reason = "the hook could not read the request"  # when unsure, block
    if reason:
        print(f"Blocked: {reason}.", file=sys.stderr)
        sys.exit(2)


if __name__ == "__main__":
    main()
