# siem-soc — how to run

Morning-of runbook. Assumes the stack has been up before at least once (jars downloaded, Ollama model pulled).

## One-time setup (~15 min the first time)

```bash
cd demos/siem-soc
./scripts/up.sh
```

First run downloads:
- Flink connector jars (Kafka, Iceberg, HBase) → `flink/lib/`
- Docker images (Kafka, Flink, NiFi, HBase, Ollama, Streamlit base) — ~2 GB
- Llama 3.1 8B into Ollama volume — ~5 GB

Second run is fast (~90 sec to healthy).

## Morning of

**1. Bring the stack up**
```bash
./scripts/up.sh
```
Wait for `✅ all services healthy` and `✅ SQL jobs submitted`.

**2. Lay out the demo screens**

Suggested 3-screen layout:
- **Screen 1:** SOC console dashboard — `open http://localhost:8501`
- **Screen 2:** Terminal 1 running the three generators
- **Screen 3:** Terminal 2 ready for `inject_attack.py`

Also useful in a background tab:
- Flink UI — `http://localhost:8081`
- NiFi canvas — `https://localhost:8443` (accept self-signed cert; admin / siemsoc1234)
- HBase Master — `http://localhost:16010`

**3. Start the event streams**
```bash
uv run generators/firewall_generator.py &
uv run generators/endpoint_generator.py &
uv run generators/auth_generator.py &
```
Dashboard should start updating within 5 seconds.

**4. Fire the attack (the wow moment)**
```bash
uv run scripts/inject_attack.py --scenario lateral-movement
```
CRITICAL alert with LLM narrative in dashboard within ~15 seconds.

**5. Query the audit (the so-what)**
```bash
uv run scripts/query_audit.py --last 5m
```

## Tear down

```bash
./scripts/down.sh          # stop containers, keep data
./scripts/reset.sh         # nuke everything, back to first-run state
```

## Running the Flink Agent (LLM triage)

The correlation SQL fires alerts even without the agent. The agent enriches
them with an LLM narrative + MITRE ATT&CK tags.

```bash
# Run alongside the stack (host-side Python for easy dev/debug)
uv run agent/soc_agent.py

# Or process one alert and exit — good for smoke-testing after inject_attack
uv run agent/soc_agent.py --once
```

Env vars for swapping the LLM tier:
- `LLM_BASE_URL` (default `http://localhost:11434/v1` — Ollama)
- `LLM_MODEL` (default `llama3.1:8b`)
- `LLM_API_KEY` (Ollama ignores; set to your CAII JWT for CDP)

## Troubleshooting

- **HBase slow to start:** first-run bring-up can be 40–60 sec after Docker
  reports "healthy" because HBase's own RPC startup takes additional time.
  `up.sh` retries the Thrift connect for ~60 sec. If it times out:
  `docker logs soc-hbase | tail -40` — look for `Master registered`. If it
  never registers, `./scripts/reset.sh` and retry.
- **No alert appearing after inject_attack:**
  1. Confirm all three source topics have messages:
     `docker exec soc-kafka /opt/kafka/bin/kafka-console-consumer.sh
      --bootstrap-server localhost:9094 --topic soc.firewall --from-beginning
      --max-messages 3`
  2. Check Flink UI (http://localhost:8081) — expect at least 2 running jobs
     (normalize+fanout, correlation).
  3. Check watermarks on the JM UI — they should be advancing.
  4. Tail the raw alerts topic:
     `docker exec soc-kafka /opt/kafka/bin/kafka-console-consumer.sh
      --bootstrap-server localhost:9094 --topic soc.alerts --from-beginning`
- **Dashboard empty:** confirm Iceberg parquet files exist:
  `ls -la data/warehouse/siem/soc_audit/data/ 2>/dev/null` — should list
  `.parquet` files after ~30 sec (Flink checkpoint interval). If empty for
  more than a minute, Flink probably has no watermark yet — restart the
  generators to inject fresh events.
- **LLM not responding:** `docker logs soc-ollama | tail -20`, confirm model
  is present with `docker exec soc-ollama ollama list`. First `up.sh` pull
  takes 5–10 min on a slow connection.
- **Agent produces stub narratives:** likely the LLM tool-call format isn't
  being honored by the model. Llama 3.1 8B is best-in-class open for tool
  use but not perfect — try `llama3.1:70b-instruct-q4_K_M` for the demo if
  you have the RAM (~40 GB), or point at CAII for the reliable path.
- **Nuclear reset:** `./scripts/reset.sh` wipes warehouse + HBase (keeps
  Ollama model + Flink jars). `./scripts/reset.sh --nuke-llm` also wipes
  the model cache — only do this if you're switching models.

## Ports at a glance

| Port | Service | URL |
|---|---|---|
| 9092 | Kafka bootstrap | `localhost:9092` |
| 8081 | Flink JobManager | http://localhost:8081 |
| 8083 | Flink SQL Gateway | http://localhost:8083 |
| 8443 | NiFi UI | https://localhost:8443 |
| 16010 | HBase Master | http://localhost:16010 |
| 8501 | SOC console | http://localhost:8501 |
| 11434 | Ollama API | http://localhost:11434 |
