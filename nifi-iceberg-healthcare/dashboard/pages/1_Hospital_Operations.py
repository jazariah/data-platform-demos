import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from api_client import get
from components.ui import apply_theme, page_header

st.set_page_config(page_title="Operations Overview", layout="wide")
apply_theme()
page_header("Hospital Operations Overview", "Live census, event throughput, and acuity distribution")

overview = get("/api/operations/overview")
if not overview:
    st.error("Cannot reach backend API. Start with: docker compose up -d")
    st.stop()

c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Active Patients", overview.get("active_patients", 0))
c2.metric("Total Events", f"{overview.get('total_events', 0):,}")
c3.metric("Critical Alerts", overview.get("critical_alerts", 0))
c4.metric("Warning Alerts", overview.get("warning_alerts", 0))
c5.metric("Units Active", overview.get("units_with_patients", 0))

st.divider()

left, right = st.columns(2)

with left:
    st.subheader("Event Throughput by Type")
    events_by_type = overview.get("events_by_type", {})
    if events_by_type:
        fig = px.bar(
            x=list(events_by_type.keys()),
            y=list(events_by_type.values()),
            labels={"x": "Event Type", "y": "Count"},
            color=list(events_by_type.keys()),
            color_discrete_sequence=px.colors.qualitative.Set2,
        )
        fig.update_layout(
            template="plotly_dark",
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            height=360,
            showlegend=False,
            margin=dict(l=20, r=20, t=30, b=20),
        )
        st.plotly_chart(fig, use_container_width=True)

with right:
    st.subheader("Patient Acuity Distribution")
    acuity = overview.get("acuity_distribution", {})
    if acuity:
        fig = go.Figure(
            data=[
                go.Pie(
                    labels=[f"Level {k}" for k in acuity.keys()],
                    values=list(acuity.values()),
                    hole=0.55,
                    marker_colors=["#10b981", "#22d3ee", "#6366f1", "#f59e0b", "#ef4444"],
                )
            ]
        )
        fig.update_layout(
            template="plotly_dark",
            paper_bgcolor="rgba(0,0,0,0)",
            height=360,
            margin=dict(l=20, r=20, t=30, b=20),
        )
        st.plotly_chart(fig, use_container_width=True)

st.subheader("Recent Stream Activity")
events = get("/api/monitoring/stream/events", {"limit": 50})
if events:
    import pandas as pd

    df = pd.DataFrame(
        [
            {
                "time": e.get("timestamp"),
                "type": e.get("event_type"),
                "patient": e.get("patient_id", "")[:8] + "...",
                "unit": e.get("payload", {}).get("unit_id", "-"),
            }
            for e in events[:50]
        ]
    )
    st.dataframe(df, use_container_width=True, hide_index=True)
