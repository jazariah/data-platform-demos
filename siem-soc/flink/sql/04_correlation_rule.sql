-- ============================================================================
-- 04_correlation_rule.sql — the kill-chain detector
--
-- Watches the unified soc.correlated_events topic. For any host, if within a
-- 10-minute HOP window (2-minute step) we see at least TWO of the three
-- attack-shaped signal categories:
--   • external_ingress   (firewall)
--   • priv_auth_success  (auth)
--   • suspicious_process (endpoint)
-- → emit a correlated alert. The Flink Agent (Python) then enriches with
-- HBase entity lookups + LLM narrative and republishes to the same topic.
--
-- Two-level aggregation (same trick as streaming-fraud):
--   1. Inner query dedupes (host, signal_category) inside each window so a
--      burst of the same signal collapses to one contribution.
--   2. Outer query LISTAGGs the already-unique categories and counts them.
-- This avoids LISTAGG(DISTINCT ...) inside a windowed agg, which Flink's
-- planner does not support.
--
-- Alert also fans out to iceberg.siem.soc_alerts_hist for post-hoc analysis.
-- ============================================================================

EXECUTE STATEMENT SET
BEGIN

  INSERT INTO soc_alerts
  SELECT
      host,
      MAX(`user`)                                       AS `user`,
      MAX(source_ip)                                    AS source_ip,
      window_start,
      window_end,
      LISTAGG(signal_category, ', ')                    AS signal_categories,
      CAST(COUNT(*) AS BIGINT)                          AS signal_count,
      CASE
          WHEN COUNT(*) >= 3 THEN 'CRITICAL'
          WHEN COUNT(*) >= 2 THEN 'HIGH'
          ELSE 'MEDIUM'
      END                                               AS severity,
      CONCAT(
          'Kill-chain candidate on host ', host,
          ': ', CAST(COUNT(*) AS STRING),
          ' attack signals in a 10-min window (',
          LISTAGG(signal_category, ', '), ')'
      )                                                 AS alert_reason,
      MAX(sample_process)                               AS sample_process,
      MAX(sample_cmdline)                               AS sample_cmdline
  FROM (
      SELECT
          host,
          signal_category,
          MAX(`user`)     AS `user`,
          MAX(source_ip)  AS source_ip,
          MAX(process)    AS sample_process,
          MAX(cmdline)    AS sample_cmdline,
          window_start,
          window_end
      FROM TABLE(
          HOP(TABLE soc_correlated_events, DESCRIPTOR(ingest_ts),
              INTERVAL '2' MINUTE, INTERVAL '10' MINUTE)
      )
      WHERE host IS NOT NULL
        AND signal_category IN (
              'external_ingress', 'priv_auth_success', 'suspicious_process'
            )
      GROUP BY host, signal_category, window_start, window_end
  )
  GROUP BY host, window_start, window_end
  HAVING COUNT(*) >= 2;

  -- Also to the Iceberg audit — same shape.
  INSERT INTO iceberg.siem.soc_alerts_hist
  SELECT
      host,
      MAX(`user`)                                       AS `user`,
      MAX(source_ip)                                    AS source_ip,
      window_start,
      window_end,
      LISTAGG(signal_category, ', ')                    AS signal_categories,
      CAST(COUNT(*) AS BIGINT)                          AS signal_count,
      CASE
          WHEN COUNT(*) >= 3 THEN 'CRITICAL'
          WHEN COUNT(*) >= 2 THEN 'HIGH'
          ELSE 'MEDIUM'
      END                                               AS severity,
      CONCAT(
          'Kill-chain candidate on host ', host, ': ',
          CAST(COUNT(*) AS STRING),
          ' attack signals in a 10-min window (',
          LISTAGG(signal_category, ', '), ')'
      )                                                 AS alert_reason,
      MAX(sample_process)                               AS sample_process,
      MAX(sample_cmdline)                               AS sample_cmdline
  FROM (
      SELECT
          host,
          signal_category,
          MAX(`user`)     AS `user`,
          MAX(source_ip)  AS source_ip,
          MAX(process)    AS sample_process,
          MAX(cmdline)    AS sample_cmdline,
          window_start,
          window_end
      FROM TABLE(
          HOP(TABLE soc_correlated_events, DESCRIPTOR(ingest_ts),
              INTERVAL '2' MINUTE, INTERVAL '10' MINUTE)
      )
      WHERE host IS NOT NULL
        AND signal_category IN (
              'external_ingress', 'priv_auth_success', 'suspicious_process'
            )
      GROUP BY host, signal_category, window_start, window_end
  )
  GROUP BY host, window_start, window_end
  HAVING COUNT(*) >= 2;

END;
