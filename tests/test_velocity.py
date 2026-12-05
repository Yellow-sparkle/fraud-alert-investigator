import sys
from pathlib import Path

import pytest

duckdb = pytest.importorskip("duckdb")

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from build_database import build  # noqa: E402
from velocity import transaction_velocity  # noqa: E402

HEADER = "trans_num,trans_date_trans_time,cc_num,merchant,category,amt,is_fraud,lat,long,merch_lat,merch_long\n"
# Card 111: nine small purchases days earlier, then a large one 30 minutes before "now".
ROWS = "".join(f"s{day},2020-01-0{day} 10:00:00,111,fraud_Shop,home,10.0,0,40,-90,41,-90\n" for day in range(1, 10))
ROWS += """big,2020-01-20 11:30:00,111,fraud_Shop,travel,900.0,1,40,-90,41,-90
now,2020-01-20 12:00:00,111,fraud_Shop,home,20.0,1,40,-90,41,-90
later,2020-01-20 12:10:00,111,fraud_Shop,home,5000.0,1,40,-90,41,-90
other,2020-01-20 11:50:00,222,fraud_Shop,home,700.0,0,40,-90,41,-90
"""


@pytest.fixture
def connection(tmp_path):
    source = tmp_path / "tx.csv"
    source.write_text(HEADER + ROWS)
    database = tmp_path / "tx.duckdb"
    build([source], database)
    with duckdb.connect(str(database), read_only=True) as opened:
        yield opened


def test_windows_use_only_earlier_purchases_of_the_same_card(connection):
    result = transaction_velocity(connection, "now")
    windows = result["windows"]
    assert windows["minutes_since_previous"] == 30.0
    assert (windows["count_1h"], windows["total_1h"]) == (1, 900.0)
    assert (windows["count_24h"], windows["largest_24h"]) == (1, 900.0)
    assert windows["count_7d"] == 1
    # Earlier average is (9 * 10 + 900) / 10 = 99, so 900 is above five times it.
    assert windows["count_24h_above_5x_average"] == 1
    assert [row["times_average"] for row in result["previous_24h"]] == [9.09]


def test_typical_count_comes_from_earlier_purchases(connection):
    typical = transaction_velocity(connection, "now")["typical"]
    # Purchases exactly 24 hours apart count; nine of ten had at most one before them.
    assert typical["highest_count_24h"] == 1
    assert typical["typical_count_24h"] == 0.8


def test_first_transaction_has_empty_windows(connection):
    result = transaction_velocity(connection, "s1")
    assert result["windows"]["count_7d"] == 0
    assert result["windows"]["total_24h"] == 0
    assert result["windows"]["minutes_since_previous"] is None
    assert result["typical"]["typical_count_24h"] is None
    assert result["previous_24h"] == []


def test_unknown_id_is_rejected(connection):
    with pytest.raises(ValueError):
        transaction_velocity(connection, "nope")
