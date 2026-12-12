"""Five exploration exercises. Fill in each TODO, then run one at a time:

    python3 data-analysis/explore.py 1

Columns: time, card_id, merchant, category, amt, lat, long,
         merch_lat, merch_long, unix_time, is_fraud (1 = fraud)
"""

import sys

from common import database, load, sql


def exercise_1(df):
    """pandas. How rare is fraud, and are fraud amounts different?

    Print the overall fraud rate in %, and the median amt for fraud and for legitimate rows.
    Hint: the mean of a 0/1 column is a share. Look up groupby().median().
    Check yourself: the rate is about 0.579%.
    """
    # TODO
    print(df.head())


def exercise_2(df):
    """SQL. Which merchant categories are riskiest?  (becomes tool 3, merchant risk)

    For each category return: number of transactions, number of frauds, fraud rate in %.
    Sort by fraud rate, highest first.
    Hint: GROUP BY, COUNT(*), SUM(is_fraud). Multiply by 100.0 to avoid integer division.
    Check yourself: shopping_net comes first, at about 1.756%.
    """
    db = database(df)
    query = """
    -- TODO
    """
    print(sql(db, query))


def exercise_3(df):
    """pandas. When does fraud happen?  (becomes tool 4, context check)

    Print the fraud rate in % for each hour of the day, then compare
    22:00-03:59 with all other hours.
    Hint: df["time"].dt.hour, then groupby. Look up isin().
    Check yourself: about 2.087% at night against 0.115% otherwise.
    """
    # TODO


def exercise_4(df):
    """SQL window functions. Is this normal for this card?  (tools 1 and 2)

    For every transaction compute, using ONLY EARLIER transactions of the same card:
      a) prior_avg: the average amount
      b) prior_24h: how many transactions in the previous 24 hours
    Then compare fraud and legitimate rows: average of amt / prior_avg, and of prior_24h.
    Hint: OVER (PARTITION BY card_id ORDER BY unix_time ...).
          For a): ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING
          For b): RANGE BETWEEN 86400 PRECEDING AND 1 PRECEDING
    Think: why would including the current or later rows be a problem?
    """
    db = database(df)
    query = """
    -- TODO
    """
    print(sql(db, query))


def exercise_5(df):
    """pandas. Your first fraud rule, and how good it is.  (the rules baseline)

    Write a rule that flags suspicious rows, using what you found in exercises 1-4.
    Then compute and print:
      precision = flagged AND fraud / all flagged
      recall    = flagged AND fraud / all fraud
    Try at least three versions. What do you gain and lose each time?
    Hint: combine conditions with & and |, each wrapped in parentheses.
    """
    # TODO


EXERCISES = [exercise_1, exercise_2, exercise_3, exercise_4, exercise_5]

if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in {"1", "2", "3", "4", "5"}:
        sys.exit("Usage: python3 data-analysis/explore.py <1-5>")
    EXERCISES[int(sys.argv[1]) - 1](load())
