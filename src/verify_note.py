"""Guardrail: block a case note unless every quoted number matches a re-run.

The script runs the four query tools again for the note's transaction. Each number
in an evidence line must be among the results of a query that line cites. SQL
written in the note is never executed.

It does not check wording: a real number attached to the wrong description, or a
claim made only in words ("no earlier purchases"), still passes.

Usage: .venv/bin/python src/verify_note.py reports/case-notes/<transaction_id>.md
"""

import re
import sys
from numbers import Number
from pathlib import Path

import duckdb

from card_history import MAX_RECENT, card_history
from context_check import context_check
from merchant_risk import merchant_risk
from velocity import transaction_velocity

DATABASE = Path(__file__).resolve().parents[1] / "data" / "sparkov.duckdb"
WORD_LIMIT = 150

# Numbers that are part of a signal's or window's definition, not query results.
DEFINITIONS = [
    r"22:00\s*(?:-|–|to|and)\s*03:59",
    r"(?:previous|last|past) 24 hours",
    r"(?:previous|last|past) 7 days",
    r"(?:above|more than|over) [35] times",
]

DATE_OR_TIME = r"\d{4}-\d{2}-\d{2}(?: \d{2}:\d{2}(?::\d{2})?)?|\d{2}:\d{2}(?::\d{2})?"


def rerun(connection, transaction_id):
    """Return the transaction under review and the fresh result behind each of Q1-Q6."""
    history = card_history(connection, transaction_id, MAX_RECENT)
    velocity = transaction_velocity(connection, transaction_id)
    context = context_check(connection, transaction_id)
    risk = merchant_risk(connection, transaction_id)
    return history["under_review"], {
        "Q1": history["earlier_summary"],
        "Q2": history["recent_earlier"],
        "Q3": velocity["windows"],
        "Q4": velocity["typical"],
        "Q5": context["category_context"],
        "Q6": risk["fraud_history"],
    }


def _values(result):
    """Every single value inside a result made of dictionaries and lists."""
    if isinstance(result, dict):
        result = list(result.values())
    if isinstance(result, list):
        return [value for item in result for value in _values(item)]
    return [result]


def unmatched(line, results):
    """The numbers, dates and times in a line that none of the results contain."""
    values = [value for result in results for value in _values(result)]
    numbers = [float(v) for v in values if isinstance(v, Number) and not isinstance(v, bool)]
    texts = [str(v) for v in values if isinstance(v, str)]

    line = re.sub(r"\[[^\]]*\]", " ", line)             # the [Q1] citations
    for pattern in DEFINITIONS:
        line = re.sub(pattern, " ", line, flags=re.IGNORECASE)
    missing = [found for found in re.findall(DATE_OR_TIME, line)
               if not any(found in text for text in texts)]
    line = re.sub(DATE_OR_TIME, " ", line)
    line = re.sub(r"(?<=\d),(?=\d{3})", "", line)       # 2,510 -> 2510
    missing += [found for found in re.findall(r"\d+(?:\.\d+)?", line)
                if not any(abs(float(found) - number) < 1e-9 for number in numbers)]
    return missing


def check_note(connection, text):
    """Return a list of problems. An empty list means the note may be shown."""
    title = re.search(r"^# Case note: (\S+)", text, re.MULTILINE)
    if not title:
        return ["The first heading must be '# Case note: <transaction_id>'."]
    try:
        under_review, results = rerun(connection, title.group(1))
    except ValueError as error:
        return [str(error)]

    body = text.split("\n## Queries")[0]
    problems = []
    for label, allowed in [("Recommendation", "escalate|dismiss|needs more info"),
                           ("Confidence", "low|medium|high")]:
        if not re.search(rf"^\*\*{label}:\*\* (?:{allowed})\s*$", body, re.MULTILINE):
            problems.append(f"{label} must be one of: {allowed.replace('|', ', ')}.")

    transaction = re.search(r"^\*\*Transaction:\*\*(.*)$", body, re.MULTILINE)
    if not transaction:
        problems.append("The Transaction line is missing.")
    else:
        for found in unmatched(transaction.group(1), [under_review]):
            problems.append(f"Transaction line: {found} does not match the transaction.")
        if under_review["category"] not in transaction.group(1):
            problems.append("Transaction line: the category is missing or wrong.")

    for heading in ["Evidence for fraud", "Evidence against"]:
        section = re.search(rf"^\*\*{heading}\*\*\n(.*?)(?=\n\*\*|\Z)", body,
                            re.MULTILINE | re.DOTALL)
        lines = [l for l in section.group(1).splitlines() if l.strip()] if section else []
        if not lines:
            problems.append(f"'{heading}' is missing or empty.")
        for line in lines:
            if "none found" in line.lower():
                continue
            cited = re.findall(r"Q\d+", " ".join(re.findall(r"\[[^\]]*\]", line)))
            if not cited or any(name not in results for name in cited):
                problems.append(f"No valid query cited: {line.strip()}")
                continue
            # The transaction's own amount and time may be repeated on any line.
            sources = [results[name] for name in cited] + [under_review]
            for found in unmatched(line, sources):
                problems.append(f"{found} is not in {', '.join(cited)}: {line.strip()}")

    # Lines outside the evidence lists must not slip numbers in without a query.
    could_not = re.search(r"^\*\*Could not check:\*\*(.*)$", body, re.MULTILINE)
    if could_not and re.search(r"\d", could_not.group(1)):
        problems.append("'Could not check' must not contain numbers.")
    return problems


def main(arguments):
    if len(arguments) != 1:
        print("Usage: verify_note.py <case note file>")
        return 2
    text = Path(arguments[0]).read_text()
    with duckdb.connect(str(DATABASE), read_only=True) as connection:
        problems = check_note(connection, text)
    words = len(text.split("\n## Queries")[0].split())
    if words > WORD_LIMIT:
        print(f"Warning: {words} words above 'Queries' (limit about {WORD_LIMIT}).")
    if problems:
        print("BLOCKED")
        for problem in problems:
            print(f"- {problem}")
        return 1
    print("PASSED: every quoted number was found in a re-run of its query.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
