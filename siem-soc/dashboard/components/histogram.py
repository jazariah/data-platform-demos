"""Events/min histogram — 30-min sliding window, stacked by source topic."""

from __future__ import annotations

import pandas as pd
import plotly.graph_objects as go
import streamlit as st


COLOR_BY_SOURCE = {
    "firewall": "#3987e5",   # blue
    "endpoint": "#d95926",   # orange
    "auth":     "#199e70",   # aqua
}


def render(rate: pd.DataFrame) -> None:
    if rate.empty:
        st.markdown(
            """<div class="soc-panel" style="text-align: center; color: var(--text-muted); padding: 2rem;">
            Building event history…
            </div>""",
            unsafe_allow_html=True,
        )
        return

    fig = go.Figure()

    for src in ("firewall", "endpoint", "auth"):
        sub = rate[rate["source_topic"] == src]
        if sub.empty:
            continue
        fig.add_trace(go.Bar(
            x=sub["bucket"],
            y=sub["events"],
            name=src,
            marker=dict(color=COLOR_BY_SOURCE.get(src, "#3987e5"),
                        line=dict(color="#1a1a19", width=1)),
            hovertemplate="<b>%{x|%H:%M:%S}</b><br>%{y} events<extra>" + src + "</extra>",
        ))

    fig.update_layout(
        barmode="stack",
        margin=dict(l=8, r=8, t=8, b=8),
        height=200,
        paper_bgcolor="#1a1a19",
        plot_bgcolor="#1a1a19",
        font=dict(
            family="system-ui, -apple-system, 'Segoe UI', sans-serif",
            color="#c3c2b7",
            size=11,
        ),
        legend=dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="right",
            x=1,
            bgcolor="rgba(0,0,0,0)",
        ),
        xaxis=dict(
            showgrid=False,
            zeroline=False,
            color="#898781",
            tickfont=dict(size=10),
        ),
        yaxis=dict(
            showgrid=True,
            gridcolor="#2c2c2a",
            zeroline=False,
            color="#898781",
            tickfont=dict(size=10),
        ),
        bargap=0.15,
    )

    st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
