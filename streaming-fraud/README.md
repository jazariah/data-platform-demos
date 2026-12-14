# streaming-fraud demo

Real-time fraud alerting on a laptop: producer → Kafka → Flink SQL sliding
window → Kafka alerts + Iceberg audit.

Same architecture as the CDP production shape (SMM + CFM + SSB + Iceberg),
running under Docker Compose on a Mac.

## Quick start

```bash
./scripts/up.sh                                    # bring up + submit SQL job
uv run generator/fnol_producer.py &                # start the event stream
./scripts/consume_alerts.sh                        # in another terminal
uv run scripts/inject_fraud.py --worker WKR-042    # inject the pattern
```

Alert appears within ~10 sec on `consume_alerts.sh`.

## Docs

- **[plan/v1-plan.md](plan/v1-plan.md)** — what this demo is and why
- **[plan/how-to-run.md](plan/how-to-run.md)** — the morning-of runbook
- **[nifi/README.md](nifi/README.md)** — alternate NiFi producer flow (3 processors)

---

**Author:** John Azariah ([@jazariah](https://github.com/jazariah))
