import sys
from pathlib import Path

import pytest

duckdb = pytest.importorskip("duckdb")

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from build_database import build  # noqa: E402
from verify_note import check_note  # noqa: E402

HEADER = ("trans_num,trans_date_trans_time,cc_num,merchant,category,amt,is_fraud,"
          "lat,long,merch_lat,merch_long\n")
# All made up. "now" is 100.00 against an earlier average of 20.
ROWS = """a,2020-01-01 10:00:00,111,fraud_Shop,travel,10.0,0,40,-90,40,-90
b,2020-01-02 11:00:00,111,fraud_Shop,travel,30.0,0,40,-90,40,-90
now,2020-03-01 12:00:00,111,fraud_Shop,travel,100.0,1,40,-90,40,-90
"""

GOOD = """# Case note: now

**Transaction:** 100.0, travel, 2020-03-01 12:00:00
**Recommendation:** needs more info
**Confidence:** low

**Evidence for fraud**
- Amount is 5.0 times the average of 20.0 over 2 earlier purchases [Q1]
- Above the largest earlier purchase, 30.0 [Q1]

**Evidence against**
- 0 purchases in the previous 24 hours [Q3]
- None of those was above 5 times the average [Q3]

**Could not check:** whether the cardholder made the purchase.

## Queries
"""


@pytest.fixture
def connection(tmp_path):
    source = tmp_path / "tx.csv"
    source.write_text(HEADER + ROWS)
    database = tmp_path / "tx.duckdb"
    build([source], database)
    with duckdb.connect(str(database), read_only=True) as opened:
        yield opened


def test_a_correct_note_passes(connection):
    assert check_note(connection, GOOD) == []


@pytest.mark.parametrize("right, wrong", [
    ("average of 20.0", "average of 21.0"),                # invented number
    ("30.0 [Q1]", "30.0 [Q3]"),                            # number from another query
    ("30.0 [Q1]", "30.0"),                                 # no query cited
    ("30.0 [Q1]", "30.0 [Q9]"),                            # query that does not exist
    ("**Transaction:** 100.0", "**Transaction:** 101.0"),  # wrong transaction amount
    ("Confidence:** low", "Confidence:** certain"),
    ("made the purchase.", "made the 3 purchases."),
    ("# Case note: now", "# Case note: nope"),
])
def test_a_wrong_note_is_blocked(connection, right, wrong):
    assert right in GOOD
    assert check_note(connection, GOOD.replace(right, wrong)) != []
