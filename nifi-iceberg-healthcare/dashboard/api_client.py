import os
from typing import Any

import httpx
import streamlit as st

BACKEND_URL = os.environ.get("BACKEND_URL", "http://localhost:8000")


@st.cache_data(ttl=2, show_spinner=False)
def get(path: str, params: dict | None = None) -> Any:
    try:
        with httpx.Client(timeout=15.0) as client:
            r = client.get(f"{BACKEND_URL}{path}", params=params or {})
            r.raise_for_status()
            return r.json()
    except Exception as e:
        st.session_state["api_error"] = str(e)
        return None


def post(path: str, params: dict | None = None) -> Any:
    try:
        with httpx.Client(timeout=15.0) as client:
            r = client.post(f"{BACKEND_URL}{path}", params=params or {})
            r.raise_for_status()
            return r.json()
    except Exception:
        return None
