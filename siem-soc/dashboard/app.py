"""
SOC console — Streamlit dashboard for the siem-soc demo.

Layout:
    ┌─ header ──────────────────────────────────────────────────────┐
    │  SOC CONSOLE — SIEM demo                           ●LIVE      │
    ├─ KPI row (4 tiles) ──────────────────────────────────────────┤
    │  eps  |  alerts5m  |  critical  |  latest                    │
    ├─ main body (2 cols) ─────────────────────────────────────────┤
    │  attack map (Leaflet)     │   live event feed (last 50)       │
    ├──────────────────────────┼───────────────────────────────────┤
    │  active alerts (agent)    │   events/min histogram            │
    └──────────────────────────┴───────────────────────────────────┘

Refresh: 1s via streamlit_autorefresh.
Data: Iceberg parquet via DuckDB (for history) + Kafka peek (for freshness).
"""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

import streamlit as st
from streamlit_autorefresh import st_autorefresh

import data_source as ds
from components import kpi_tiles, event_feed, attack_map, alert_list, histogram


HERE = Path(__file__).parent


# --- page config ------------------------------------------------------------
st.set_page_config(
    page_title="SOC Console — siem-soc demo",
    page_icon="🛡",
    layout="wide",
    initial_sidebar_state="collapsed",
)


# --- inject CSS -------------------------------------------------------------
def inject_css() -> None:
    css_path = HERE / "assets" / "soc.css"
    if css_path.exists():
        st.markdown(f"<style>{css_path.read_text()}</style>", unsafe_allow_html=True)


inject_css()


# --- auto-refresh -----------------------------------------------------------
# 3s (not 1s) gives each render room to finish before the next tick — matters
# once the Iceberg audit table grows past a few hundred parquet files. The
# in-memory _read_cache in data_source keeps this feeling live.
st_autorefresh(interval=3000, key="soc-autorefresh")


# --- header -----------------------------------------------------------------
now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
st.markdown(
    f"""
    <div class="soc-header">
        <div>
            <span class="soc-title">SOC Console</span>
            <span class="soc-subtitle">Multi-source correlation · Flink Agent triage</span>
        </div>
        <div class="soc-live">
            <span class="soc-live-dot"></span>
            <span>LIVE · {now_str}</span>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)


# --- data pulls -------------------------------------------------------------
# All reads are best-effort — empty DataFrames render as "waiting for events".
try:
    kpi = ds.kpi_snapshot(window_seconds=60)
except Exception as e:
    kpi = {"events_per_sec": 0, "alerts_last_5m": 0, "critical_open": 0,
           "latest_alert_ts": None}
    st.caption(f"kpi read err: {e}")

try:
    events = ds.recent_events(seconds=90)
except Exception:
    events = None

try:
    points = ds.attack_map_points(seconds=300)
except Exception:
    points = None

try:
    alerts = ds.recent_alerts(limit=15)
except Exception:
    alerts = None

try:
    rate = ds.rolling_event_rate(minutes=30, bucket_sec=30)
except Exception:
    rate = None


# --- KPI row ---------------------------------------------------------------
kpi_tiles.render(kpi)


# --- main body: map | feed --------------------------------------------------
col_map, col_feed = st.columns([1.5, 1], gap="small")

with col_map:
    st.markdown(
        '<div class="soc-panel-title">Attack Map <span class="soc-panel-hint">firewall src_ip · last 5 min</span></div>',
        unsafe_allow_html=True,
    )
    if points is not None:
        attack_map.render(points)
    else:
        st.markdown('<div class="soc-panel" style="text-align: center; color: var(--text-muted); padding: 2rem;">Map unavailable</div>',
                    unsafe_allow_html=True)

with col_feed:
    st.markdown(
        '<div class="soc-panel-title">Live Event Feed <span class="soc-panel-hint">last 50</span></div>',
        unsafe_allow_html=True,
    )
    if events is not None:
        event_feed.render(events, limit=50)
    else:
        st.markdown('<div class="event-feed" style="color: var(--text-muted);">Feed unavailable</div>',
                    unsafe_allow_html=True)


# --- lower row: alerts | histogram ------------------------------------------
col_alerts, col_hist = st.columns([1.5, 1], gap="small")

with col_alerts:
    st.markdown(
        '<div class="soc-panel-title">Active Alerts <span class="soc-panel-hint">agent-triaged</span></div>',
        unsafe_allow_html=True,
    )
    if alerts is not None:
        alert_list.render(alerts, limit=8)
    else:
        st.markdown('<div class="soc-panel" style="text-align: center; color: var(--text-muted); padding: 2rem;">Alert stream unavailable</div>',
                    unsafe_allow_html=True)

with col_hist:
    st.markdown(
        '<div class="soc-panel-title">Events / Min <span class="soc-panel-hint">30-min window, by source</span></div>',
        unsafe_allow_html=True,
    )
    if rate is not None:
        histogram.render(rate)
    else:
        st.markdown('<div class="soc-panel" style="text-align: center; color: var(--text-muted); padding: 2rem;">Histogram unavailable</div>',
                    unsafe_allow_html=True)
