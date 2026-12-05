"""Query tool 3: has this merchant or category been linked to fraud before?

Reads daily totals of past fraud labels. Only days at least DELAY_DAYS before the
transaction under review count, because in practice fraud is confirmed late. This
also keeps the label of that transaction out of the answer.
"""

from card_history import TARGET_QUERY, _rows

DELAY_DAYS = 30

RISK_QUERY = """
WITH target AS (
    SELECT merchant, category, CAST(time AS DATE) - CAST($delay_days AS INTEGER) AS cutoff
    FROM tx
    WHERE transaction_id = $id
),
known AS (
    SELECT h.day, h.transactions, h.frauds,
           h.merchant = t.merchant AS same_merchant,
           h.category = t.category AS same_category
    FROM label_history AS h
    JOIN target AS t ON h.day <= t.cutoff
),
totals AS (
    SELECT CAST(MIN(day) AS VARCHAR) AS first_day_included,
           CAST(MAX(day) AS VARCHAR) AS last_day_included,
           COALESCE(SUM(transactions) FILTER (WHERE same_merchant), 0) AS merchant_transactions,
           COALESCE(SUM(frauds)       FILTER (WHERE same_merchant), 0) AS merchant_frauds,
           COALESCE(SUM(transactions) FILTER (WHERE same_category), 0) AS category_transactions,
           COALESCE(SUM(frauds)       FILTER (WHERE same_category), 0) AS category_frauds,
           COALESCE(SUM(transactions), 0) AS all_transactions,
           COALESCE(SUM(frauds), 0)       AS all_frauds
    FROM known
)
-- NULLIF avoids dividing by zero when there is no history: the rate is then empty.
SELECT first_day_included, last_day_included,
       merchant_transactions, merchant_frauds,
       ROUND(100.0 * merchant_frauds / NULLIF(merchant_transactions, 0), 3)
                                              AS merchant_fraud_rate_pct,
       category_transactions, category_frauds,
       ROUND(100.0 * category_frauds / NULLIF(category_transactions, 0), 3)
                                              AS category_fraud_rate_pct,
       all_transactions, all_frauds,
       ROUND(100.0 * all_frauds / NULLIF(all_transactions, 0), 3)
                                              AS all_fraud_rate_pct
FROM totals
"""

# Checked on the training file: within a category, merchants with a higher earlier
# fraud rate did not stay clearly riskier.
NOTE = (
    "In this simulated data, most of a merchant's fraud history comes from its "
    "category. Do not treat differences between merchants in one category as "
    "strong evidence."
)


def merchant_risk(connection, transaction_id):
    """Return past fraud rates for the merchant, its category and all transactions."""
    key = {"id": transaction_id}
    target = _rows(connection, TARGET_QUERY, key)
    if not target:
        raise ValueError(f"No transaction with id {transaction_id!r}")
    parameters = {**key, "delay_days": DELAY_DAYS}
    return {
        "transaction_id": transaction_id,
        "under_review": target[0],
        "fraud_history": _rows(connection, RISK_QUERY, parameters)[0],
        "delay_days": DELAY_DAYS,
        "note": NOTE,
        "queries": {"fraud_history": RISK_QUERY.strip(), "parameters": parameters},
    }
