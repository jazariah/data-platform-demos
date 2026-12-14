import streamlit as st

COMMAND_CENTER_CSS = """
<style>
    @import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500&display=swap');

    .stApp {
        background: linear-gradient(165deg, #0a0e17 0%, #111827 45%, #0f172a 100%);
    }

    [data-testid="stSidebar"] {
        background: linear-gradient(180deg, #0f172a 0%, #1e293b 100%);
        border-right: 1px solid #334155;
    }

    [data-testid="stSidebar"] .stMarkdown h1 {
        font-family: 'DM Sans', sans-serif;
        color: #38bdf8 !important;
        font-size: 1.1rem !important;
        letter-spacing: 0.05em;
        text-transform: uppercase;
    }

    h1, h2, h3 {
        font-family: 'DM Sans', sans-serif !important;
        color: #f1f5f9 !important;
    }

    p, label, .stMetric label {
        font-family: 'DM Sans', sans-serif;
        color: #94a3b8;
    }

    [data-testid="stMetricValue"] {
        font-family: 'JetBrains Mono', monospace !important;
        color: #e2e8f0 !important;
        font-size: 1.8rem !important;
    }

    .metric-card {
        background: linear-gradient(135deg, #1e293b 0%, #0f172a 100%);
        border: 1px solid #334155;
        border-radius: 12px;
        padding: 1.25rem 1.5rem;
        box-shadow: 0 4px 24px rgba(0,0,0,0.35);
        margin-bottom: 0.5rem;
    }

    .metric-card.critical {
        border-color: #ef4444;
        box-shadow: 0 0 20px rgba(239, 68, 68, 0.15);
    }

    .metric-card.warning {
        border-color: #f59e0b;
    }

    .metric-card.success {
        border-color: #10b981;
    }

    .status-pill {
        display: inline-block;
        padding: 0.2rem 0.65rem;
        border-radius: 999px;
        font-size: 0.72rem;
        font-weight: 600;
        text-transform: uppercase;
        letter-spacing: 0.04em;
    }

    .pill-critical { background: #7f1d1d; color: #fecaca; }
    .pill-warning { background: #78350f; color: #fde68a; }
    .pill-info { background: #1e3a5f; color: #bae6fd; }

    .header-bar {
        background: linear-gradient(90deg, #0ea5e9 0%, #6366f1 50%, #8b5cf6 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        font-size: 2rem;
        font-weight: 700;
        margin-bottom: 0.25rem;
    }

    .subheader {
        color: #64748b;
        font-size: 0.95rem;
        margin-bottom: 1.5rem;
    }

    div[data-testid="stDataFrame"] {
        border: 1px solid #334155;
        border-radius: 8px;
    }

    .stButton > button {
        background: linear-gradient(135deg, #0ea5e9, #6366f1);
        color: white;
        border: none;
        border-radius: 8px;
        font-weight: 600;
    }
</style>
"""


def apply_theme():
    st.markdown(COMMAND_CENTER_CSS, unsafe_allow_html=True)


def page_header(title: str, subtitle: str):
    st.markdown(f'<p class="header-bar">{title}</p>', unsafe_allow_html=True)
    st.markdown(f'<p class="subheader">{subtitle}</p>', unsafe_allow_html=True)


def metric_card(label: str, value: str | int, variant: str = ""):
    cls = f"metric-card {variant}".strip()
    st.markdown(
        f'<div class="{cls}"><div style="color:#64748b;font-size:0.75rem;text-transform:uppercase;letter-spacing:0.06em">{label}</div>'
        f'<div style="color:#f1f5f9;font-size:2rem;font-family:JetBrains Mono,monospace;font-weight:600">{value}</div></div>',
        unsafe_allow_html=True,
    )


def severity_pill(severity: str) -> str:
    mapping = {"critical": "pill-critical", "warning": "pill-warning", "info": "pill-info"}
    cls = mapping.get(severity, "pill-info")
    return f'<span class="status-pill {cls}">{severity}</span>'
