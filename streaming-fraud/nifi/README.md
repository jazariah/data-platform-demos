# NiFi alternate producer flow

The Python producer (`generator/fnol_producer.py`) is the default. This NiFi
flow is an **alternate path** — same output, but demoed through the NiFi
canvas so viewers see the CFM/NiFi shape.

**The canvas is empty by default.** There is no `flow.json` shipped in this
repo — the three processors below are built by hand on the canvas the (rare)
time you actually want to demo the NiFi side. Budget ~5–10 min for the build
if you go this route mid-demo, or pre-build the flow before the meeting and
just leave it running on the canvas.

**When to use this in the demo:**
> "Right now I'm producing events with a Python script. In production, this
> would typically be NiFi ingesting from a claims-management system. Let me
> show you the same shape in NiFi." → switch to `https://localhost:8443/nifi`.

## Prep

Log in at `https://localhost:8443/nifi` — user `admin`, password `streamingfraud1234`
(set in `compose/docker-compose.yml`).

## Flow (three processors, one connection each)

```
┌───────────────────┐     ┌──────────────────┐     ┌────────────────────┐
│ GenerateFlowFile  │────▶│  ReplaceText     │────▶│  PublishKafka_2_6  │
│ (once per second) │     │ (JSON envelope)  │     │  (fnol.raw)        │
└───────────────────┘     └──────────────────┘     └────────────────────┘
```

### 1. GenerateFlowFile

- **Scheduling → Run Schedule:** `1 sec`
- **Properties → File Size:** `1 B` (content will be overwritten by ReplaceText)
- **Properties → Custom Text:** (leave blank)

### 2. ReplaceText

- **Properties → Replacement Strategy:** `Always Replace`
- **Properties → Replacement Value:** paste the JSON below, then save.
- **Properties → Evaluation Mode:** `Entire text`

```json
{
  "event_id":        "nifi-${UUID()}",
  "worker_ssn_hash": "${literal('W'):append(${random():mod(1000):toNumber():format('%03d')})}",
  "worker_id":       "WKR-${random():mod(200):toNumber():format('%03d')}",
  "worker_name":     "NiFi Worker",
  "employer_id":     "EMP-${random():mod(100):toNumber():format('%03d')}",
  "employer_name":   "NiFi-produced Employer",
  "injury_type":     "${literal('sprain,strain,laceration,contusion'):split(','):get(${random():mod(4):toNumber()})}",
  "body_part":       "${literal('lower_back,shoulder_right,wrist_left,knee_right'):split(','):get(${random():mod(4):toNumber()})}",
  "reported_at":     "${now():format(\"yyyy-MM-dd'T'HH:mm:ss'Z'\", \"UTC\")}",
  "adjuster_id":     "ADJ-${random():mod(20):plus(1):toNumber():format('%02d')}",
  "is_fraud_seed":   false
}
```

*Note the deliberate simplification — this NiFi payload isn't as varied as the
Python producer's, but it lands on the same topic and the same Flink query
picks it up.*

### 3. PublishKafka_2_6

- **Properties → Kafka Brokers:** `kafka:9094`
- **Properties → Topic Name:** `fnol.raw`
- **Properties → Delivery Guarantee:** `Guarantee Replicated Delivery`
- **Properties → Use Transactions:** `false`
- **Properties → Message Key Field:** (leave blank; keys not needed for demo)

### Connections

- `GenerateFlowFile → success → ReplaceText`
- `ReplaceText → success → PublishKafka_2_6`
- `PublishKafka_2_6 → success → self (or auto-terminate)`
- `PublishKafka_2_6 → failure → self (auto-terminate for demo)`

### Start the flow

Right-click empty canvas → **Start** all three processors. FlowFiles should
tick through, one per second. If `consume_alerts.sh` is still tailing, you
won't see NiFi-only fraud alerts because the payload above never repeats a
worker across employers within the window — the fraud pattern still comes
from `scripts/inject_fraud.py`. The point is that the FLOW works.

