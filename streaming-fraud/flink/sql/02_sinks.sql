-- ============================================================================
-- 02_sinks.sql — Kafka alert sink + Iceberg audit sink
--
-- fnol_alerts     Kafka topic for the "wow moment" — a consumer tails this
--                 and prints new alerts as they arrive.
-- fnol_audit      Iceberg table under the local Hadoop catalog. Every event
--                 lands here — the historical/queryable half of the story.
--
-- The Iceberg CATALOG is registered first, then the audit table is created
-- inside its `claims.streaming` namespace.
-- ============================================================================

-- --- Kafka alert sink -------------------------------------------------------
CREATE TABLE IF NOT EXISTS fnol_alerts (
    worker_ssn_hash     STRING,
    worker_id           STRING,
    worker_name         STRING,
    distinct_employers  BIGINT,
    employer_ids        STRING,
    employer_names      STRING,
    injury_types        STRING,
    body_parts          STRING,
    window_start        TIMESTAMP_LTZ(3),
    window_end          TIMESTAMP_LTZ(3),
    alert_reason        STRING,
    PRIMARY KEY (worker_ssn_hash, window_end) NOT ENFORCED
) WITH (
    'connector'                     = 'upsert-kafka',
    'topic'                         = 'fnol.alerts',
    'properties.bootstrap.servers'  = 'kafka:9094',
    'key.format'                    = 'json',
    'value.format'                  = 'json'
);

-- --- Iceberg audit sink ------------------------------------------------------
-- Hadoop catalog on the bind-mounted /warehouse directory. DuckDB /
-- PyIceberg can read the same warehouse from the host for the audit demo.
CREATE CATALOG iceberg WITH (
    'type'          = 'iceberg',
    'catalog-type'  = 'hadoop',
    'warehouse'     = 'file:///warehouse',
    'property-version' = '1'
);

CREATE DATABASE IF NOT EXISTS iceberg.claims;

CREATE TABLE IF NOT EXISTS iceberg.claims.fnol_audit (
    event_id         STRING,
    worker_ssn_hash  STRING,
    worker_id        STRING,
    worker_name      STRING,
    employer_id      STRING,
    employer_name    STRING,
    injury_type      STRING,
    body_part        STRING,
    reported_at      TIMESTAMP_LTZ(3),
    adjuster_id      STRING,
    is_fraud_seed    BOOLEAN
) WITH (
    'format-version'          = '2',
    'write.upsert.enabled'    = 'false'
);
