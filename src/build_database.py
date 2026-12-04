"""Builds data/sparkov.duckdb for the agent's query tools.

The fraud label and personal details are never copied into this database,
so no tool can return them.

Usage: .venv/bin/python src/build_database.py
"""

from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
SOURCES = [ROOT / "data" / "fraudTrain.csv", ROOT / "data" / "fraudTest.csv"]
DATABASE = ROOT / "data" / "sparkov.duckdb"

CREATE = """
CREATE TABLE tx AS
SELECT trans_num                                    AS transaction_id,
       CAST(trans_date_trans_time AS TIMESTAMP)     AS time,
       DENSE_RANK() OVER (ORDER BY cc_num)          AS card_id,
       regexp_replace(merchant, '^fraud_', '')      AS merchant,
       category,
       amt
FROM read_csv_auto(?, union_by_name = true)
ORDER BY card_id, time
"""


def build(sources=SOURCES, database=DATABASE):
    partial = database.with_name(database.name + ".partial")
    partial.unlink(missing_ok=True)
    with duckdb.connect(str(partial)) as connection:
        connection.execute(CREATE, [[str(path) for path in sources]])
        rows = connection.execute("SELECT COUNT(*) FROM tx").fetchone()[0]
    partial.replace(database)
    return rows


if __name__ == "__main__":
    print(f"{build()} transactions written to {DATABASE.relative_to(ROOT)}")
