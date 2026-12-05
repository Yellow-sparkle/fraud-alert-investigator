"""Query tool 4: is the amount, time or location unusual?

Amount and hour are compared with earlier purchases in the same category, by any
card. Distance is compared with the same card's earlier purchases. Only
transactions made before the one under review are used.
"""

from card_history import TARGET_QUERY, _rows

CATEGORY_QUERY = """
WITH target AS (
    SELECT * FROM tx WHERE transaction_id = $id
),
peers AS (
    SELECT e.amt, HOUR(e.time) AS hour,
           t.amt AS target_amt, HOUR(t.time) AS target_hour
    FROM tx AS e
    JOIN target AS t ON e.category = t.category AND e.time < t.time
)
SELECT COUNT(*)                                       AS category_transactions,
       ROUND(MEDIAN(amt), 2)                          AS category_median_amount,
       ROUND(ANY_VALUE(target_amt) / MEDIAN(amt), 2)  AS amount_to_category_median,
       ROUND(100.0 * AVG(CASE WHEN amt >= target_amt THEN 1 ELSE 0 END), 2)
                                                      AS pct_at_least_this_amount,
       ROUND(100.0 * AVG(CASE WHEN hour >= 22 OR hour < 4 THEN 1 ELSE 0 END), 1)
                                                      AS category_night_share_pct,
       ROUND(100.0 * AVG(CASE WHEN hour = target_hour THEN 1 ELSE 0 END), 1)
                                                      AS category_same_hour_share_pct
FROM peers
"""

# LEFT JOIN keeps one row even for a card's first purchase.
LOCATION_QUERY = """
SELECT ANY_VALUE(t.distance_km)             AS distance_km,
       ROUND(MEDIAN(e.distance_km), 1)      AS card_median_distance_km,
       MAX(e.distance_km)                   AS card_largest_distance_km,
       ROUND(100.0 * AVG(CASE WHEN e.distance_km >= t.distance_km THEN 1
                              WHEN e.distance_km IS NOT NULL THEN 0 END), 1)
                                            AS pct_card_earlier_at_least_this_far
FROM tx AS t
LEFT JOIN tx AS e ON e.card_id = t.card_id AND e.time < t.time
WHERE t.transaction_id = $id
"""

# Checked on the training file: fraud and legitimate purchases are about equally
# far from home (median 77.9 km against 78.2 km).
LOCATION_NOTE = (
    "In this simulated data, distance does not separate fraud from legitimate "
    "purchases. Do not use it as evidence for or against."
)


def context_check(connection, transaction_id):
    """Return how the transaction compares with its category and the card's distances."""
    key = {"id": transaction_id}
    target = _rows(connection, TARGET_QUERY, key)
    if not target:
        raise ValueError(f"No transaction with id {transaction_id!r}")
    return {
        "transaction_id": transaction_id,
        "under_review": target[0],
        "category_context": _rows(connection, CATEGORY_QUERY, key)[0],
        "location": {**_rows(connection, LOCATION_QUERY, key)[0], "note": LOCATION_NOTE},
        "queries": {
            "category_context": CATEGORY_QUERY.strip(),
            "location": LOCATION_QUERY.strip(),
            "parameters": key,
        },
    }
