"""Query tool 2: were there many transactions in a short time, and how large were they?

Uses only transactions made before the one under review.
"""

from card_history import EARLIER, TARGET_QUERY, _rows

# Counting purchases alone is not enough, so each window is also compared with the
# card's usual amount.
SUMMARY_QUERY = EARLIER + """,
usual AS (
    SELECT AVG(amt) AS average_amount FROM earlier
)
SELECT ROUND(date_diff('second', MAX(time), ANY_VALUE(target_time)) / 60.0, 1)
                                                        AS minutes_since_previous,
       COUNT(*) FILTER (WHERE time >= target_time - INTERVAL 1 HOUR)   AS count_1h,
       ROUND(COALESCE(SUM(amt) FILTER (WHERE time >= target_time - INTERVAL 1 HOUR), 0), 2)
                                                        AS total_1h,
       COUNT(*) FILTER (WHERE time >= target_time - INTERVAL 24 HOUR)  AS count_24h,
       ROUND(COALESCE(SUM(amt) FILTER (WHERE time >= target_time - INTERVAL 24 HOUR), 0), 2)
                                                        AS total_24h,
       MAX(amt) FILTER (WHERE time >= target_time - INTERVAL 24 HOUR)  AS largest_24h,
       COUNT(*) FILTER (WHERE time >= target_time - INTERVAL 24 HOUR
                          AND amt > 5 * average_amount)  AS count_24h_above_5x_average,
       COUNT(*) FILTER (WHERE time >= target_time - INTERVAL 7 DAY)    AS count_7d,
       ROUND(COALESCE(SUM(amt) FILTER (WHERE time >= target_time - INTERVAL 7 DAY), 0), 2)
                                                        AS total_7d
FROM earlier CROSS JOIN usual
"""

# For each earlier purchase: how many came in the 24 hours before it? The average
# says what is normal for this card.
TYPICAL_QUERY = EARLIER + """,
counted AS (
    SELECT COUNT(*) OVER (
               ORDER BY time
               RANGE BETWEEN INTERVAL 24 HOUR PRECEDING AND INTERVAL 1 MICROSECOND PRECEDING
           ) AS prior_24h
    FROM earlier
)
SELECT ROUND(AVG(prior_24h), 2) AS typical_count_24h,
       MAX(prior_24h)           AS highest_count_24h
FROM counted
"""

LAST_DAY_QUERY = EARLIER + """
SELECT time, category, merchant, amt AS amount,
       ROUND(amt / (SELECT AVG(amt) FROM earlier), 2) AS times_average
FROM earlier
WHERE time >= target_time - INTERVAL 24 HOUR
ORDER BY time
"""


def transaction_velocity(connection, transaction_id):
    """Return how busy the card was shortly before the transaction under review."""
    key = {"id": transaction_id}
    target = _rows(connection, TARGET_QUERY, key)
    if not target:
        raise ValueError(f"No transaction with id {transaction_id!r}")
    return {
        "transaction_id": transaction_id,
        "under_review": target[0],
        "windows": _rows(connection, SUMMARY_QUERY, key)[0],
        "typical": _rows(connection, TYPICAL_QUERY, key)[0],
        "previous_24h": _rows(connection, LAST_DAY_QUERY, key),
        "queries": {
            "windows": SUMMARY_QUERY.strip(),
            "typical": TYPICAL_QUERY.strip(),
            "previous_24h": LAST_DAY_QUERY.strip(),
            "parameters": key,
        },
    }
