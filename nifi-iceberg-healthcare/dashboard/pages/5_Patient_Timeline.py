import streamlit as st

from api_client import get
from components.ui import apply_theme, page_header

st.set_page_config(page_title="Patient Timeline", layout="wide")
apply_theme()
page_header("Patient Timeline Explorer", "Unified clinical event history per patient")

patients = get("/api/patients", {"limit": 200}) or []
if not patients:
    st.warning("No patients in pool.")
    st.stop()

options = {
    f"{p['last_name']}, {p['first_name']} · {p['bed']} ({p['mrn']})": p["patient_id"]
    for p in patients
}
selected_label = st.selectbox("Select patient", list(options.keys()))
patient_id = options[selected_label]

patient = next((p for p in patients if p["patient_id"] == patient_id), {})
col1, col2, col3, col4 = st.columns(4)
col1.metric("Unit", patient.get("unit_name", "-"))
col2.metric("Bed", patient.get("bed", "-"))
col3.metric("Acuity", patient.get("acuity", "-"))
col4.metric("Status", patient.get("status", "-"))

timeline = get(f"/api/patients/{patient_id}/timeline") or []

if not timeline:
    st.info("No timeline events yet for this patient.")
else:
    for event in timeline:
        with st.expander(f"{event.get('type', 'event')} — {event.get('timestamp', '')[:19]}", expanded=False):
            st.caption(f"Source: {event.get('source', 'unknown')}")
            st.write(event.get("summary", ""))

vitals = get(f"/api/patients/{patient_id}/vitals", {"limit": 30}) or []
if vitals:
    st.subheader("Recent Vitals")
    import pandas as pd

    st.dataframe(pd.DataFrame(vitals), use_container_width=True, hide_index=True)
