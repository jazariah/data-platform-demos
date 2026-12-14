"""Live event feed — Bloomberg-terminal-scroll of the most recent events."""

from __future__ import annotations

import html

import pandas as pd
import streamlit as st


def render(events: pd.DataFrame, limit: int = 50) -> None:
    if events.empty:
        st.markdown(
            """<div class="event-feed" style="color: var(--text-muted); text-align: center; padding: 2rem 0;">
            Waiting for events…
            </div>""",
            unsafe_allow_html=True,
        )
        return

    df = events.head(limit)
    rows_html = []
    for _, r in df.iterrows():
        ts = r.get("ingest_ts")
        ts_str = ts.strftime("%H:%M:%S") if pd.notna(ts) else "—"
        src = str(r.get("source_topic") or "?")[:3].upper()

        sig = r.get("signal_category") or ""
        sev_class = ""
        if sig in ("suspicious_process", "external_ingress"):
            sev_class = "sev-critical"
        elif sig in ("external_deny", "auth_failure", "priv_auth_success"):
            sev_class = "sev-suspicious"

        body = _event_body(r)
        rows_html.append(
            f'<div class="event-row {sev_class}">'
            f'<span class="event-ts">{ts_str}</span>'
            f'<span class="event-src">{src}</span>'
            f'<span class="event-body">{html.escape(body)}</span>'
            f'</div>'
        )

    st.markdown(
        f'<div class="event-feed">{"".join(rows_html)}</div>',
        unsafe_allow_html=True,
    )


def _event_body(r: pd.Series) -> str:
    """Short human-readable summary of one event row."""
    src = r.get("source_topic")
    host = r.get("host") or "?"
    if src == "firewall":
        src_ip = r.get("source_ip") or "?"
        port = r.get("dst_port")
        port_str = f":{int(port)}" if pd.notna(port) else ""
        sig = r.get("signal_category") or ""
        return f"{src_ip} → {host}{port_str}  [{sig}]"
    if src == "auth":
        user = r.get("user") or "?"
        src_ip = r.get("source_ip") or "?"
        sig = r.get("signal_category") or ""
        return f"{user}@{host} from {src_ip}  [{sig}]"
    if src == "endpoint":
        user = r.get("user") or "?"
        proc = r.get("process") or "?"
        sig = r.get("signal_category") or ""
        cmd = (r.get("cmdline") or "")[:60]
        tail = f"  {cmd}" if cmd else ""
        return f"{host}/{user}  {proc}{tail}  [{sig}]"
    return f"{host}  {r.get('signal_category') or ''}"
