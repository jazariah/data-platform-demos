import pandas as pd
import streamlit as st

from api_client import get
from components.ui import apply_theme, page_header, severity_pill

st.set_page_config(page_title="Clinical Alerts", layout="wide")
apply_theme()
page_header("Active Clinical Alerts", "Severity-ranked alerting with escalation visibility")

severity = st.sidebar.multiselect(
    "Severity filter",
    ["critical", "warning", "info"],
    default=["critical", "warning", "info"],
)

alerts = []
for sev in severity:
    batch = get("/api/alerts/active", {"severity": sev, "limit": 100}) or []
    alerts.extend(batch)

if not alerts:
    st.success("No active alerts — or waiting for data pipeline.")
    st.stop()

df = pd.DataFrame(alerts)
if "alert_id" in df.columns:
    df = df.drop_duplicates(subset=["alert_id"])
df = df.sort_values("escalation_level", ascending=False) if "escalation_level" in df.columns else df

crit = len(df[df["severity"] == "critical"]) if "severity" in df.columns else 0
warn = len(df[df["severity"] == "warning"]) if "severity" in df.columns else 0
info = len(df[df["severity"] == "info"]) if "severity" in df.columns else 0

c1, c2, c3 = st.columns(3)
c1.metric("Critical", crit)
c2.metric("Warning", warn)
c3.metric("Info", info)

for _, row in df.head(25).iterrows():
    sev = row.get("severity", "info")
    with st.container():
        cols = st.columns([1, 4, 2])
        with cols[0]:
            st.markdown(severity_pill(sev), unsafe_allow_html=True)
        with cols[1]:
            st.markdown(f"**{row.get('alert_type', 'alert').replace('_', ' ').title()}**")
            st.caption(row.get("message", ""))
        with cols[2]:
            st.caption(f"{row.get('unit_id', '-')} · {row.get('bed', '-')}")
            st.caption(f"Assigned: {row.get('assigned_to', 'Unassigned')}")
        st.divider()
