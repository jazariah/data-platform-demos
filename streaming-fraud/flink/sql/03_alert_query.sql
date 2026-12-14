-- ============================================================================
-- 03_alert_query.sql — the money query and the audit fanout
--
-- Two continuous INSERTs run as one statement set so they share the Kafka
-- source and Flink schedules them together.
--
-- Alert logic:
--   Sliding window: 5 minutes wide, 1 minute step (HOP).
--   Fire when the same worker (by SSN hash) shows up at >= 3 distinct
--   employers in the window. (Tuned above 2 so laptop-scale random noise
--   at 5 events/sec doesn't drown out the injected demo pattern.)
--
-- Audit logic:
--   Every FNOL event flows through to the Iceberg audit table so the
--   audience can query the history after the demo.
-- ============================================================================

EXECUTE STATEMENT SET
BEGIN

  -- Alert stream → Kafka fnol.alerts
  --
  -- Two-step aggregation:
  --   1. Inner query dedupes (worker, employer, injury, body_part) inside
  --      each HOP window so multiple events at the same employer collapse.
  --   2. Outer query then LISTAGGs the already-unique rows. This avoids
  --      LISTAGG(DISTINCT ...) inside a windowed aggregate, which Flink's
  --      planner rejects with "function does not support retraction".
  INSERT INTO fnol_alerts
  SELECT
      worker_ssn_hash,
      MAX(worker_id)                              AS worker_id,
      MAX(worker_name)                            AS worker_name,
      COUNT(*)                                    AS distinct_employers,
      LISTAGG(employer_id, ', ')                  AS employer_ids,
      LISTAGG(employer_name, ', ')                AS employer_names,
      LISTAGG(injury_type, ', ')                  AS injury_types,
      LISTAGG(body_part, ', ')                    AS body_parts,
      window_start                                AS window_start,
      window_end                                  AS window_end,
      CONCAT(
          'Worker ', MAX(worker_id),
          ' (', MAX(worker_name), ') filed at ',
          CAST(COUNT(*) AS STRING),
          ' employers within 5 minutes'
      )                                           AS alert_reason
  FROM (
      SELECT
          worker_ssn_hash,
          MAX(worker_id)     AS worker_id,
          MAX(worker_name)   AS worker_name,
          employer_id,
          MAX(employer_name) AS employer_name,
          MAX(injury_type)   AS injury_type,
          MAX(body_part)     AS body_part,
          window_start,
          window_end
      FROM TABLE(
          HOP(TABLE fnol_raw, DESCRIPTOR(reported_at),
              INTERVAL '1' MINUTE, INTERVAL '5' MINUTE)
      )
      GROUP BY worker_ssn_hash, employer_id, window_start, window_end
  )
  GROUP BY worker_ssn_hash, window_start, window_end
  HAVING COUNT(*) >= 3;

  -- Audit stream → Iceberg
  INSERT INTO iceberg.claims.fnol_audit
  SELECT
      event_id, worker_ssn_hash, worker_id, worker_name,
      employer_id, employer_name, injury_type, body_part,
      reported_at, adjuster_id, is_fraud_seed
  FROM fnol_raw;

END;
