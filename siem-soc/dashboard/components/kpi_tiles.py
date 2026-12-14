"""KPI tiles row — top of the SOC console."""

from __future__ import annotations

from datetime import datetime, timezone

import streamlit as st


def render(kpi: dict) -> None:
    """Render 4 KPI tiles as an HTML row (bypasses Streamlit's default styling
    for a tighter, more SOC-console feel).

    kpi keys expected: events_per_sec, alerts_last_5m, critical_open,
                      latest_alert_ts (datetime | None).
    """
    events_per_sec = float(kpi.get("events_per_sec") or 0.0)
    alerts_5m = int(kpi.get("alerts_last_5m") or 0)
    critical = int(kpi.get("critical_open") or 0)
    latest = kpi.get("latest_alert_ts")

    if latest is not None:
        try:
            dt = latest.to_pydatetime() if hasattr(latest, "to_pydatetime") else latest
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            age = int((datetime.now(timezone.utc) - dt).total_seconds())
            latest_str = _fmt_age(age)
        except Exception:
            latest_str = "—"
    else:
        latest_str = "—"

    def tile(label: str, value: str, unit: str = "", css_class: str = "") -> str:
        return f"""
        <div class="kpi-tile {css_class}">
            <div class="kpi-label">{label}</div>
            <div class="kpi-value">{value}<span class="kpi-unit">{unit}</span></div>
        </div>
        """

    critical_class = "kpi-critical" if critical > 0 else ""
    warn_class = "kpi-warning" if alerts_5m > 3 else ""

    st.markdown(
        f"""
        <div style="display: grid; grid-template-columns: repeat(4, 1fr); gap: 0.6rem; margin-bottom: 0.75rem;">
            {tile("EVENTS / SEC", f"{events_per_sec:.1f}", "eps")}
            {tile("ALERTS · LAST 5 MIN", f"{alerts_5m}", "", warn_class)}
            {tile("CRITICAL OPEN", f"{critical}", "", critical_class)}
            {tile("LATEST ALERT", latest_str, "")}
        </div>
        """,
        unsafe_allow_html=True,
    )


def _fmt_age(seconds: int) -> str:
    if seconds < 0:
        return "now"
    if seconds < 60:
        return f"{seconds}s ago"
    minutes = seconds // 60
    if minutes < 60:
        return f"{minutes}m ago"
    hours = minutes // 60
    return f"{hours}h ago"
