# How to run the streaming-fraud demo

**When:** ~5–10 min before a demo or a solo run-through.
**Machine:** your Mac. Docker Desktop must be running.

## URLs (bookmark these)

| What | URL | Notes |
|---|---|---|
| **NiFi UI** | https://localhost:8443/nifi | admin / streamingfraud1234. HTTPS-only in NiFi 2.x — accept the self-signed cert warning |
| **Flink JobManager UI** | http://localhost:8081 | streaming job status |
| Flink SQL Gateway | http://localhost:8083/v1/info | REST only, no browser UI |
| Kafka broker | `localhost:9092` | bootstrap address, **not** a browser URL |

**There is no Kafka browser UI** in this compose stack (no SMM, no kafka-ui,
no Redpanda Console). To look at topics use `./scripts/consume_alerts.sh` or
`docker exec sf-kafka /opt/kafka/bin/kafka-console-consumer.sh ...` directly.

## One-time setup (do this once, ever)

```bash
cd ~/claude-workspace/demos/streaming-fraud
./scripts/up.sh    # downloads ~150 MB of Flink connector jars into flink/lib/
./scripts/down.sh
```

The first `up.sh` pulls container images + Flink connector jars (~10 min).
Subsequent runs cold-boot in ~90 sec.

## Morning-of the demo

### 1. Start the stack

```bash
cd ~/claude-workspace/demos/streaming-fraud
./scripts/up.sh
```

When you see `==> READY`, the whole stack is up and the Flink SQL job is
submitted. Sanity checks in the browser:

- `http://localhost:8081` — Flink UI. **Running Jobs = 1**.
- `https://localhost:8443/nifi` — NiFi UI (admin / streamingfraud1234). Accept the self-signed cert.
- `http://localhost:8083/v1/info` — SQL Gateway. Should return JSON.

### 2. Lay out three terminals

Arrange side by side so all three are visible on screen:

| Terminal | Command | What it shows |
|---|---|---|
| **A** | `./scripts/consume_alerts.sh` | Alert stream (blank until beat 3) |
| **B** | `uv run generator/fnol_producer.py` | Event producer, one line per 25 events |
| **C** | *(empty, wait)* | Fraud injector, run in beat 3 |

Leave A + B running throughout the demo.

### 3. Beat 3 — inject the pattern

In Terminal C:

```bash
uv run scripts/inject_fraud.py --worker WKR-042
```

Watch Terminal A. Alert should appear within **5–10 seconds**.

### 4. Beat 4 — Iceberg audit

In Terminal C (or a fourth terminal):

```bash
uv run scripts/query_audit.py
```

Should print total event count + top workers by distinct employers.

### 5. Tear down when done

```bash
./scripts/down.sh              # preserves warehouse + jars
# or, to hard-reset before the next demo:
./scripts/reset.sh
```

## Troubleshooting

**up.sh hangs on `waiting for kafka`**
Docker Desktop probably isn't running, or you're low on RAM. `docker
ps` should list `sf-kafka`. `docker logs sf-kafka | tail -30` to see why
it hasn't come up.

**up.sh completes but no alerts appear**
Check the Flink UI (`localhost:8081`) — is the job running? Click into it
and check the input/output rates on each operator. Common causes:
- Producer not actually running (Terminal B empty). Restart it.
- Kafka topic mismatch: `docker exec sf-kafka /opt/kafka/bin/kafka-topics.sh --bootstrap-server localhost:9094 --list` — should show `fnol.raw` and `fnol.alerts`.
- Watermark stuck: check the `Watermark` column on the source operator
  in the Flink UI. If it's not advancing, timestamps in the events are wrong.

**Iceberg audit query fails: `could not load claims.fnol_audit`**
The Flink job hasn't committed a snapshot yet. Wait ~30 sec after the
producer starts — Iceberg commits happen on checkpoint (default 60 sec).

**Producer errors: `NoBrokersAvailable`**
Kafka isn't listening on `localhost:9092` yet. Give `up.sh` a few more
seconds, or check `docker ps` to make sure `sf-kafka` is Up (healthy).

**Everything looks wedged**
```bash
./scripts/reset.sh && ./scripts/up.sh
```
Nuclear option. Under a minute.

## Ports at a glance

| Port | What |
|---|---|
| 9092 | Kafka bootstrap |
| 8081 | Flink JobManager UI + REST |
| 8083 | Flink SQL Gateway REST |
| 8443 | NiFi UI — HTTPS (admin / streamingfraud1234) |
