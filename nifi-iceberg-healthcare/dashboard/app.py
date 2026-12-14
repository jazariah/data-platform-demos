import os

import streamlit as st

from components.ui import apply_theme

st.set_page_config(
    page_title="Hospital Command Center",
    page_icon="🏥",
    layout="wide",
    initial_sidebar_state="expanded",
)

apply_theme()

BACKEND = os.environ.get("BACKEND_URL", "http://localhost:8000")

with st.sidebar:
    st.markdown("# 🏥 Metro General")
    st.caption("NiFi + Iceberg Interoperability Demo")
    st.divider()
    st.markdown("**Data Pipeline**")
    st.code("Generator → NiFi → Iceberg → API", language=None)
    st.divider()
    st.markdown(f"Backend: `{BACKEND}`")
    if st.button("Refresh data"):
        st.cache_data.clear()
        st.rerun()

st.markdown(
    """
    <div style="text-align:center;padding:2rem 0">
        <p class="header-bar" style="font-size:2.5rem">Hospital Command Center</p>
        <p class="subheader">Real-time interoperability · Patient monitoring · Iceberg analytics</p>
    </div>
    """,
    unsafe_allow_html=True,
)

col1, col2, col3 = st.columns(3)
with col1:
    st.page_link("pages/1_Hospital_Operations.py", label="📊 Operations Overview", use_container_width=True)
with col2:
    st.page_link("pages/2_Real_Time_Monitoring.py", label="💓 Patient Monitoring", use_container_width=True)
with col3:
    st.page_link("pages/3_Clinical_Alerts.py", label="🚨 Clinical Alerts", use_container_width=True)

col4, col5, col6 = st.columns(3)
with col4:
    st.page_link("pages/4_Bed_Occupancy.py", label="🛏️ Bed Occupancy", use_container_width=True)
with col5:
    st.page_link("pages/5_Patient_Timeline.py", label="📋 Patient Timeline", use_container_width=True)
with col6:
    st.page_link("pages/6_Iceberg_Time_Travel.py", label="⏱️ Iceberg Time Travel", use_container_width=True)

st.info(
    "Select a page from the sidebar or above. Synthetic data streams continuously — "
    "no real PHI is used in this demo."
)
