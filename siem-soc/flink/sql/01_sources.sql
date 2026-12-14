-- ============================================================================
-- 01_sources.sql — Three Kafka source tables (firewall / endpoint / auth)
--
-- Each maps to a Kafka topic populated by the corresponding generator in
-- ../generators/. Event-time is `ingest_ts` on all three; 5-second bounded
-- watermark to keep windowed operators responsive at demo scale.
-- ============================================================================

-- --- Firewall events --------------------------------------------------------
CREATE TABLE IF NOT EXISTS soc_firewall (
    event_id     STRING,
    ingest_ts    TIMESTAMP_LTZ(3),
    src_ip       STRING,
    src_geo      ROW<country STRING, lat DOUBLE, lon DOUBLE>,
    dst_ip       STRING,
    dst_port     INT,
    protocol     STRING,
    `action`     STRING,
    `bytes`      BIGINT,
    rule_id      STRING,
    WATERMARK FOR ingest_ts AS ingest_ts - INTERVAL '5' SECOND
) WITH (
    'connector'                        = 'kafka',
    'topic'                            = 'soc.firewall',
    'properties.bootstrap.servers'     = 'kafka:9094',
    'properties.group.id'              = 'flink-soc-firewall',
    'scan.startup.mode'                = 'latest-offset',
    'format'                           = 'json',
    'json.timestamp-format.standard'   = 'ISO-8601',
    'json.ignore-parse-errors'         = 'true'
);

-- --- Endpoint events --------------------------------------------------------
CREATE TABLE IF NOT EXISTS soc_endpoint (
    event_id       STRING,
    ingest_ts      TIMESTAMP_LTZ(3),
    host           STRING,
    event_type     STRING,
    process        STRING,
    parent_process STRING,
    cmdline        STRING,
    `user`         STRING,
    hash_sha256    STRING,
    remote_ip      STRING,
    remote_port    INT,
    file_path      STRING,
    bytes_written  BIGINT,
    WATERMARK FOR ingest_ts AS ingest_ts - INTERVAL '5' SECOND
) WITH (
    'connector'                        = 'kafka',
    'topic'                            = 'soc.endpoint',
    'properties.bootstrap.servers'     = 'kafka:9094',
    'properties.group.id'              = 'flink-soc-endpoint',
    'scan.startup.mode'                = 'latest-offset',
    'format'                           = 'json',
    'json.timestamp-format.standard'   = 'ISO-8601',
    'json.ignore-parse-errors'         = 'true'
);

-- --- Auth events ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS soc_auth (
    event_id      STRING,
    ingest_ts     TIMESTAMP_LTZ(3),
    event_type    STRING,
    `user`        STRING,
    host          STRING,
    source_ip     STRING,
    logon_type    INT,
    is_privileged BOOLEAN,
    os_family     STRING,
    WATERMARK FOR ingest_ts AS ingest_ts - INTERVAL '5' SECOND
) WITH (
    'connector'                        = 'kafka',
    'topic'                            = 'soc.auth',
    'properties.bootstrap.servers'     = 'kafka:9094',
    'properties.group.id'              = 'flink-soc-auth',
    'scan.startup.mode'                = 'latest-offset',
    'format'                           = 'json',
    'json.timestamp-format.standard'   = 'ISO-8601',
    'json.ignore-parse-errors'         = 'true'
);
