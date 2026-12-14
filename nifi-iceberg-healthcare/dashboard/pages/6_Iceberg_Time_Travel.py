import pandas as pd
import streamlit as st

from api_client import get
from components.ui import apply_theme, page_header

st.set_page_config(page_title="Iceberg Time Travel", layout="wide")
apply_theme()
page_header(
    "Iceberg Time Travel Viewer",
    "Query historical table snapshots — demonstrate ACID lakehouse semantics",
)

tables = get("/api/iceberg/tables") or []
table_names = [t["name"] for t in tables] if tables else [
    "patient_encounters",
    "patient_vitals",
    "medication_orders",
    "clinical_alerts",
    "patient_summary",
]

selected_table = st.selectbox("Iceberg table", table_names)

schema = get(f"/api/iceberg/tables/{selected_table}/schema")
if schema and "fields" in schema:
    with st.expander("Table schema", expanded=False):
        st.dataframe(pd.DataFrame(schema["fields"]), hide_index=True)
        st.caption(
            f"Snapshots: {schema.get('snapshot_count', 0)} · "
            f"Current snapshot: {schema.get('current_snapshot_id', 'N/A')}"
        )

snapshots = get(f"/api/iceberg/tables/{selected_table}/snapshots") or []

col1, col2 = st.columns(2)

with col1:
    st.subheader("Available Snapshots")
    if snapshots:
        snap_df = pd.DataFrame(snapshots)
        st.dataframe(snap_df, use_container_width=True, hide_index=True)
        snapshot_id = st.selectbox(
            "Snapshot ID for time travel",
            snap_df["snapshot_id"].tolist(),
        )
    else:
        st.info("No snapshots yet — data accumulates as the ingest service writes batches.")
        snapshot_id = st.number_input("Snapshot ID (manual)", value=0, step=1)

with col2:
    st.subheader("Current Data")
    current = get(f"/api/iceberg/tables/{selected_table}/data", {"limit": 50}) or []
    st.caption(f"{len(current)} rows (latest)")
    if current:
        st.dataframe(pd.DataFrame(current).head(20), use_container_width=True, hide_index=True)

if snapshots and st.button("Execute Time Travel Query", type="primary"):
    result = get(
        "/api/iceberg/time-travel",
        {"table_name": selected_table, "snapshot_id": int(snapshot_id), "limit": 100},
    )
    if result:
        rows = result.get("rows", [])
        st.success(f"Read snapshot {snapshot_id}: {len(rows)} rows")
        if rows:
            st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
        else:
            st.warning("Snapshot exists but contains no readable rows at this limit.")

st.divider()
st.markdown("**Schema evolution demo**")
st.code(
    "python iceberg/evolve_schema_example.py  # adds waveform_quality to patient_vitals",
    language="bash",
)
