"""Alert list — most recent triaged alerts with LLM narrative expanded."""

from __future__ import annotations

import html
import json
from datetime import datetime, timezone

import pandas as pd
import streamlit as st


def render(alerts: pd.DataFrame, limit: int = 10) -> None:
    if alerts.empty:
        st.markdown(
            """<div class="soc-panel" style="text-align: center; color: var(--text-muted); padding: 2rem;">
            No alerts. Awaiting correlation…
            </div>""",
            unsafe_allow_html=True,
        )
        return

    df = alerts.head(limit)
    cards = []
    for _, r in df.iterrows():
        cards.append(_render_card(r))

    st.markdown("\n".join(cards), unsafe_allow_html=True)


def _render_card(r: pd.Series) -> str:
    sev = str(r.get("severity") or "MEDIUM").upper()
    sev_class = f"sev-{sev.lower()}"
    host = html.escape(str(r.get("host") or "?"))
    when = _fmt_when(r.get("window_end"))

    narrative = str(r.get("agent_narrative") or r.get("alert_reason") or "")
    narrative_html = html.escape(narrative)

    mitre = r.get("mitre_techniques") or []
    if isinstance(mitre, str):
        try:
            mitre = json.loads(mitre)
        except Exception:
            mitre = []
    mitre_html = "".join(
        f'<span class="mitre-tag">{html.escape(str(t))}</span>' for t in mitre
    )

    rec = r.get("recommendation")
    rec_html = ""
    if rec:
        rec_html = f'<div class="alert-recommendation">{html.escape(str(rec))}</div>'

    return f"""
    <div class="alert-card {sev_class}">
        <div class="alert-header">
            <div>
                <span class="alert-severity {sev_class}">{sev}</span>
                &nbsp;<span class="alert-host">{host}</span>
            </div>
            <span class="alert-when">{when}</span>
        </div>
        <div class="alert-narrative">{narrative_html}</div>
        {"<div class='alert-mitre'>" + mitre_html + "</div>" if mitre_html else ""}
        {rec_html}
    </div>
    """


def _fmt_when(ts) -> str:
    if ts is None or pd.isna(ts):
        return "—"
    try:
        dt = ts.to_pydatetime() if hasattr(ts, "to_pydatetime") else ts
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        age = int((datetime.now(timezone.utc) - dt).total_seconds())
        if age < 60:
            return f"{age}s ago"
        if age < 3600:
            return f"{age // 60}m ago"
        return dt.strftime("%H:%M UTC")
    except Exception:
        return str(ts)
