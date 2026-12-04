"""Data-quality check: fixed checks only, no model.

Run it on a dataset before exploring it. It does not detect fraud.

Usage: python3 src/baseline_profile.py path/to/file.csv [--out reports]
"""

import argparse
import json
import re
from pathlib import Path

import pandas as pd

MISSING_TOKENS = {"", "na", "n/a", "nan", "null", "none", "-", "?"}
DATE_PATTERNS = {
    "YYYY-MM-DD": r"\d{4}-\d{2}-\d{2}([ T].*)?",
    "YYYY/MM/DD": r"\d{4}/\d{2}/\d{2}",
    "NN/NN/YYYY": r"\d{1,2}/\d{1,2}/\d{4}",
    "NN-NN-YYYY": r"\d{1,2}-\d{1,2}-\d{4}",
    "Mon D, YYYY": r"[A-Za-z]{3,9} \d{1,2},? \d{4}",
}
# Share of a column's values that must look like a type before it is treated as one.
TYPE_THRESHOLD = 0.8
# An ID-named column is only expected to be unique if it almost is already,
# so that repeating foreign keys (customer_id in orders) are not flagged.
ID_UNIQUE_THRESHOLD = 0.9
OUTLIER_IQR_MULTIPLE = 3


def load(path):
    """Read every cell as text so that the checks see the file as it is."""
    return pd.read_csv(path, dtype=str, keep_default_na=False)


def is_id_column(name):
    return bool(re.search(r"(^|[_ ])id$", name, re.IGNORECASE) or re.search(r"[a-z]I[Dd]$", name))


def is_code_column(name):
    """Numbers that label things, so their size means nothing."""
    return is_id_column(name) or bool(re.search(r"(^|_)(cc_num|zip|code)$", name, re.IGNORECASE))


def finding(check, column, count, total, severity, detail):
    return {
        "check": check,
        "column": column,
        "count": int(count),
        "percent": round(100 * count / total, 1) if total else 0.0,
        "severity": severity,
        "detail": detail,
    }


def examples(values, limit=3):
    return ", ".join(repr(str(v)[:40]) for v in list(dict.fromkeys(values))[:limit])


def date_format(value):
    for label, pattern in DATE_PATTERNS.items():
        if re.fullmatch(pattern, value):
            return label
    return None


def check_column(name, raw, total):
    results = []
    stripped = raw.str.strip()
    missing = stripped.str.lower().isin(MISSING_TOKENS)
    if missing.any():
        share = missing.mean()
        results.append(finding("missing_values", name, missing.sum(), total,
                               "high" if share >= 0.2 else "medium",
                               "Empty or placeholder values"))
    present = stripped[~missing]
    if present.empty:
        return results

    if total > 1 and present.nunique() == 1 and not missing.any():
        results.append(finding("constant_column", name, total, total, "low",
                               f"Only one value: {examples(present)}"))

    if is_id_column(name):
        repeated = present[present.duplicated(keep=False)]
        if not repeated.empty and present.nunique() / len(present) >= ID_UNIQUE_THRESHOLD:
            results.append(finding("duplicate_ids", name, present.duplicated().sum(), total, "high",
                                   f"Repeated IDs: {examples(repeated)}"))

    formats = present.map(date_format)
    if formats.notna().mean() >= TYPE_THRESHOLD:
        used = sorted(formats.dropna().unique())
        if len(used) > 1:
            minority = formats.notna() & (formats != formats.mode().iloc[0])
            results.append(finding("mixed_date_formats", name, minority.sum(), total, "high",
                                   f"Formats found: {', '.join(used)}"))
        if formats.isna().any():
            bad = present[formats.isna()]
            results.append(finding("invalid_dates", name, len(bad), total, "high",
                                   f"Not a date: {examples(bad)}"))
        return results

    numbers = pd.to_numeric(present, errors="coerce")
    if numbers.notna().mean() >= TYPE_THRESHOLD:
        if numbers.isna().any():
            bad = present[numbers.isna()]
            results.append(finding("non_numeric_values", name, len(bad), total, "high",
                                   f"Text in a numeric column: {examples(bad)}"))
        if is_code_column(name):
            return results
        valid = numbers.dropna()
        negative = valid[valid < 0]
        if not negative.empty and len(negative) / len(valid) < 0.5:
            results.append(finding("negative_values", name, len(negative), total, "medium",
                                   f"Negative values: {examples(negative)}"))
        q1, q3 = valid.quantile([0.25, 0.75])
        spread = q3 - q1
        if spread > 0:
            low = q1 - OUTLIER_IQR_MULTIPLE * spread
            high = q3 + OUTLIER_IQR_MULTIPLE * spread
            outliers = valid[(valid < low) | (valid > high)]
            if not outliers.empty:
                results.append(finding("outliers", name, len(outliers), total, "medium",
                                       f"Outside {low:g} to {high:g}: {examples(outliers)}"))
        return results

    # Text column: values that differ only by case or spacing.
    variants = pd.DataFrame({"raw": raw[~missing]})
    variants["key"] = variants["raw"].str.split().str.join(" ").str.lower()
    spellings = variants.groupby("key")["raw"].nunique()
    clashing = spellings[spellings > 1].index
    if len(clashing):
        affected = variants[variants["key"].isin(clashing)]
        usual = affected.groupby("key")["raw"].transform(lambda s: s.mode().iloc[0])
        odd = affected[affected["raw"] != usual]
        results.append(finding("inconsistent_spelling", name, len(odd), total, "medium",
                               f"Variants by case or spacing: {examples(odd['raw'])}"))
    return results


def profile(frame):
    total = len(frame)
    findings = []
    duplicates = frame.apply(lambda col: col.str.strip()).duplicated().sum()
    if duplicates:
        findings.append(finding("duplicate_rows", None, duplicates, total, "high",
                                "Rows identical to an earlier row"))
    for name in frame.columns:
        findings.extend(check_column(name, frame[name], total))
    order = {"high": 0, "medium": 1, "low": 2}
    findings.sort(key=lambda f: order[f["severity"]])
    return {"rows": total, "columns": len(frame.columns), "findings": findings}


def cell(text):
    """Keep file content from breaking the Markdown table."""
    return " ".join(str(text).split()).replace("|", "\\|")


def to_markdown(result, source):
    lines = [
        f"# Baseline profile: {cell(source)}",
        "",
        f"{result['rows']} rows, {result['columns']} columns, {len(result['findings'])} findings.",
        "",
    ]
    if result["findings"]:
        lines += ["| Severity | Check | Column | Count | % of rows | Detail |",
                  "|---|---|---|---|---|---|"]
        for f in result["findings"]:
            lines.append(f"| {f['severity']} | {f['check']} | {cell(f['column'] or '(whole row)')} "
                         f"| {f['count']} | {f['percent']} | {cell(f['detail'])} |")
    else:
        lines.append("No problems found by the fixed checks.")
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description="Baseline data-quality profile of a CSV file.")
    parser.add_argument("csv", type=Path)
    parser.add_argument("--out", type=Path, default=Path("reports"))
    args = parser.parse_args()

    result = profile(load(args.csv))
    args.out.mkdir(parents=True, exist_ok=True)
    base = args.out / f"{args.csv.stem}.baseline"
    report = to_markdown(result, args.csv.name)
    base.with_name(base.name + ".md").write_text(report, encoding="utf-8")
    base.with_name(base.name + ".json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(report)


if __name__ == "__main__":
    main()
