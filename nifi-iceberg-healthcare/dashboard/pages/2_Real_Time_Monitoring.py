import pandas as pd
import plotly.express as px
import streamlit as st

from api_client import get
from components.ui import apply_theme, page_header

st.set_page_config(page_title="Patient Monitoring", layout="wide")
apply_theme()
page_header("Real-Time Patient Monitoring", "Bedside vitals telemetry with critical threshold highlighting")

unit_filter = st.sidebar.selectbox(
    "Unit",
    ["All", "ER", "ICU", "MS", "CARD", "ONC"],
)
critical_only = st.sidebar.checkbox("Critical vitals only", value=False)
auto_refresh = st.sidebar.checkbox("Auto-refresh (3s)", value=True)

if auto_refresh:
    st.markdown('<meta http-equiv="refresh" content="3">', unsafe_allow_html=True)

params = {"limit": 150}
if unit_filter != "All":
    params["unit_id"] = unit_filter
if critical_only:
    params["critical_only"] = True

vitals = get("/api/monitoring/vitals/recent", params) or []

if not vitals:
    st.warning("Waiting for vitals data...")
    st.stop()

df = pd.DataFrame(vitals)

c1, c2, c3, c4 = st.columns(4)
c1.metric("Readings", len(df))
c2.metric("Critical", int(df["is_critical"].sum()) if "is_critical" in df.columns else 0)
c3.metric("Avg HR", f"{df['heart_rate_bpm'].mean():.0f}" if "heart_rate_bpm" in df.columns else "-")
c4.metric("Avg SpO2", f"{df['spo2_pct'].mean():.1f}%" if "spo2_pct" in df.columns else "-")

tab1, tab2, tab3 = st.tabs(["Vitals Grid", "Trend Charts", "Playback"])

with tab1:
    display_cols = [
        c
        for c in [
            "event_timestamp",
            "patient_id",
            "unit_id",
            "bed",
            "heart_rate_bpm",
            "spo2_pct",
            "systolic_bp",
            "diastolic_bp",
            "temperature_f",
            "is_critical",
        ]
        if c in df.columns
    ]
    styled = df[display_cols].copy()
    if "is_critical" in styled.columns:

        def highlight_critical(row):
            if row.get("is_critical"):
                return ["background-color: #7f1d1d; color: #fecaca"] * len(row)
            return [""] * len(row)

        st.dataframe(
            styled.style.apply(highlight_critical, axis=1),
            use_container_width=True,
            hide_index=True,
        )
    else:
        st.dataframe(styled, use_container_width=True, hide_index=True)

with tab2:
    if "heart_rate_bpm" in df.columns and len(df) > 1:
        df_plot = df.tail(80).reset_index(drop=True)
        df_plot["idx"] = range(len(df_plot))
        fig = px.line(
            df_plot,
            x="idx",
            y=["heart_rate_bpm", "respiratory_rate"] if "respiratory_rate" in df_plot.columns else ["heart_rate_bpm"],
            labels={"idx": "Recent readings", "value": "Value"},
        )
        fig.update_layout(template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", height=320)
        st.plotly_chart(fig, use_container_width=True)

        fig2 = px.scatter(
            df_plot,
            x="systolic_bp",
            y="diastolic_bp",
            color="is_critical" if "is_critical" in df_plot.columns else None,
            size=[8] * len(df_plot),
        )
        fig2.update_layout(template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", height=320)
        st.plotly_chart(fig2, use_container_width=True)

with tab3:
    playback_idx = st.slider("Historical playback position", 0, max(len(df) - 1, 0), len(df) - 1)
    row = df.iloc[playback_idx]
    st.json(row.to_dict())
