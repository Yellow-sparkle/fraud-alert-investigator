import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from features import INPUTS, build_features

# Card 111 buys three times; card 222 once. All values are made up.
ROWS = """trans_num,trans_date_trans_time,cc_num,category,amt,is_fraud
a,2019-01-01 10:00:00,111,home,10.0,0
b,2019-01-01 23:00:00,111,home,30.0,0
c,2019-01-03 12:00:00,111,misc_net,100.0,1
d,2019-01-03 13:00:00,222,home,500.0,0
"""


@pytest.fixture
def features(tmp_path):
    path = tmp_path / "tiny.csv"
    path.write_text(ROWS)
    return build_features(path).set_index("transaction_id")


def test_history_uses_only_earlier_purchases_of_the_same_card(features):
    assert features.loc["a", "earlier_count"] == 0
    assert features.loc["a", "amount_to_average"] == 1
    assert features.loc["b", "amount_to_average"] == 3.0
    assert features.loc["c", "amount_to_average"] == 5.0  # 100 / average of 10 and 30
    assert features.loc["d", "earlier_count"] == 0


def test_night_flag_and_last_day_count(features):
    assert list(features["is_night"]) == [0, 1, 0, 0]
    assert list(features["count_prior_24h"]) == [0, 1, 0, 0]


def test_label_is_not_an_input(features):
    assert "is_fraud" not in INPUTS
    assert "cc_num" not in features.columns
