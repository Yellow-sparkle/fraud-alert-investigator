import sys
from pathlib import Path

import pytest

duckdb = pytest.importorskip("duckdb")

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from build_database import build  # noqa: E402
from merchant_risk import merchant_risk  # noqa: E402

HEADER = ("trans_num,trans_date_trans_time,cc_num,merchant,category,amt,is_fraud,"
          "lat,long,merch_lat,merch_long\n")
# All made up. "now" is on 2020-03-31, so history stops at 2020-03-01.
TRAIN = """old1,2020-01-10 10:00:00,111,fraud_Shop A,travel,10.0,1,40,-90,40,-90
old2,2020-01-11 10:00:00,222,fraud_Shop A,travel,10.0,0,40,-90,40,-90
old3,2020-01-12 10:00:00,222,fraud_Shop B,travel,10.0,0,40,-90,40,-90
old4,2020-01-13 10:00:00,222,fraud_Shop C,home,10.0,0,40,-90,40,-90
edge,2020-03-01 23:00:00,222,fraud_Shop A,travel,10.0,0,40,-90,40,-90
recent,2020-03-02 00:10:00,222,fraud_Shop A,travel,10.0,1,40,-90,40,-90
now,2020-03-31 12:00:00,111,fraud_Shop A,travel,25.0,1,40,-90,40,-90
"""
TEST = """test1,2020-01-05 10:00:00,333,fraud_Shop A,travel,10.0,1,40,-90,40,-90
"""


@pytest.fixture
def connection(tmp_path):
    train, test = tmp_path / "train.csv", tmp_path / "test.csv"
    train.write_text(HEADER + TRAIN)
    test.write_text(HEADER + TEST)
    database = tmp_path / "tx.duckdb"
    build([train, test], database)
    with duckdb.connect(str(database), read_only=True) as opened:
        yield opened


def test_history_stops_thirty_days_before_and_skips_the_test_file(connection):
    history = merchant_risk(connection, "now")["fraud_history"]
    assert history["last_day_included"] == "2020-03-01"
    # old1, old2 and edge. Not "recent", not "now" itself, not the test file.
    assert (history["merchant_transactions"], history["merchant_frauds"]) == (3, 1)
    assert history["merchant_fraud_rate_pct"] == 33.333
    assert (history["category_transactions"], history["category_frauds"]) == (4, 1)
    assert (history["all_transactions"], history["all_frauds"]) == (5, 1)


def test_no_history_gives_empty_rates(connection):
    history = merchant_risk(connection, "old1")["fraud_history"]
    assert history["all_transactions"] == 0
    assert history["merchant_fraud_rate_pct"] is None
    assert history["last_day_included"] is None


def test_summary_table_holds_no_ids(connection):
    columns = [row[0] for row in connection.execute("DESCRIBE label_history").fetchall()]
    assert columns == ["day", "merchant", "category", "transactions", "frauds"]


def test_unknown_id_is_rejected(connection):
    with pytest.raises(ValueError):
        merchant_risk(connection, "nope")
