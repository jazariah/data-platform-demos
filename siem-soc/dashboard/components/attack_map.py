"""Attack map — Folium/Leaflet geo pins for firewall src_ip observations."""

from __future__ import annotations

import folium
import pandas as pd
from streamlit_folium import st_folium


COLOR_BY_SIGNAL = {
    "external_ingress": "#d03b3b",   # critical red
    "external_deny":    "#fab219",   # warning amber
    "benign_traffic":   "#199e70",   # aqua/green
}


def render(points: pd.DataFrame) -> None:
    """Render the attack map. Uses a dark Carto tile layer."""
    m = folium.Map(
        location=[20, 0],
        zoom_start=2,
        tiles="CartoDB dark_matter",
        attributionControl=False,
        zoomControl=False,
    )

    if not points.empty:
        for _, r in points.iterrows():
            sig = r.get("worst_signal") or "benign_traffic"
            color = COLOR_BY_SIGNAL.get(sig, "#3987e5")
            events = int(r.get("events", 1))
            # Radius scales with event count, capped for readability
            radius = min(4 + events / 4.0, 14)
            popup = (
                f"<b>{r['source_ip']}</b> ({r.get('src_country', '?')})<br>"
                f"{events} events · {sig}"
            )
            folium.CircleMarker(
                location=[r["src_lat"], r["src_lon"]],
                radius=radius,
                color=color,
                fill=True,
                fill_color=color,
                fill_opacity=0.65,
                weight=1.5,
                popup=folium.Popup(popup, max_width=220),
            ).add_to(m)

    st_folium(m, height=340, width=None, returned_objects=[])
