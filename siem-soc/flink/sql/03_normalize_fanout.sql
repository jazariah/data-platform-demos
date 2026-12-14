-- ============================================================================
-- 03_normalize_fanout.sql — Union the three source streams into a common
-- shape, tag each event with a `signal_category`, and fan out to:
--   • soc.correlated_events Kafka topic (input to the correlation rule + agent)
--   • iceberg.siem.soc_audit                     (forever-queryable history)
--
-- signal_category values used downstream by the correlation rule:
--   • 'external_ingress'       firewall event with non-RFC1918 src_ip hitting
--                              an internal host on a mgmt/admin port
--   • 'external_deny'          firewall deny event from a non-clean source
--   • 'benign_traffic'         all other firewall
--   • 'priv_auth_success'      auth success where is_privileged = true
--   • 'auth_failure'           any logon_failed
--   • 'auth_benign'            everything else
--   • 'suspicious_process'     endpoint process_create whose cmdline contains
--                              markers of living-off-the-land tradecraft
--   • 'endpoint_benign'        everything else
--
-- The Flink Agent will consume this unified topic; SQL rule 04 will also
-- join on it. Fanning out here (rather than reading source topics 2x) keeps
-- checkpoints simpler and the Iceberg audit lands on the normalized shape.
-- ============================================================================

EXECUTE STATEMENT SET
BEGIN

  -- Firewall → correlated Kafka topic
  INSERT INTO soc_correlated_events
  SELECT
      event_id,
      ingest_ts,
      CAST('firewall' AS STRING) AS source_topic,
      CASE
          WHEN `action` = 'deny' THEN CAST('external_deny' AS STRING)
          WHEN src_ip NOT LIKE '10.%'
               AND src_ip NOT LIKE '192.168.%'
               AND src_ip NOT LIKE '172.16.%'
               AND src_ip NOT LIKE '127.%'
               AND dst_ip LIKE '10.%'
               AND dst_port IN (22, 3389, 445, 5985, 5986)
          THEN CAST('external_ingress' AS STRING)
          ELSE CAST('benign_traffic' AS STRING)
      END AS signal_category,
      dst_ip                       AS host,
      CAST(NULL AS STRING)         AS `user`,
      src_ip,
      src_geo.country              AS src_country,
      src_geo.lat                  AS src_lat,
      src_geo.lon                  AS src_lon,
      dst_port,
      CAST(NULL AS STRING)         AS process,
      CAST(NULL AS STRING)         AS cmdline,
      CAST(NULL AS STRING)         AS raw_json     -- populated by the agent lookup if needed
  FROM soc_firewall;

  -- Auth → correlated Kafka topic
  INSERT INTO soc_correlated_events
  SELECT
      event_id,
      ingest_ts,
      CAST('auth' AS STRING) AS source_topic,
      CASE
          WHEN event_type = 'logon_success' AND is_privileged = TRUE
              THEN CAST('priv_auth_success' AS STRING)
          WHEN event_type = 'logon_failed'
              THEN CAST('auth_failure' AS STRING)
          ELSE CAST('auth_benign' AS STRING)
      END AS signal_category,
      host,
      `user`,
      source_ip,
      CAST(NULL AS STRING)         AS src_country,
      CAST(NULL AS DOUBLE)         AS src_lat,
      CAST(NULL AS DOUBLE)         AS src_lon,
      CAST(NULL AS INT)            AS dst_port,
      CAST(NULL AS STRING)         AS process,
      CAST(NULL AS STRING)         AS cmdline,
      CAST(NULL AS STRING)         AS raw_json
  FROM soc_auth;

  -- Endpoint → correlated Kafka topic
  INSERT INTO soc_correlated_events
  SELECT
      event_id,
      ingest_ts,
      CAST('endpoint' AS STRING) AS source_topic,
      CASE
          WHEN event_type = 'process_create' AND (
                  cmdline LIKE '%-EncodedCommand%'
               OR cmdline LIKE '%certutil%urlcache%'
               OR cmdline LIKE '%certutil -decode%'
               OR cmdline LIKE '%mshta%http%'
               OR cmdline LIKE '%rundll32%javascript%'
               OR cmdline LIKE '%wmic%process call create%'
               OR cmdline LIKE '%FromBase64String%'
              )
              THEN CAST('suspicious_process' AS STRING)
          ELSE CAST('endpoint_benign' AS STRING)
      END AS signal_category,
      host,
      `user`,
      CAST(NULL AS STRING)         AS source_ip,
      CAST(NULL AS STRING)         AS src_country,
      CAST(NULL AS DOUBLE)         AS src_lat,
      CAST(NULL AS DOUBLE)         AS src_lon,
      CAST(NULL AS INT)            AS dst_port,
      process,
      cmdline,
      CAST(NULL AS STRING)         AS raw_json
  FROM soc_endpoint;

  -- Iceberg audit — every event, forever, on the normalized shape.
  -- Reads from the unified topic table would introduce a cycle at plan time;
  -- so we fan out to the audit table from each source directly here.
  INSERT INTO iceberg.siem.soc_audit
  SELECT
      event_id, ingest_ts,
      CAST('firewall' AS STRING) AS source_topic,
      CASE
          WHEN `action` = 'deny' THEN 'external_deny'
          WHEN src_ip NOT LIKE '10.%'
               AND src_ip NOT LIKE '192.168.%'
               AND src_ip NOT LIKE '172.16.%'
               AND src_ip NOT LIKE '127.%'
               AND dst_ip LIKE '10.%'
               AND dst_port IN (22, 3389, 445, 5985, 5986)
          THEN 'external_ingress'
          ELSE 'benign_traffic'
      END AS signal_category,
      dst_ip AS host,
      CAST(NULL AS STRING) AS `user`,
      src_ip,
      src_geo.country, src_geo.lat, src_geo.lon,
      dst_port,
      CAST(NULL AS STRING), CAST(NULL AS STRING),
      CAST(NULL AS STRING)
  FROM soc_firewall;

  INSERT INTO iceberg.siem.soc_audit
  SELECT
      event_id, ingest_ts, 'auth' AS source_topic,
      CASE
          WHEN event_type = 'logon_success' AND is_privileged = TRUE THEN 'priv_auth_success'
          WHEN event_type = 'logon_failed' THEN 'auth_failure'
          ELSE 'auth_benign'
      END,
      host, `user`, source_ip,
      CAST(NULL AS STRING), CAST(NULL AS DOUBLE), CAST(NULL AS DOUBLE),
      CAST(NULL AS INT),
      CAST(NULL AS STRING), CAST(NULL AS STRING),
      CAST(NULL AS STRING)
  FROM soc_auth;

  INSERT INTO iceberg.siem.soc_audit
  SELECT
      event_id, ingest_ts, 'endpoint' AS source_topic,
      CASE
          WHEN event_type = 'process_create' AND (
                  cmdline LIKE '%-EncodedCommand%'
               OR cmdline LIKE '%certutil%urlcache%'
               OR cmdline LIKE '%certutil -decode%'
               OR cmdline LIKE '%mshta%http%'
               OR cmdline LIKE '%rundll32%javascript%'
               OR cmdline LIKE '%wmic%process call create%'
               OR cmdline LIKE '%FromBase64String%'
              ) THEN 'suspicious_process'
          ELSE 'endpoint_benign'
      END,
      host, `user`,
      CAST(NULL AS STRING),
      CAST(NULL AS STRING), CAST(NULL AS DOUBLE), CAST(NULL AS DOUBLE),
      CAST(NULL AS INT),
      process, cmdline,
      CAST(NULL AS STRING)
  FROM soc_endpoint;

END;
