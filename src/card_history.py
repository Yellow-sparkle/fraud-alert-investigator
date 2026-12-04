"""Query tool 1: is this transaction normal for this card?

Uses only transactions made before the one under review.
"""

# Shared by both queries: the transaction under review and that card's earlier ones.
EARLIER = """
WITH target AS (
    SELECT * FROM tx WHERE transaction_id = $id
),
earlier AS (
    SELECT e.time, e.merchant, e.category, e.amt,
           t.time AS target_time, t.category AS target_category, t.amt AS target_amt
    FROM tx AS e
    JOIN target AS t ON e.card_id = t.card_id AND e.time < t.time
)
"""

TARGET_QUERY = """
SELECT time, category, merchant, amt AS amount
FROM tx
WHERE transaction_id = $id
"""

SUMMARY_QUERY = EARLIER + """
SELECT COUNT(*)                                   AS earlier_transactions,
       ROUND(AVG(amt), 2)                         AS average_amount,
       ROUND(MEDIAN(amt), 2)                      AS median_amount,
       MAX(amt)                                   AS largest_amount,
       ROUND(ANY_VALUE(target_amt) / AVG(amt), 2) AS amount_to_average,
       ROUND(100.0 * AVG(CASE WHEN HOUR(time) >= 22 OR HOUR(time) < 4
                              THEN 1 ELSE 0 END), 1) AS night_share_pct,
       COUNT(*) FILTER (WHERE category = target_category)  AS same_category_count,
       MAX(amt) FILTER (WHERE category = target_category)  AS same_category_largest,
       COUNT(*) FILTER (WHERE time >= target_time - INTERVAL 24 HOUR) AS count_previous_24h,
       ROUND(COALESCE(SUM(amt) FILTER (WHERE time >= target_time - INTERVAL 24 HOUR), 0), 2)
                                                  AS total_previous_24h
FROM earlier
"""

RECENT_QUERY = EARLIER + """
SELECT time, category, merchant, amt AS amount
FROM earlier
ORDER BY time DESC
LIMIT $recent
"""

MAX_RECENT = 50


def _rows(connection, query, parameters):
    cursor = connection.execute(query, parameters)
    names = [column[0] for column in cursor.description]
    rows = [dict(zip(names, values)) for values in cursor.fetchall()]
    for row in rows:
        if "time" in row:
            row["time"] = str(row["time"])
    return rows


def card_history(connection, transaction_id, recent=15):
    """Return the transaction under review and a view of the card's earlier activity."""
    key = {"id": transaction_id}
    target = _rows(connection, TARGET_QUERY, key)
    if not target:
        raise ValueError(f"No transaction with id {transaction_id!r}")
    recent = max(0, min(int(recent), MAX_RECENT))
    latest = _rows(connection, RECENT_QUERY, {**key, "recent": recent})
    return {
        "transaction_id": transaction_id,
        "under_review": target[0],
        "earlier_summary": _rows(connection, SUMMARY_QUERY, key)[0],
        "recent_earlier": latest[::-1],
        "queries": {
            "under_review": TARGET_QUERY.strip(),
            "earlier_summary": SUMMARY_QUERY.strip(),
            "recent_earlier": RECENT_QUERY.strip(),
            "parameters": {"id": transaction_id, "recent": recent},
        },
    }
