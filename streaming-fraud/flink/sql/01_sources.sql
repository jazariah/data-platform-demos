-- ============================================================================
-- 01_sources.sql — Kafka source for the FNOL stream
--
-- Reads JSON envelopes from Kafka topic fnol.raw (produced by
-- generator/fnol_producer.py or by the NiFi flow).
--
-- reported_at is parsed as TIMESTAMP_LTZ and marked as the event-time
-- attribute with a bounded watermark of 5 seconds — enough slack for the
-- laptop demo without stalling the sliding window.
-- ============================================================================

CREATE TABLE IF NOT EXISTS fnol_raw (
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
    is_fraud_seed    BOOLEAN,
    WATERMARK FOR reported_at AS reported_at - INTERVAL '5' SECOND
) WITH (
    'connector'                        = 'kafka',
    'topic'                            = 'fnol.raw',
    'properties.bootstrap.servers'     = 'kafka:9094',
    'properties.group.id'              = 'flink-fnol-consumer',
    'scan.startup.mode'                = 'latest-offset',
    'format'                           = 'json',
    'json.timestamp-format.standard'   = 'ISO-8601',
    'json.ignore-parse-errors'         = 'true'
);
