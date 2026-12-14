"""
Tools the Flink Agent calls mid-decision to enrich a correlated alert.

All three are thin happybase wrappers over the HBase Thrift API. The agent
loop in soc_agent.py exposes these as tool schemas to the LLM; the LLM
decides which to call in what order.

Same code works against local HBase and CDP Operational Database — only
the host/port/auth changes. Set HBASE_HOST and HBASE_THRIFT_PORT env vars
to point at CDP OpDB Thrift.

None of these tools mutate. Read-only surface by design.
"""

from __future__ import annotations

import os
from functools import lru_cache
from typing import Any

import happybase


HBASE_HOST = os.getenv("HBASE_HOST", "localhost")
HBASE_THRIFT_PORT = int(os.getenv("HBASE_THRIFT_PORT", "9090"))


@lru_cache(maxsize=1)
def _conn() -> happybase.Connection:
    """One shared connection pool per process. LRU-cached so hot lookups
    don't reconnect. In production, wrap with a connection pool sized to
    Flink's parallelism."""
    return happybase.Connection(
        host=HBASE_HOST,
        port=HBASE_THRIFT_PORT,
        timeout=5000,
        autoconnect=True,
    )


def _row_to_dict(row: dict) -> dict[str, str]:
    """happybase returns bytes for everything. Convert to str, strip cf: prefix."""
    out: dict[str, str] = {}
    for k, v in row.items():
        key = k.decode() if isinstance(k, bytes) else k
        val = v.decode() if isinstance(v, bytes) else v
        # 'info:hostname' -> 'hostname'
        if ":" in key:
            key = key.split(":", 1)[1]
        out[key] = val
    return out


# -----------------------------------------------------------------------------
# Tool 1: asset lookup
# -----------------------------------------------------------------------------
def get_asset(hostname: str) -> dict[str, Any] | None:
    """Look up an internal asset by hostname.

    Args:
        hostname: e.g. 'srv-web-01'

    Returns:
        {hostname, internal_ip, criticality, os_family, owner} or None if
        the host is not in the asset inventory.
    """
    row = _conn().table("assets").row(hostname.encode())
    if not row:
        return None
    return _row_to_dict(row)


# -----------------------------------------------------------------------------
# Tool 2: identity lookup
# -----------------------------------------------------------------------------
def get_identity(user_id: str) -> dict[str, Any] | None:
    """Look up an identity by user_id.

    Args:
        user_id: e.g. 'svc_backup', 'administrator', 'root'

    Returns:
        {user_id, department, privilege_level, employment_status} or None.
        privilege_level is one of: 'standard', 'elevated', 'admin', 'service'.
    """
    row = _conn().table("identities").row(user_id.encode())
    if not row:
        return None
    return _row_to_dict(row)


# -----------------------------------------------------------------------------
# Tool 3: threat intel / IOC lookup
# -----------------------------------------------------------------------------
def check_ioc(ioc: str) -> dict[str, Any] | None:
    """Check whether a value matches a known indicator of compromise.

    Args:
        ioc: an IP address, hash, domain, or file path

    Returns:
        {ioc_type, source, confidence} if matched; None if not on any feed.
        confidence is one of: 'LOW', 'MEDIUM', 'HIGH'.
    """
    row = _conn().table("threat_intel").row(ioc.encode())
    if not row:
        return None
    return _row_to_dict(row)


# -----------------------------------------------------------------------------
# Tool schemas — surfaced to the LLM.
# Structured for the OpenAI/Anthropic tool-use convention (works with both;
# the Ollama server we run also speaks the OpenAI tool-calling shape).
# -----------------------------------------------------------------------------
TOOL_SCHEMAS = [
    {
        "type": "function",
        "function": {
            "name": "get_asset",
            "description": (
                "Look up an internal asset by hostname to get its criticality, "
                "OS, IP, and owning team. Call this whenever an alert references "
                "a host to understand how much it matters."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "hostname": {
                        "type": "string",
                        "description": "e.g. 'srv-web-01'",
                    },
                },
                "required": ["hostname"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_identity",
            "description": (
                "Look up a user identity to get privilege level, department, "
                "and employment status. Call this whenever an alert references "
                "a user to check if the account is privileged or a service account."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "user_id": {
                        "type": "string",
                        "description": "e.g. 'svc_backup', 'administrator', 'root'",
                    },
                },
                "required": ["user_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "check_ioc",
            "description": (
                "Check whether an IP, hash, domain, or file path is a known "
                "indicator of compromise. Call this for any external IP or "
                "suspicious file/domain observed in the alert."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "ioc": {
                        "type": "string",
                        "description": "the value to check (IP, hash, domain, or path)",
                    },
                },
                "required": ["ioc"],
            },
        },
    },
]

# Name → callable map used by the agent's tool-dispatch loop.
TOOL_IMPLS = {
    "get_asset":    get_asset,
    "get_identity": get_identity,
    "check_ioc":    check_ioc,
}
