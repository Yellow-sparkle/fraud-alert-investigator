"""Input columns for the logistic regression baseline.

One row per transaction. Everything about the card's past comes only from
transactions made before that row. Names, addresses and card numbers are not
returned.
"""

import duckdb

# "earlier" is all of the card's purchases before this one; "last_day" is only
# those from the 24 hours before it.
FEATURE_QUERY = """
WITH tx AS (
    SELECT trans_num AS transaction_id,
           CAST(trans_date_trans_time AS TIMESTAMP) AS time,
           cc_num, category, CAST(amt AS DOUBLE) AS amount, is_fraud
    FROM read_csv($path)
),
history AS (
    SELECT transaction_id, time, category, amount, is_fraud,
           COUNT(*)    OVER earlier  AS earlier_count,
           AVG(amount) OVER earlier  AS earlier_average,
           COUNT(*)    OVER last_day AS count_prior_24h
    FROM tx
    WINDOW
        earlier AS (PARTITION BY cc_num ORDER BY time
                    RANGE BETWEEN UNBOUNDED PRECEDING
                              AND INTERVAL 1 MICROSECOND PRECEDING),
        last_day AS (PARTITION BY cc_num ORDER BY time
                     RANGE BETWEEN INTERVAL 24 HOUR PRECEDING
                               AND INTERVAL 1 MICROSECOND PRECEDING)
)
SELECT transaction_id, time, is_fraud, category, amount,
       -- A card's first purchase has no average yet, so treat it as "usual" (1).
       COALESCE(amount / earlier_average, 1)           AS amount_to_average,
       CAST(hour(time) >= 22 OR hour(time) < 4 AS INT) AS is_night,
       earlier_count,
       count_prior_24h
FROM history
ORDER BY time, transaction_id
"""

# The columns the model may learn from. is_fraud is the answer, not an input.
# earlier_count is left out: it keeps growing as time passes, so a model that
# learns from it scores newer transactions differently just because they are newer.
INPUTS = ["category", "amount", "amount_to_average", "is_night",
          "count_prior_24h"]


def build_features(csv_path):
    """Return a DataFrame with the input columns and the label, oldest first."""
    with duckdb.connect() as connection:
        return connection.execute(FEATURE_QUERY, {"path": str(csv_path)}).df()
