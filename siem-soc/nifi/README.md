# NiFi canvas — decorative

The NiFi container in the compose stack is **decorative** for v1: it exists
so the demo narration has a real CFM canvas to point at when narrating
"in production, this is where CFM ingests from Splunk forwarders / Syslog
collectors / the CrowdStrike API." No `flow.json` is shipped — the generators
write directly to Kafka.

## Access

- URL: `https://localhost:8443/nifi` (HTTPS-only in NiFi 2.x — accept the
  self-signed cert warning)
- Username: `admin`
- Password: `siemsoc12345678`

## Optional: a real ingest flow (v1.1 alternate)

If you want to see NiFi on the actual critical path, drag three
processor groups onto the canvas:

**Group 1 — firewall ingest**
- `TailFile` on `/opt/nifi/import/firewall.jsonl` (or `GenerateFlowFile`
  running Expression Language for demo mode)
- `PublishKafka_2_6` → `kafka:9094`, topic `soc.firewall`

**Group 2 — endpoint ingest**
- Same shape, publish to `soc.endpoint`

**Group 3 — auth ingest**
- Same shape, publish to `soc.auth`

Stop the corresponding Python generator when you enable NiFi ingest for
that source — otherwise both feed the same topic and correlation firing
gets noisy.

## For the CDP port

The whole canvas transfers verbatim to CFM. Only the Kafka Brokers property
on `PublishKafka_2_6` changes. In CDP, add:
- SSL Context Service pointing at the SMM truststore
- Kerberos credentials service (or JAAS config) for SASL

Everything else — the JSON envelope, the routing, the throughput profile —
is identical.
