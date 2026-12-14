-- ============================================================================
-- 02_sinks.sql — Unified correlation-input topic, alert Kafka sink, Iceberg audit
--
-- soc_correlated_events   Kafka topic — the normalized union of all three
--                         source streams, one row per event, common shape.
--                         The Flink Agent (Python) consumes this topic.
--
-- soc_alerts              Kafka topic — output of the correlation rule (SQL)
--                         AND enriched narrative alerts (Python agent).
--                         Upsert keyed by (host, window_end) so re-emit is safe.
--
-- iceberg.siem.soc_audit  Iceberg — every event ever seen, forever queryable.
-- iceberg.siem.soc_alerts Iceberg — every alert emitted, for post-hoc analysis.
--
-- The Iceberg CATALOG uses the Hadoop backend on the bind-mounted /warehouse
-- directory so DuckDB / PyIceberg can read the same files from the host.
-- ============================================================================

-- --- Unified correlation-input Kafka topic ----------------------------------
CREATE TABLE IF NOT EXISTS soc_correlated_events (
    event_id        STRING,
    ingest_ts       TIMESTAMP_LTZ(3),
    source_topic    STRING,          -- 'firewall' | 'endpoint' | 'auth'
    signal_category STRING,          -- e.g. 'external_ingress', 'priv_auth_success', 'suspicious_process'
    host            STRING,          -- the internal asset in scope (best-effort)
    `user`          STRING,          -- the user in scope, if known
    source_ip       STRING,          -- for firewall + auth events
    src_country     STRING,          -- for firewall events
    src_lat         DOUBLE,
    src_lon         DOUBLE,
    dst_port        INT,
    process         STRING,
    cmdline         STRING,
    raw_json        STRING,          -- the full original event as JSON string
    WATERMARK FOR ingest_ts AS ingest_ts - INTERVAL '5' SECOND
) WITH (
    'connector'                     = 'kafka',
    'topic'                         = 'soc.correlated_events',
    'properties.bootstrap.servers'  = 'kafka:9094',
    -- Required so the table can be used as a SOURCE (by the correlation rule
    -- in 04_correlation_rule.sql) in addition to a sink for the fanout job.
    -- Without group.id + scan.startup.mode, Flink defaults to group-offsets
    -- and refuses to start with 'Property group.id is required'.
    'properties.group.id'           = 'flink-soc-correlation',
    'scan.startup.mode'             = 'latest-offset',
    'format'                        = 'json',
    'json.timestamp-format.standard'= 'ISO-8601'
);

-- --- Alert sink Kafka topic --------------------------------------------------
CREATE TABLE IF NOT EXISTS soc_alerts (
    host                STRING,
    `user`              STRING,
    source_ip           STRING,
    window_start        TIMESTAMP_LTZ(3),
    window_end          TIMESTAMP_LTZ(3),
    signal_categories   STRING,       -- comma-joined list of matched signals
    signal_count        BIGINT,       -- how many distinct categories fired
    severity            STRING,       -- 'MEDIUM' | 'HIGH' | 'CRITICAL'
    alert_reason        STRING,
    sample_process      STRING,
    sample_cmdline      STRING,
    PRIMARY KEY (host, window_end) NOT ENFORCED
) WITH (
    'connector'                     = 'upsert-kafka',
    'topic'                         = 'soc.alerts',
    'properties.bootstrap.servers'  = 'kafka:9094',
    'key.format'                    = 'json',
    'value.format'                  = 'json'
);

-- --- Iceberg catalog ---------------------------------------------------------
CREATE CATALOG iceberg WITH (
    'type'             = 'iceberg',
    'catalog-type'     = 'hadoop',
    'warehouse'        = 'file:///warehouse',
    'property-version' = '1'
);

CREATE DATABASE IF NOT EXISTS iceberg.siem;

-- --- Iceberg audit table (every event) --------------------------------------
CREATE TABLE IF NOT EXISTS iceberg.siem.soc_audit (
    event_id        STRING,
    ingest_ts       TIMESTAMP_LTZ(3),
    source_topic    STRING,
    signal_category STRING,
    host            STRING,
    `user`          STRING,
    source_ip       STRING,
    src_country     STRING,
    src_lat         DOUBLE,
    src_lon         DOUBLE,
    dst_port        INT,
    process         STRING,
    cmdline         STRING,
    raw_json        STRING
) WITH (
    'format-version'       = '2',
    'write.upsert.enabled' = 'false'
);

-- --- Iceberg alerts audit table ---------------------------------------------
CREATE TABLE IF NOT EXISTS iceberg.siem.soc_alerts_hist (
    host                STRING,
    `user`              STRING,
    source_ip           STRING,
    window_start        TIMESTAMP_LTZ(3),
    window_end          TIMESTAMP_LTZ(3),
    signal_categories   STRING,
    signal_count        BIGINT,
    severity            STRING,
    alert_reason        STRING,
    sample_process      STRING,
    sample_cmdline      STRING
) WITH (
    'format-version'       = '2',
    'write.upsert.enabled' = 'false'
);
