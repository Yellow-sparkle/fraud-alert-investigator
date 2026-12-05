"""Builds data/sparkov.duckdb for the agent's query tools.

Personal details are never copied. The transaction table has no fraud label.
Past labels are kept only as daily totals per merchant and category, from the
training file, for the merchant risk tool.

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
       amt,
       -- Distance from the cardholder's home to the merchant. Only the distance is
       -- kept, so no home coordinates end up in the database.
       ROUND(2 * 6371 * asin(sqrt(
           pow(sin(radians(merch_lat - lat) / 2), 2)
           + cos(radians(lat)) * cos(radians(merch_lat))
             * pow(sin(radians(merch_long - "long") / 2), 2)
       )), 1)                                       AS distance_km
FROM read_csv_auto(?, union_by_name = true)
ORDER BY card_id, time
"""


# Totals only: no transaction ids and no card ids. The test file is never used here.
CREATE_HISTORY = """
CREATE TABLE label_history AS
SELECT CAST(trans_date_trans_time AS DATE)          AS day,
       regexp_replace(merchant, '^fraud_', '')      AS merchant,
       category,
       COUNT(*)                                     AS transactions,
       CAST(SUM(is_fraud) AS BIGINT)                AS frauds
FROM read_csv_auto(?, union_by_name = true)
GROUP BY ALL
ORDER BY day, merchant, category
"""


def build(sources=SOURCES, database=DATABASE, label_sources=None):
    """Build the database. Past labels come from the first source (the training file)."""
    label_sources = label_sources or sources[:1]
    partial = database.with_name(database.name + ".partial")
    partial.unlink(missing_ok=True)
    with duckdb.connect(str(partial)) as connection:
        connection.execute(CREATE, [[str(path) for path in sources]])
        connection.execute(CREATE_HISTORY, [[str(path) for path in label_sources]])
        rows = connection.execute("SELECT COUNT(*) FROM tx").fetchone()[0]
    partial.replace(database)
    return rows


if __name__ == "__main__":
    print(f"{build()} transactions written to {DATABASE.relative_to(ROOT)}")
