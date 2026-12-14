#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = [
#   "kafka-python>=2.0",
#   "happybase>=1.2.0",
#   "openai>=1.40",
# ]
# ///
"""
SOC triage agent — the LLM-inside-the-stream operator.

Consumes correlated alert candidates from Kafka topic `soc.alerts`, calls
HBase for entity enrichment, calls a local LLM (Ollama, or CAII via
env-var swap) to produce a MITRE-tagged analyst narrative, and writes the
enriched alert back to `soc.alerts` under a new event_id so the dashboard
sees the LLM-triaged version.

Design notes:

  * NOT a proper Flink Agent (upstream apache/flink-agents SDK). It's a
    plain Kafka consumer + producer that runs alongside Flink. Same effect
    for the demo: LLM decisions on every correlated event. The CDP port
    swaps this for CSA-K running the same code as a real PyFlink job.

  * Uses the OpenAI SDK pointed at Ollama by default. Same code path works
    against CAII by setting LLM_BASE_URL, LLM_MODEL, LLM_API_KEY.

  * Idempotent: alerts already have PK (host, window_end). Re-emitting the
    same key overwrites via the upsert-kafka connector.

  * Tools live in agent/tools.py; prompt in agent/prompts.py.

Run:
  uv run agent/soc_agent.py                            # forever
  uv run agent/soc_agent.py --once                     # process one alert and exit
  LLM_MODEL=llama3.1:8b uv run agent/soc_agent.py      # env-var override
"""

from __future__ import annotations

import argparse
import json
import os
import signal
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from kafka import KafkaConsumer, KafkaProducer
from openai import OpenAI

# tools + prompt from this directory
sys.path.insert(0, str(Path(__file__).parent))
from tools import TOOL_SCHEMAS, TOOL_IMPLS   # noqa: E402
from prompts import SYSTEM_PROMPT             # noqa: E402


# --- Config -----------------------------------------------------------------

BOOTSTRAP = os.getenv("KAFKA_BOOTSTRAP", "localhost:9092")
INPUT_TOPIC = os.getenv("AGENT_INPUT_TOPIC", "soc.alerts")
OUTPUT_TOPIC = os.getenv("AGENT_OUTPUT_TOPIC", "soc.alerts")
CONSUMER_GROUP = os.getenv("AGENT_GROUP", "soc-agent-v1")

LLM_BASE_URL = os.getenv("LLM_BASE_URL", "http://localhost:11434/v1")
LLM_MODEL    = os.getenv("LLM_MODEL",    "llama3.1:8b")
LLM_API_KEY  = os.getenv("LLM_API_KEY",  "ollama-not-required")

MAX_TOOL_ITERATIONS = 6      # small — three lookups is enough for triage
MAX_TOKENS = 800


client = OpenAI(base_url=LLM_BASE_URL, api_key=LLM_API_KEY)


# --- Tool-use loop ----------------------------------------------------------

def triage(alert: dict) -> dict:
    """Run one LLM tool-use loop over one alert. Returns the parsed JSON output."""
    user_msg = (
        f"Triage this correlated alert:\n\n{json.dumps(alert, default=str, indent=2)}"
    )
    messages = [
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user",   "content": user_msg},
    ]

    for iteration in range(MAX_TOOL_ITERATIONS):
        try:
            resp = client.chat.completions.create(
                model=LLM_MODEL,
                messages=messages,
                tools=TOOL_SCHEMAS,
                tool_choice="auto",
                max_tokens=MAX_TOKENS,
                temperature=0.2,
            )
        except Exception as e:
            return _fallback_verdict(alert, reason=f"llm_error: {e}")

        choice = resp.choices[0]
        msg = choice.message

        # No more tool calls → this is the final response.
        if not msg.tool_calls:
            return _parse_verdict(msg.content or "", alert)

        # Otherwise, dispatch every tool call and loop.
        messages.append({
            "role": "assistant",
            "content": msg.content or "",
            "tool_calls": [tc.model_dump() for tc in msg.tool_calls],
        })

        for tc in msg.tool_calls:
            name = tc.function.name
            try:
                args = json.loads(tc.function.arguments or "{}")
                result = TOOL_IMPLS[name](**args)
            except Exception as e:
                result = {"error": f"{type(e).__name__}: {e}"}
            messages.append({
                "role": "tool",
                "tool_call_id": tc.id,
                "content": json.dumps(result, default=str),
            })

    return _fallback_verdict(alert, reason="max_iterations_reached")


def _parse_verdict(text: str, alert: dict) -> dict:
    """Parse the model's final message. Prefer a JSON object; fall back to
    a best-effort verdict if the model produced prose instead."""
    text = text.strip()
    # Strip code fences the model might have added
    if text.startswith("```"):
        text = text.strip("`")
        if text.startswith("json"):
            text = text[len("json"):].strip()
    # Try to find a JSON object
    try:
        start = text.index("{")
        end = text.rindex("}") + 1
        obj = json.loads(text[start:end])
        # Basic shape check
        obj.setdefault("severity", alert.get("severity", "MEDIUM"))
        obj.setdefault("confidence", "MEDIUM")
        obj.setdefault("mitre_techniques", [])
        obj.setdefault("narrative", text)
        obj.setdefault("recommendation", "Escalate to Tier-2.")
        obj.setdefault("attack_stage", "unknown")
        return obj
    except (ValueError, json.JSONDecodeError):
        return _fallback_verdict(alert, reason="unparseable_output", narrative=text)


def _fallback_verdict(alert: dict, reason: str, narrative: str = "") -> dict:
    """When the LLM path fails, emit the SQL rule's verdict verbatim with a
    stub narrative so the dashboard still sees an alert."""
    return {
        "severity":         alert.get("severity", "MEDIUM"),
        "confidence":       "LOW",
        "attack_stage":     "unknown",
        "mitre_techniques": [],
        "narrative": narrative or (
            f"Correlation rule fired on host {alert.get('host')} "
            f"with signals: {alert.get('signal_categories')}. "
            f"LLM enrichment unavailable ({reason})."
        ),
        "recommendation":   "Manual triage required — LLM enrichment failed.",
    }


# --- Kafka loop -------------------------------------------------------------

def is_agent_output(alert: dict) -> bool:
    """Detect our own re-published alerts to avoid infinite triage loops."""
    return "agent_enriched_at" in alert or alert.get("source_stage") == "agent"


def build_enriched(alert: dict, verdict: dict) -> dict:
    """Merge the SQL-rule alert with the agent verdict for republish."""
    return {
        **alert,
        "source_stage":      "agent",
        "agent_enriched_at": datetime.now(timezone.utc).isoformat(timespec="seconds") + "Z",
        "agent_severity":    verdict["severity"],
        "agent_confidence":  verdict["confidence"],
        "agent_narrative":   verdict["narrative"],
        "attack_stage":      verdict["attack_stage"],
        "mitre_techniques":  verdict["mitre_techniques"],
        "recommendation":    verdict["recommendation"],
        # Promote severity to whatever the agent says (may downgrade or upgrade)
        "severity":          verdict["severity"],
    }


def main() -> int:
    ap = argparse.ArgumentParser(description="SOC triage agent")
    ap.add_argument("--bootstrap", default=BOOTSTRAP)
    ap.add_argument("--once", action="store_true",
                    help="process one alert then exit (for smoke tests)")
    ap.add_argument("--from-beginning", action="store_true",
                    help="reset offsets to earliest so back-history is triaged")
    args = ap.parse_args()

    print(f"[agent] bootstrap={args.bootstrap} "
          f"in={INPUT_TOPIC} out={OUTPUT_TOPIC} "
          f"llm={LLM_MODEL}@{LLM_BASE_URL}")

    consumer = KafkaConsumer(
        INPUT_TOPIC,
        bootstrap_servers=args.bootstrap,
        group_id=CONSUMER_GROUP,
        value_deserializer=lambda b: json.loads(b.decode("utf-8")),
        key_deserializer=lambda b: b.decode("utf-8") if b else None,
        auto_offset_reset="earliest" if args.from_beginning else "latest",
        enable_auto_commit=True,
    )

    producer = KafkaProducer(
        bootstrap_servers=args.bootstrap,
        value_serializer=lambda v: json.dumps(v, default=str).encode("utf-8"),
        key_serializer=lambda k: (k or "").encode("utf-8"),
        acks="all",
        linger_ms=50,
    )

    stop = {"flag": False}
    def _sig(_signum, _frame):
        stop["flag"] = True
        print("\n[agent] stopping…", file=sys.stderr)
    signal.signal(signal.SIGINT, _sig)
    signal.signal(signal.SIGTERM, _sig)

    processed = 0
    for msg in consumer:
        if stop["flag"]:
            break

        alert = msg.value
        if is_agent_output(alert):
            continue

        host = alert.get("host") or "unknown"
        print(f"\n[agent] triage {host} @ {alert.get('window_end')}  "
              f"(signals: {alert.get('signal_categories')})")

        t0 = time.time()
        verdict = triage(alert)
        dt = time.time() - t0

        enriched = build_enriched(alert, verdict)
        key = f"{host}:{alert.get('window_end')}"
        producer.send(OUTPUT_TOPIC, key=key, value=enriched)
        producer.flush(timeout=5)

        print(f"[agent] emitted {verdict['severity']:>8} "
              f"({verdict['confidence']} conf, {dt:.1f}s)  "
              f"{verdict['narrative'][:120]}…")

        processed += 1
        if args.once:
            break

    consumer.close()
    producer.close(timeout=5)
    print(f"[agent] done. processed={processed}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
