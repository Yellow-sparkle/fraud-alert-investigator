import sys
from pathlib import Path

import pytest

duckdb = pytest.importorskip("duckdb")

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from build_database import build  # noqa: E402
from context_check import context_check  # noqa: E402

HEADER = ("trans_num,trans_date_trans_time,cc_num,merchant,category,amt,is_fraud,"
          "lat,long,merch_lat,merch_long\n")
# All made up. One degree of latitude is about 111 km.
ROWS = """a,2020-01-01 23:10:00,111,fraud_Shop,travel,10.0,0,40,-90,40,-90
b,2020-01-02 12:00:00,222,fraud_Shop,travel,30.0,0,30,-80,30,-80
c,2020-01-03 12:00:00,111,fraud_Shop,home,999.0,0,40,-90,42,-90
now,2020-01-04 23:30:00,111,fraud_Shop,travel,25.0,1,40,-90,41,-90
later,2020-01-05 23:30:00,333,fraud_Shop,travel,5000.0,1,40,-90,45,-90
"""


@pytest.fixture
def connection(tmp_path):
    source = tmp_path / "tx.csv"
    source.write_text(HEADER + ROWS)
    database = tmp_path / "tx.duckdb"
    build([source], database)
    with duckdb.connect(str(database), read_only=True) as opened:
        yield opened


def test_category_context_uses_only_earlier_purchases_in_the_category(connection):
    category = context_check(connection, "now")["category_context"]
    assert category["category_transactions"] == 2  # a and b, not "later"
    assert category["category_median_amount"] == 20.0
    assert category["amount_to_category_median"] == 1.25
    assert category["pct_at_least_this_amount"] == 50.0
    assert category["category_night_share_pct"] == 50.0
    assert category["category_same_hour_share_pct"] == 50.0


def test_distance_is_compared_with_the_same_cards_earlier_purchases(connection):
    location = context_check(connection, "now")["location"]
    assert location["distance_km"] == pytest.approx(111.2, abs=0.1)
    assert location["card_largest_distance_km"] == pytest.approx(222.4, abs=0.1)
    assert location["pct_card_earlier_at_least_this_far"] == 50.0  # c yes, a no


def test_first_transaction_has_nothing_to_compare_with(connection):
    result = context_check(connection, "a")
    assert result["category_context"]["category_transactions"] == 0
    assert result["category_context"]["category_median_amount"] is None
    assert result["location"]["distance_km"] == 0.0
    assert result["location"]["card_median_distance_km"] is None
    assert result["location"]["pct_card_earlier_at_least_this_far"] is None


def test_unknown_id_is_rejected(connection):
    with pytest.raises(ValueError):
        context_check(connection, "nope")
