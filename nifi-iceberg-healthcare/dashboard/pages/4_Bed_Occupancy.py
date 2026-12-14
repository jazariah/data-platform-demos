import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from api_client import get
from components.ui import apply_theme, page_header

st.set_page_config(page_title="Bed Occupancy", layout="wide")
apply_theme()
page_header("Bed Occupancy Analytics", "Capacity vs census by hospital unit")

data = get("/api/operations/bed-occupancy") or []
if not data:
    st.warning("No occupancy data available.")
    st.stop()

units = [d["unit_name"] for d in data]
occupied = [d["occupied"] for d in data]
available = [d["available"] for d in data]
capacity = [d["capacity"] for d in data]
pct = [d["occupancy_pct"] for d in data]

c1, c2, c3 = st.columns(3)
c1.metric("Total Capacity", sum(capacity))
c2.metric("Occupied Beds", sum(occupied))
c3.metric("Hospital Occupancy", f"{100 * sum(occupied) / sum(capacity):.1f}%")

fig = go.Figure()
fig.add_trace(go.Bar(name="Occupied", x=units, y=occupied, marker_color="#0ea5e9"))
fig.add_trace(go.Bar(name="Available", x=units, y=available, marker_color="#334155"))
fig.update_layout(
    barmode="stack",
    template="plotly_dark",
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="rgba(0,0,0,0)",
    height=400,
    legend=dict(orientation="h", y=1.1),
)
st.plotly_chart(fig, use_container_width=True)

fig2 = px.bar(
    x=units,
    y=pct,
    labels={"x": "Unit", "y": "Occupancy %"},
    color=pct,
    color_continuous_scale=["#10b981", "#f59e0b", "#ef4444"],
)
fig2.add_hline(y=85, line_dash="dash", line_color="#ef4444", annotation_text="High occupancy threshold")
fig2.update_layout(template="plotly_dark", paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", height=350, showlegend=False)
st.plotly_chart(fig2, use_container_width=True)

import pandas as pd

st.dataframe(pd.DataFrame(data), use_container_width=True, hide_index=True)
