-- =============================================================================
-- Sample Spark SQL for Apache Iceberg (insurance fraud playground)
-- Run these from a notebook with spark.sql("...") or spark.sql().show()
-- Catalog: iceberg | Namespace: default | Example table: claims
-- =============================================================================

-- Top suspicious claims (high fraud score, larger amounts first)
SELECT claim_id, claimant_name, state, claim_amount, fraud_score, claim_date
FROM iceberg.default.claims
ORDER BY fraud_score DESC, claim_amount DESC
LIMIT 25;

-- Claims by state
SELECT state, COUNT(*) AS claims, ROUND(AVG(claim_amount), 2) AS avg_amount
FROM iceberg.default.claims
GROUP BY state
ORDER BY claims DESC;

-- Providers with elevated average fraud score
SELECT provider_name,
       COUNT(*) AS claims,
       ROUND(AVG(fraud_score), 3) AS avg_fraud_score,
       ROUND(AVG(claim_amount), 2) AS avg_claim_amount
FROM iceberg.default.claims
GROUP BY provider_name
HAVING AVG(fraud_score) >= 0.35
ORDER BY avg_fraud_score DESC
LIMIT 20;

-- Monthly claim amount trend (Spark SQL date_trunc)
SELECT DATE_TRUNC('month', TO_DATE(claim_date)) AS month,
       COUNT(*) AS claims,
       ROUND(SUM(claim_amount), 2) AS total_amount
FROM iceberg.default.claims
GROUP BY 1
ORDER BY 1;

-- Time travel: historical snapshot (replace snapshot id from table history)
-- SELECT * FROM iceberg.default.claims VERSION AS OF <snapshot_id>;
-- CALL iceberg.system.rollback_to_snapshot('iceberg.default.claims', <snapshot_id>);
