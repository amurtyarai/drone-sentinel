import html
import os

import altair as alt
import pandas as pd
import streamlit as st

try:
    for k, v in st.secrets.items():
        if isinstance(v, str):
            v = v.strip().strip("\"'").strip()
            os.environ[k] = v
            if v.startswith("AIza") and not os.environ.get("GEMINI_API_KEY"):
                os.environ["GEMINI_API_KEY"] = v   # key saved under a different secret name
except Exception:
    pass

from core import Monitor, RESTRICTED, STATUS, api_key, test_connection
from data import FRAMES

st.set_page_config(
    page_title="Drone Sentinel — Agentic AI Security Analyst",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded",
)

NAV_ITEMS = [
    ("Overview", ":material/space_dashboard:"),
    ("Live Surveillance", ":material/videocam:"),
    ("Object Tracking", ":material/radar:"),
    ("Security Alerts", ":material/gpp_maybe:"),
    ("Frame Explorer", ":material/manage_search:"),
    ("AI Security Assistant", ":material/smart_toy:"),
]

# Deterministic facility sector coordinates anchored to each patrol zone.
ZONE_COORDS = {
    "Main Gate": (37.4219, -122.0841, 0.22, 0.25),
    "East Gate": (37.4224, -122.0819, 0.84, 0.45),
    "Parking": (37.4215, -122.0835, 0.36, 0.56),
    "Garage": (37.4228, -122.0829, 0.58, 0.72),
    "Storage Area": (37.4232, -122.0838, 0.30, 0.82),
    "Server Room": (37.4226, -122.0833, 0.52, 0.42),
    "Back Fence": (37.4236, -122.0824, 0.76, 0.86),
}

SEVERITY_META = {
    "CRITICAL": ("High Priority · Critical", "High", "badge-critical", "#FF3B5C", 0),
    "HIGH": ("High Priority", "High", "badge-high", "#F97316", 1),
    "WARNING": ("Medium Priority · Warning", "Medium", "badge-warning", "#F59E0B", 2),
    "INFO": ("Low Priority · Info", "Low", "badge-info", "#38BDF8", 3),
}

DEFAULT_AI_PROMPTS = [
    "How many times did the blue truck enter?",
    "Why were security alerts triggered?",
    "What happened at the Main Gate?",
    "List all vehicle sightings and entries.",
]


def esc(value) -> str:
    return html.escape("" if value is None else str(value))


def inject_styles() -> None:
    st.markdown(
        """
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500;600&display=swap');

        :root {
            --bg-primary: #070B14;
            --bg-surface: #0D1424;
            --bg-card: #111A2E;
            --bg-card-hover: #16223B;
            --border-subtle: rgba(56, 189, 248, 0.16);
            --border-glow: rgba(0, 229, 255, 0.38);
            --accent-cyan: #00E5FF;
            --accent-blue: #3B82F6;
            --text-primary: #E2E8F0;
            --text-secondary: #94A3B8;
            --text-muted: #64748B;
            --crit: #FF3B5C;
            --high: #F97316;
            --warn: #F59E0B;
            --info: #38BDF8;
            --ok: #10B981;
        }

        html, body, [class*="css"] {
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
            color: var(--text-primary);
        }

        .stApp {
            background:
                radial-gradient(circle at 12% 8%, rgba(0, 229, 255, 0.08), transparent 34%),
                radial-gradient(circle at 88% 12%, rgba(59, 130, 246, 0.09), transparent 38%),
                linear-gradient(180deg, #060A12 0%, #09101E 100%);
        }

        section[data-testid="stSidebar"] {
            background: linear-gradient(180deg, #090F1D 0%, #070B14 100%);
            border-right: 1px solid var(--border-subtle);
        }

        section[data-testid="stSidebar"] .block-container {
            padding-top: 1.2rem;
        }

        .block-container {
            padding-top: 1.4rem;
            padding-bottom: 2.5rem;
            max-width: 1440px;
        }

        /* Sidebar Branding */
        .ds-brand {
            display: flex;
            align-items: center;
            gap: 12px;
            padding: 14px 14px;
            margin-bottom: 14px;
            background: linear-gradient(135deg, rgba(0, 229, 255, 0.10), rgba(37, 99, 235, 0.08));
            border: 1px solid rgba(0, 229, 255, 0.25);
            border-radius: 14px;
        }
        .ds-brand-title {
            font-size: 0.98rem;
            font-weight: 700;
            letter-spacing: 0.08em;
            color: #F8FAFC;
            line-height: 1.15;
        }
        .ds-brand-sub {
            font-size: 0.68rem;
            font-weight: 500;
            letter-spacing: 0.09em;
            text-transform: uppercase;
            color: var(--accent-cyan);
            margin-top: 2px;
        }

        /* Sidebar Navigation Buttons */
        section[data-testid="stSidebar"] div.stButton > button {
            justify-content: flex-start;
            border-radius: 10px;
            padding: 0.56rem 0.85rem;
            font-weight: 500;
            font-size: 0.88rem;
            border: 1px solid transparent;
            transition: all 0.18s ease;
        }
        section[data-testid="stSidebar"] div.stButton > button[kind="secondary"] {
            background: transparent;
            color: var(--text-secondary);
            border-color: transparent;
        }
        section[data-testid="stSidebar"] div.stButton > button[kind="secondary"]:hover {
            background: rgba(56, 189, 248, 0.08);
            color: #F8FAFC;
            border-color: rgba(56, 189, 248, 0.20);
        }
        section[data-testid="stSidebar"] div.stButton > button[kind="primary"] {
            background: linear-gradient(90deg, rgba(0, 229, 255, 0.18), rgba(59, 130, 246, 0.16));
            color: #FFFFFF;
            border: 1px solid rgba(0, 229, 255, 0.45);
            box-shadow: 0 0 18px rgba(0, 229, 255, 0.12);
        }

        .ds-sidebar-panel {
            margin-top: 16px;
            padding: 12px 14px;
            background: rgba(13, 20, 36, 0.9);
            border: 1px solid var(--border-subtle);
            border-radius: 12px;
            font-size: 0.78rem;
        }
        .ds-sidebar-row {
            display: flex;
            justify-content: space-between;
            align-items: center;
            padding: 4px 0;
            color: var(--text-secondary);
        }
        .ds-mono {
            font-family: 'JetBrains Mono', 'Consolas', monospace;
        }

        /* Page Header */
        .ds-header {
            display: flex;
            justify-content: space-between;
            align-items: flex-end;
            gap: 16px;
            padding: 18px 22px;
            margin-bottom: 18px;
            background: linear-gradient(135deg, rgba(17, 26, 46, 0.95), rgba(11, 18, 34, 0.95));
            border: 1px solid var(--border-subtle);
            border-radius: 14px;
            position: relative;
            overflow: hidden;
        }
        .ds-header::before {
            content: "";
            position: absolute;
            top: 0; left: 0; right: 0;
            height: 2px;
            background: linear-gradient(90deg, var(--accent-cyan), var(--accent-blue), transparent);
        }
        .ds-header-kicker {
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.70rem;
            letter-spacing: 0.14em;
            text-transform: uppercase;
            color: var(--accent-cyan);
            margin-bottom: 4px;
        }
        .ds-header-title {
            font-size: 1.55rem;
            font-weight: 700;
            color: #F8FAFC;
            line-height: 1.2;
            margin: 0;
        }
        .ds-header-sub {
            font-size: 0.88rem;
            color: var(--text-secondary);
            margin-top: 4px;
        }

        /* Status Pills & Badges */
        .ds-pill {
            display: inline-flex;
            align-items: center;
            gap: 7px;
            padding: 5px 12px;
            border-radius: 999px;
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.73rem;
            font-weight: 600;
            letter-spacing: 0.04em;
            white-space: nowrap;
        }
        .pill-online {
            background: rgba(16, 185, 129, 0.14);
            color: #34D399;
            border: 1px solid rgba(16, 185, 129, 0.35);
        }
        .pill-alert {
            background: rgba(255, 59, 92, 0.14);
            color: #FF6B84;
            border: 1px solid rgba(255, 59, 92, 0.38);
        }
        .pill-warn {
            background: rgba(245, 158, 11, 0.14);
            color: #FBBF24;
            border: 1px solid rgba(245, 158, 11, 0.38);
        }
        .pill-cyan {
            background: rgba(0, 229, 255, 0.12);
            color: var(--accent-cyan);
            border: 1px solid rgba(0, 229, 255, 0.32);
        }

        @keyframes pulseGlow {
            0%, 100% { opacity: 1; transform: scale(1); }
            50% { opacity: 0.45; transform: scale(0.85); }
        }
        .ds-dot {
            width: 8px;
            height: 8px;
            border-radius: 50%;
            display: inline-block;
            animation: pulseGlow 2.2s infinite ease-in-out;
        }

        /* KPI Cards */
        .ds-kpi {
            background: linear-gradient(160deg, rgba(17, 26, 46, 0.96), rgba(11, 18, 32, 0.96));
            border: 1px solid var(--border-subtle);
            border-radius: 14px;
            padding: 16px 18px;
            transition: border-color 0.2s ease, transform 0.2s ease;
            height: 100%;
        }
        .ds-kpi:hover {
            border-color: var(--border-glow);
            transform: translateY(-2px);
        }
        .ds-kpi-top {
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 10px;
        }
        .ds-kpi-label {
            font-size: 0.78rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.06em;
            color: var(--text-secondary);
        }
        .ds-kpi-value {
            font-family: 'JetBrains Mono', monospace;
            font-size: 2.0rem;
            font-weight: 700;
            color: #F8FAFC;
            line-height: 1.1;
        }
        .ds-kpi-foot {
            margin-top: 8px;
            font-size: 0.77rem;
            color: var(--text-secondary);
        }

        /* Generic Card & Section Headers */
        .ds-card {
            background: rgba(17, 26, 46, 0.88);
            border: 1px solid var(--border-subtle);
            border-radius: 14px;
            padding: 18px 20px;
            margin-bottom: 14px;
        }
        .ds-section-title {
            font-size: 0.96rem;
            font-weight: 600;
            color: #F8FAFC;
            letter-spacing: 0.02em;
            margin-bottom: 12px;
            display: flex;
            align-items: center;
            gap: 8px;
        }
        .ds-summary-banner {
            background: linear-gradient(90deg, rgba(0, 229, 255, 0.08), rgba(59, 130, 246, 0.06));
            border: 1px solid rgba(0, 229, 255, 0.26);
            border-left: 4px solid var(--accent-cyan);
            border-radius: 12px;
            padding: 14px 18px;
            margin-bottom: 18px;
        }
        .ds-summary-label {
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.70rem;
            text-transform: uppercase;
            letter-spacing: 0.11em;
            color: var(--accent-cyan);
            margin-bottom: 4px;
        }

        /* Timeline Rows */
        .ds-timeline-item {
            display: flex;
            gap: 12px;
            padding: 10px 12px;
            margin-bottom: 8px;
            background: rgba(11, 18, 34, 0.78);
            border: 1px solid rgba(148, 163, 184, 0.12);
            border-radius: 10px;
            transition: border-color 0.18s ease;
        }
        .ds-timeline-item:hover {
            border-color: rgba(0, 229, 255, 0.28);
        }
        .ds-tl-bar {
            width: 3px;
            border-radius: 3px;
            flex-shrink: 0;
        }
        .ds-tl-meta {
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.74rem;
            color: var(--text-secondary);
            margin-bottom: 3px;
        }
        .ds-tl-desc {
            font-size: 0.87rem;
            color: #F1F5F9;
        }

        /* Badges */
        .ds-badge {
            display: inline-block;
            padding: 2px 9px;
            border-radius: 999px;
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.70rem;
            font-weight: 600;
            letter-spacing: 0.03em;
        }
        .badge-critical { background: rgba(255, 59, 92, 0.16); color: #FF6B84; border: 1px solid rgba(255, 59, 92, 0.40); }
        .badge-high { background: rgba(249, 115, 22, 0.16); color: #FB923C; border: 1px solid rgba(249, 115, 22, 0.40); }
        .badge-warning { background: rgba(245, 158, 11, 0.16); color: #FBBF24; border: 1px solid rgba(245, 158, 11, 0.40); }
        .badge-info { background: rgba(56, 189, 248, 0.14); color: #38BDF8; border: 1px solid rgba(56, 189, 248, 0.35); }
        .badge-tag { background: rgba(0, 229, 255, 0.10); color: #67E8F9; border: 1px solid rgba(0, 229, 255, 0.25); }
        .badge-ok { background: rgba(16, 185, 129, 0.14); color: #34D399; border: 1px solid rgba(16, 185, 129, 0.35); }

        /* Alert Cards */
        .ds-alert-card {
            background: rgba(15, 23, 42, 0.94);
            border: 1px solid rgba(148, 163, 184, 0.15);
            border-radius: 13px;
            padding: 15px 18px;
            margin-bottom: 12px;
        }
        .ds-alert-head {
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 8px;
            margin-bottom: 8px;
        }
        .ds-alert-title {
            font-size: 1.0rem;
            font-weight: 600;
            color: #F8FAFC;
        }
        .ds-alert-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(210px, 1fr));
            gap: 10px;
            margin-top: 10px;
            padding-top: 10px;
            border-top: 1px solid rgba(148, 163, 184, 0.12);
            font-size: 0.82rem;
            color: var(--text-secondary);
        }

        /* Tactical HUD Frame Preview */
        .ds-hud {
            position: relative;
            background:
                linear-gradient(rgba(0, 229, 255, 0.03) 1px, transparent 1px),
                linear-gradient(90deg, rgba(0, 229, 255, 0.03) 1px, transparent 1px),
                radial-gradient(circle at 50% 45%, rgba(0, 229, 255, 0.09), rgba(7, 11, 20, 0.98) 70%);
            background-size: 26px 26px, 26px 26px, 100% 100%;
            border: 1px solid rgba(0, 229, 255, 0.30);
            border-radius: 14px;
            padding: 20px 22px;
            min-height: 245px;
            display: flex;
            flex-direction: column;
            justify-content: space-between;
        }
        .ds-hud-top {
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 8px;
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.75rem;
            color: var(--accent-cyan);
        }
        .ds-hud-center {
            margin: 18px 0;
            padding: 16px 18px;
            background: rgba(7, 11, 20, 0.72);
            border: 1px solid rgba(56, 189, 248, 0.22);
            border-radius: 10px;
        }
        .ds-hud-obs {
            font-size: 1.08rem;
            font-weight: 500;
            color: #F8FAFC;
            line-height: 1.45;
        }
        .ds-hud-bottom {
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 8px;
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.73rem;
            color: var(--text-secondary);
        }

        /* Clean up DataFrame and chat containers */
        div[data-testid="stDataFrame"] {
            border: 1px solid var(--border-subtle);
            border-radius: 12px;
            overflow: hidden;
        }
        div[data-testid="stMetric"] {
            background: rgba(17, 26, 46, 0.85);
            border: 1px solid var(--border-subtle);
            border-radius: 12px;
            padding: 12px 14px;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def init_state() -> Monitor:
    if "m" not in st.session_state:
        st.session_state.m = Monitor()
        with st.spinner("Initializing Drone Sentinel patrol index..."):
            for frame in FRAMES:
                st.session_state.m.add(*frame)
        st.session_state.summary = st.session_state.m.summary()
    if "nav" not in st.session_state:
        st.session_state.nav = "Overview"
    if "chat_history" not in st.session_state:
        st.session_state.chat_history = []
    if "live_idx" not in st.session_state:
        st.session_state.live_idx = max(len(FRAMES) - 1, 0)
    return st.session_state.m


def load_snapshot(m: Monitor):
    frames = m.rows("SELECT * FROM frames ORDER BY ts, id")
    objects = m.rows(
        """
        SELECT o.*, f.ts, f.zone, f.altitude, f.description, f.engine
        FROM objects o
        JOIN frames f ON f.id = o.frame_id
        ORDER BY f.ts, o.frame_id
        """
    )
    alerts = m.alerts()
    return frames, objects, alerts


def get_sector_telemetry(zone: str):
    if zone in ZONE_COORDS:
        lat, lon, gx, gy = ZONE_COORDS[zone]
        return f"{lat:.4f}° N", f"{abs(lon):.4f}° W", gx, gy, True
    return "Sector Unmapped", "Sector Unmapped", 0.5, 0.5, False


def configure_chart(chart: alt.Chart) -> alt.Chart:
    return (
        chart.configure(background="transparent")
        .configure_view(strokeOpacity=0)
        .configure_axis(
            labelColor="#94A3B8",
            titleColor="#CBD5E1",
            gridColor="rgba(148, 163, 184, 0.12)",
            domainColor="rgba(148, 163, 184, 0.22)",
            tickColor="rgba(148, 163, 184, 0.22)",
            labelFont="Inter, sans-serif",
            titleFont="Inter, sans-serif",
        )
        .configure_legend(
            labelColor="#CBD5E1",
            titleColor="#E2E8F0",
        )
    )


def render_header(kicker: str, title: str, subtitle: str, status_pill_html: str) -> None:
    st.markdown(
        f"""
        <div class="ds-header">
            <div>
                <div class="ds-header-kicker">{esc(kicker)}</div>
                <h1 class="ds-header-title">{esc(title)}</h1>
                <div class="ds-header-sub">{esc(subtitle)}</div>
            </div>
            <div>{status_pill_html}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_kpi_card(label: str, value, foot: str, accent: str = "#00E5FF") -> None:
    st.markdown(
        f"""
        <div class="ds-kpi" style="border-top: 2px solid {accent};">
            <div class="ds-kpi-top">
                <span class="ds-kpi-label">{esc(label)}</span>
                <span class="ds-dot" style="background:{accent};"></span>
            </div>
            <div class="ds-kpi-value">{esc(value)}</div>
            <div class="ds-kpi-foot">{esc(foot)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_alert_card(alert: dict, frame_map: dict[int, dict]) -> None:
    label, _, badge_cls, color, _ = SEVERITY_META.get(
        alert["severity"], ("Alert", "Medium", "badge-info", "#38BDF8", 9)
    )
    frame = frame_map.get(alert["frame_id"])
    frame_desc = frame["description"] if frame else "Frame record unavailable"
    frame_alt = f"{frame['altitude']:.0f} m" if frame else "—"
    frame_engine = frame["engine"].upper() if frame else "—"

    st.markdown(
        f"""
        <div class="ds-alert-card" style="border-left: 4px solid {color};">
            <div class="ds-alert-head">
                <div>
                    <span class="ds-badge {badge_cls}">{esc(label)}</span>
                    <span class="ds-alert-title" style="margin-left:10px;">{esc(alert['rule'])}</span>
                </div>
                <div class="ds-mono" style="font-size:0.76rem; color:#94A3B8;">
                    {esc(alert['ts'])} &nbsp;·&nbsp; {esc(alert['zone'])} &nbsp;·&nbsp; Frame #{esc(alert['frame_id'])}
                </div>
            </div>
            <div style="font-size:0.90rem; color:#E2E8F0; margin-top:4px;">
                <strong>Trigger Reason:</strong> {esc(alert['reason'])}
            </div>
            <div style="font-size:0.84rem; color:#67E8F9; margin-top:4px;">
                <strong>Recommended Response:</strong> {esc(alert['action'])}
            </div>
            <div class="ds-alert-grid">
                <div><span style="color:#64748B;">Associated Observation:</span><br>{esc(frame_desc)}</div>
                <div><span style="color:#64748B;">Frame Telemetry:</span><br><span class="ds-mono">Alt {esc(frame_alt)} · Parser {esc(frame_engine)}</span></div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_sidebar(frames: list[dict], alerts: list[dict]) -> str:
    ai_frames = sum(1 for f in frames if f["engine"] == "llm")
    total_frames = len(frames)
    high_alerts = sum(1 for a in alerts if a["severity"] in ("CRITICAL", "HIGH"))
    engine_label = "Gemini LLM" if ai_frames > 0 else ("Keyword Fallback (Gemini error)" if api_key() else "Keyword Fallback (no key)")
    engine_color = "#10B981" if ai_frames > 0 else "#F59E0B"

    with st.sidebar:
        st.markdown(
            """
            <div class="ds-brand">
                <svg width="36" height="36" viewBox="0 0 36 36" fill="none" xmlns="http://www.w3.org/2000/svg">
                    <rect x="1" y="1" width="34" height="34" rx="10" fill="#0B1324" stroke="#00E5FF" stroke-opacity="0.45"/>
                    <circle cx="18" cy="18" r="9" stroke="#00E5FF" stroke-width="1.5" stroke-dasharray="3 2"/>
                    <circle cx="18" cy="18" r="3.5" fill="#00E5FF"/>
                    <path d="M8 10L13 13M28 10L23 13M8 26L13 23M28 26L23 23" stroke="#38BDF8" stroke-width="1.6" stroke-linecap="round"/>
                </svg>
                <div>
                    <div class="ds-brand-title">DRONE SENTINEL</div>
                    <div class="ds-brand-sub">Agentic AI Security</div>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        for label, icon in NAV_ITEMS:
            btn_type = "primary" if st.session_state.nav == label else "secondary"
            if st.button(label, key=f"nav_{label}", icon=icon, type=btn_type, width="stretch"):
                st.session_state.nav = label
                st.rerun()

        window_str = f"{frames[0]['ts'][5:]} → {frames[-1]['ts'][5:]}" if frames else "No frames"
        st.markdown(
            f"""
            <div class="ds-sidebar-panel">
                <div style="font-family:'JetBrains Mono',monospace; font-size:0.68rem; text-transform:uppercase; letter-spacing:0.1em; color:#00E5FF; margin-bottom:8px;">
                    Command Telemetry
                </div>
                <div class="ds-sidebar-row">
                    <span>Parser Engine</span>
                    <span class="ds-mono" style="color:{engine_color}; font-weight:600;">{esc(engine_label)}</span>
                </div>
                <div class="ds-sidebar-row">
                    <span>AI-parsed frames</span>
                    <span class="ds-mono" style="color:#F8FAFC;">{ai_frames} / {total_frames}</span>
                </div>
                <div class="ds-sidebar-row">
                    <span>High-priority alerts</span>
                    <span class="ds-mono" style="color:{'#FF6B84' if high_alerts else '#34D399'};">{high_alerts}</span>
                </div>
                <div class="ds-sidebar-row">
                    <span>Patrol Window</span>
                    <span class="ds-mono" style="color:#CBD5E1; font-size:0.72rem;">{esc(window_str)}</span>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if st.button("Test Gemini connection", icon=":material/bolt:", width="stretch"):
            ok, msg = test_connection()
            (st.success if ok else st.error)(msg)
        if st.button("Re-run patrol with Gemini", icon=":material/refresh:", width="stretch"):
            for k in ("m", "summary", "chat_history", "live_idx"):
                st.session_state.pop(k, None)
            st.rerun()

    return st.session_state.nav


def render_overview(m: Monitor, frames: list[dict], objects: list[dict], alerts: list[dict]) -> None:
    ai_frames = sum(1 for f in frames if f["engine"] == "llm")
    kw_frames = len(frames) - ai_frames
    people_count = sum(1 for o in objects if o["category"] == "person")
    vehicle_count = sum(1 for o in objects if o["category"] == "vehicle")
    high_count = sum(1 for a in alerts if a["severity"] in ("CRITICAL", "HIGH"))
    med_count = sum(1 for a in alerts if a["severity"] == "WARNING")
    low_count = sum(1 for a in alerts if a["severity"] == "INFO")

    latest = frames[-1] if frames else None
    has_critical = any(a["severity"] == "CRITICAL" for a in alerts)
    status_pill = (
        '<span class="ds-pill pill-alert"><span class="ds-dot" style="background:#FF3B5C;"></span>CRITICAL ALERT ACTIVE</span>'
        if has_critical
        else '<span class="ds-pill pill-online"><span class="ds-dot" style="background:#10B981;"></span>PATROL NOMINAL</span>'
    )

    render_header(
        "COMMAND OVERVIEW // PATROL OPERATIONS",
        "Drone Sentinel — Agentic AI Security Analyst",
        "Real-time situational awareness across indexed aerial observations, entity tracking, and deterministic alert rules.",
        status_pill,
    )

    if ai_frames > 0:
        st.success(f"Gemini LLM active: {ai_frames} of {len(frames)} frames parsed by Gemini.")
    elif api_key():
        st.error("Gemini key found but calls are failing, so the keyword fallback is running. " + (STATUS["error"] or "Click Test Gemini connection in the sidebar."))
    else:
        st.warning("No Gemini key found, so the keyword fallback is running. Add GEMINI_API_KEY under the app secrets.")

    st.markdown(
        f"""
        <div class="ds-summary-banner">
            <div class="ds-summary-label">Automated Patrol Intelligence Brief</div>
            <div style="font-size:0.95rem; color:#F1F5F9; line-height:1.45;">{esc(st.session_state.summary)}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    c1, c2, c3, c4 = st.columns(4)
    with c1:
        render_kpi_card("Total Frames Processed", len(frames), f"{ai_frames} AI-parsed · {kw_frames} keyword", "#00E5FF")
    with c2:
        render_kpi_card("Total People Detected", people_count, "Indexed person sightings across zones", "#38BDF8")
    with c3:
        render_kpi_card("Total Vehicles Detected", vehicle_count, "Tracked trucks, vans, SUVs & sedans", "#3B82F6")
    with c4:
        render_kpi_card(
            "Active Security Alerts",
            len(alerts),
            f"{high_count} high · {med_count} medium · {low_count} low",
            "#FF3B5C" if high_count else "#F59E0B",
        )

    st.markdown("<div style='height:14px;'></div>", unsafe_allow_html=True)

    # Drone System Status Row
    st.markdown('<div class="ds-section-title">Drone System Status & Parser Telemetry</div>', unsafe_allow_html=True)
    s1, s2, s3, s4 = st.columns(4)
    s1.metric("Current Patrol Zone", latest["zone"] if latest else "—")
    s2.metric("Latest Altitude", f"{latest['altitude']:.0f} m" if latest else "—", "Below 10 m limit" if latest and latest["altitude"] < 10 else "Nominal")
    s3.metric("AI-parsed frames", ai_frames, "Gemini active" if ai_frames > 0 else "Set GEMINI_API_KEY")
    s4.metric("Restricted Zones Watched", len(RESTRICTED), ", ".join(sorted(RESTRICTED)))

    st.markdown("<div style='height:14px;'></div>", unsafe_allow_html=True)

    # Recent Activity Timeline + Object Detection Analytics
    left, right = st.columns([1.08, 1.0], gap="large")

    with left:
        st.markdown('<div class="ds-section-title">Recent Activity Timeline</div>', unsafe_allow_html=True)
        alert_by_frame = {}
        for a in alerts:
            alert_by_frame.setdefault(a["frame_id"], []).append(a)

        objs_by_frame = {}
        for o in objects:
            objs_by_frame.setdefault(o["frame_id"], []).append(o)

        timeline_html = []
        for f in reversed(frames[-10:]):
            f_alerts = alert_by_frame.get(f["id"], [])
            f_objs = objs_by_frame.get(f["id"], [])
            bar_color = "#00E5FF"
            alert_badge = ""
            if f_alerts:
                top_sev = min(f_alerts, key=lambda x: SEVERITY_META[x["severity"]][4])["severity"]
                _, _, b_cls, bar_color, _ = SEVERITY_META[top_sev]
                alert_badge = f' <span class="ds-badge {b_cls}">{esc(f_alerts[0]["rule"])}</span>'

            obj_tags = " ".join(
                f'<span class="ds-badge badge-tag">{esc((o["color"] + " " if o["color"] else "") + (o["kind"] or o["category"]))} · {esc(o["activity"])}</span>'
                for o in f_objs
            )
            timeline_html.append(
                f"""
                <div class="ds-timeline-item">
                    <div class="ds-tl-bar" style="background:{bar_color};"></div>
                    <div style="flex:1;">
                        <div class="ds-tl-meta">
                            Frame #{f['id']} &nbsp;·&nbsp; {esc(f['ts'])} &nbsp;·&nbsp; {esc(f['zone'])} &nbsp;·&nbsp; {f['altitude']:.0f} m {alert_badge}
                        </div>
                        <div class="ds-tl-desc">{esc(f['description'])}</div>
                        <div style="margin-top:5px;">{obj_tags}</div>
                    </div>
                </div>
                """
            )
        st.markdown("".join(timeline_html), unsafe_allow_html=True)

    with right:
        st.markdown('<div class="ds-section-title">Object Detection Analytics</div>', unsafe_allow_html=True)
        if objects:
            obj_df = pd.DataFrame(objects)
            kind_counts = (
                obj_df.assign(label=obj_df["kind"].fillna(obj_df["category"]))
                .groupby(["label", "category"], as_index=False)
                .size()
                .rename(columns={"size": "Detections"})
            )
            kind_chart = (
                alt.Chart(kind_counts)
                .mark_bar(cornerRadiusTopRight=6, cornerRadiusBottomRight=6, size=20)
                .encode(
                    x=alt.X("Detections:Q", title="Indexed Detections"),
                    y=alt.Y("label:N", sort="-x", title=None),
                    color=alt.Color(
                        "category:N",
                        scale=alt.Scale(
                            domain=["person", "vehicle", "animal"],
                            range=["#00E5FF", "#3B82F6", "#10B981"],
                        ),
                        legend=alt.Legend(title="Category", orient="top"),
                    ),
                    tooltip=["label", "category", "Detections"],
                )
                .properties(height=220, title="Detections by Object Type")
            )
            st.altair_chart(configure_chart(kind_chart), width="stretch", theme=None)

        zone_df = pd.DataFrame(frames).groupby("zone", as_index=False).size().rename(columns={"size": "Frames"})
        zone_chart = (
            alt.Chart(zone_df)
            .mark_bar(cornerRadiusTopLeft=6, cornerRadiusTopRight=6, color="#00E5FF", opacity=0.88)
            .encode(
                x=alt.X("zone:N", sort="-y", title=None),
                y=alt.Y("Frames:Q", title="Processed Frames"),
                tooltip=["zone", "Frames"],
            )
            .properties(height=210, title="Surveillance Coverage by Zone")
        )
        st.altair_chart(configure_chart(zone_chart), width="stretch", theme=None)


def render_live_surveillance(m: Monitor, frames: list[dict], objects: list[dict], alerts: list[dict]) -> None:
    if not frames:
        st.warning("No frames indexed yet.")
        return

    st.session_state.live_idx = min(max(st.session_state.live_idx, 0), len(frames) - 1)
    selected = frames[st.session_state.live_idx]
    frame_alerts = [a for a in alerts if a["frame_id"] == selected["id"]]
    frame_objs = [o for o in objects if o["frame_id"] == selected["id"]]

    is_restricted = selected["zone"] in RESTRICTED
    low_alt = selected["altitude"] < 10
    if any(a["severity"] in ("CRITICAL", "HIGH") for a in frame_alerts):
        mon_pill = '<span class="ds-pill pill-alert"><span class="ds-dot" style="background:#FF3B5C;"></span>THREAT DETECTED</span>'
        mon_status = "ALERT TRIGGERED"
    elif low_alt:
        mon_pill = '<span class="ds-pill pill-warn"><span class="ds-dot" style="background:#F59E0B;"></span>LOW ALTITUDE</span>'
        mon_status = "ALTITUDE WARNING"
    else:
        mon_pill = '<span class="ds-pill pill-online"><span class="ds-dot" style="background:#10B981;"></span>MONITORING ACTIVE</span>'
        mon_status = "NOMINAL PATROL"

    render_header(
        "LIVE SURVEILLANCE // TACTICAL FEED & TELEMETRY",
        "Drone Feed Preview & Telemetry HUD",
        "Inspect processed patrol frames, sector telemetry coordinates, and ingest new live camera observations.",
        mon_pill,
    )

    # Frame navigation bar
    nav_c1, nav_c2, nav_c3, nav_c4 = st.columns([3.2, 0.9, 0.9, 1.0])
    frame_labels = [f"Frame #{f['id']} · {f['ts']} · {f['zone']}" for f in frames]
    with nav_c1:
        chosen_label = st.selectbox(
            "Select Telemetry Frame",
            frame_labels,
            index=st.session_state.live_idx,
            label_visibility="collapsed",
        )
        chosen_idx = frame_labels.index(chosen_label)
        if chosen_idx != st.session_state.live_idx:
            st.session_state.live_idx = chosen_idx
            st.rerun()
    with nav_c2:
        if st.button("Previous", icon=":material/chevron_left:", width="stretch", disabled=st.session_state.live_idx <= 0):
            st.session_state.live_idx -= 1
            st.rerun()
    with nav_c3:
        if st.button("Next", icon=":material/chevron_right:", width="stretch", disabled=st.session_state.live_idx >= len(frames) - 1):
            st.session_state.live_idx += 1
            st.rerun()
    with nav_c4:
        if st.button("Latest", icon=":material/skip_next:", type="primary", width="stretch"):
            st.session_state.live_idx = len(frames) - 1
            st.rerun()

    lat_str, lon_str, _, _, is_mapped = get_sector_telemetry(selected["zone"])

    # Main HUD + Telemetry Grid
    hud_col, tel_col = st.columns([1.45, 1.0], gap="large")

    with hud_col:
        obj_badges = " ".join(
            f'<span class="ds-badge badge-tag">{esc((o["color"] + " " if o["color"] else "") + (o["kind"] or o["category"]))} · {esc(o["activity"])}'
            + (f' · {esc(o["identity"])}' if o["identity"] else "")
            + "</span>"
            for o in frame_objs
        ) or '<span class="ds-badge badge-ok">No Objects Indexed</span>'

        alert_banner = ""
        if frame_alerts:
            alert_lines = " | ".join(f"{a['severity']}: {a['rule']}" for a in frame_alerts)
            alert_banner = f'<div style="margin-top:10px;"><span class="ds-badge badge-critical">{esc(alert_lines)}</span></div>'

        restricted_tag = '<span class="ds-badge badge-high">RESTRICTED SECTOR</span>' if is_restricted else '<span class="ds-badge badge-info">PERIMETER SECTOR</span>'

        st.markdown(
            f"""
            <div class="ds-hud">
                <div class="ds-hud-top">
                    <span>CAM-01 // FRAME #{selected['id']:03d} &nbsp;·&nbsp; {esc(selected['ts'])}</span>
                    <span>{restricted_tag}</span>
                </div>
                <div class="ds-hud-center">
                    <div style="font-family:'JetBrains Mono',monospace; font-size:0.70rem; color:#00E5FF; letter-spacing:0.1em; text-transform:uppercase; margin-bottom:6px;">
                        Optical Sensor Observation
                    </div>
                    <div class="ds-hud-obs">“{esc(selected['description'])}”</div>
                    <div style="margin-top:12px;">{obj_badges}</div>
                    {alert_banner}
                </div>
                <div class="ds-hud-bottom">
                    <span>SECTOR: {esc(selected['zone']).upper()}</span>
                    <span>ALTITUDE: {selected['altitude']:.1f} M</span>
                    <span>PARSER: {esc(selected['engine']).upper()}</span>
                    <span>STATUS: {esc(mon_status)}</span>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        # Sector Radar Plot using real zone presence & alerts
        st.markdown("<div style='height:12px;'></div>", unsafe_allow_html=True)
        zone_rows = []
        alert_zones = {a["zone"] for a in alerts}
        for z_name, (_, _, gx, gy) in ZONE_COORDS.items():
            z_frames = sum(1 for f in frames if f["zone"] == z_name)
            state = "Active Drone" if z_name == selected["zone"] else ("Alert Zone" if z_name in alert_zones else "Monitored")
            zone_rows.append({"Zone": z_name, "X": gx, "Y": gy, "Frames": z_frames, "State": state})
        radar_df = pd.DataFrame(zone_rows)
        radar_chart = (
            alt.Chart(radar_df)
            .mark_circle(size=320, opacity=0.92, stroke="#E2E8F0", strokeWidth=1.5)
            .encode(
                x=alt.X("X:Q", scale=alt.Scale(domain=[0, 1]), axis=alt.Axis(title="Perimeter West → East", labels=False, ticks=False)),
                y=alt.Y("Y:Q", scale=alt.Scale(domain=[0, 1]), axis=alt.Axis(title="Perimeter South → North", labels=False, ticks=False)),
                color=alt.Color(
                    "State:N",
                    scale=alt.Scale(
                        domain=["Active Drone", "Alert Zone", "Monitored"],
                        range=["#00E5FF", "#FF3B5C", "#3B82F6"],
                    ),
                    legend=alt.Legend(orient="top", title=None),
                ),
                tooltip=["Zone", "State", "Frames"],
            )
        )
        labels = radar_chart.mark_text(dy=-16, color="#E2E8F0", fontSize=11).encode(text="Zone:N")
        st.altair_chart(configure_chart((radar_chart + labels).properties(height=230, title="Facility Sector Waypoint Overlay")), width="stretch", theme=None)

    with tel_col:
        st.markdown('<div class="ds-section-title">Drone Telemetry Readout</div>', unsafe_allow_html=True)
        t1, t2 = st.columns(2)
        t1.metric("Altitude", f"{selected['altitude']:.1f} m", "Low (<10 m)" if low_alt else "Safe (>10 m)")
        t2.metric("Monitoring Status", mon_status)
        t3, t4 = st.columns(2)
        t3.metric("Latitude (Sector)", lat_str, "Zone anchor" if is_mapped else "Custom zone")
        t4.metric("Longitude (Sector)", lon_str, selected["zone"])
        t5, t6 = st.columns(2)
        t5.metric("Parser Engine", selected["engine"].upper())
        t6.metric("Indexed Objects", len(frame_objs))

        st.markdown('<div class="ds-section-title" style="margin-top:12px;">Processed Frame Information</div>', unsafe_allow_html=True)
        if frame_objs:
            f_obj_df = pd.DataFrame(frame_objs)[["category", "kind", "color", "model", "plate", "activity", "identity"]]
            st.dataframe(f_obj_df, hide_index=True, width="stretch")
        else:
            st.info("No foreground objects extracted from this frame.")

    # Live Frame Ingestion Form (preserving original 'Send a frame' capability)
    st.markdown("<div style='height:10px;'></div>", unsafe_allow_html=True)
    with st.expander("Ingest New Drone Frame (Live Pipeline Test)", expanded=False):
        with st.form("ingest_frame_form"):
            fc1, fc2, fc3 = st.columns([1.1, 1.2, 0.8])
            ts = fc1.text_input("Time (YYYY-MM-DD HH:MM)", "2026-12-12 00:15")
            zone_choices = sorted(set(["Main Gate", "East Gate", "Garage", "Parking", "Storage Area", "Server Room", "Back Fence"] + [f["zone"] for f in frames]))
            z = fc2.selectbox("Drone location", zone_choices)
            alt_val = fc3.number_input("Altitude (m)", 0, 120, 30)
            text = st.text_input("What the camera sees", "A person climbs the fence.")
            if st.form_submit_button("Process frame", type="primary", icon=":material/send:"):
                try:
                    pd.to_datetime(ts, format="%Y-%m-%d %H:%M")
                    m.add(ts, z, alt_val, text)
                    st.session_state.summary = m.summary()
                    st.session_state.live_idx = len(m.rows("SELECT id FROM frames")) - 1
                    st.rerun()
                except ValueError:
                    st.error("Use the time format YYYY-MM-DD HH:MM.")


def render_object_tracking(objects: list[dict]) -> None:
    render_header(
        "OBJECT TRACKING // ENTITY INTELLIGENCE",
        "People, Vehicle & Appearance History",
        "Track indexed subjects across zones, verify plate vs. probable vehicle identities, and monitor entry/exit counts.",
        f'<span class="ds-pill pill-cyan">{len(objects)} TOTAL SIGHTINGS</span>',
    )

    if not objects:
        st.info("No objects have been indexed yet.")
        return

    df = pd.DataFrame(objects)
    df["display_id"] = df.apply(
        lambda r: r["identity"]
        if pd.notna(r["identity"]) and r["identity"]
        else f"{(r['color'] + ' ') if pd.notna(r['color']) and r['color'] else ''}{r['kind'] or r['category']} (unidentified)",
        axis=1,
    )

    total_entries = int((df["activity"] == "entering").sum())
    total_exits = int((df["activity"] == "leaving").sum())
    people_total = int((df["category"] == "person").sum())
    vehicle_total = int((df["category"] == "vehicle").sum())

    k1, k2, k3, k4 = st.columns(4)
    with k1:
        render_kpi_card("People Sightings", people_total, "Tracked person observations", "#00E5FF")
    with k2:
        render_kpi_card("Vehicle Sightings", vehicle_total, "Plate & color+model matches", "#3B82F6")
    with k3:
        render_kpi_card("Total Entries", total_entries, "Activity classified as entering", "#10B981")
    with k4:
        render_kpi_card("Total Exits", total_exits, "Activity classified as leaving", "#F59E0B")

    st.markdown("<div style='height:14px;'></div>", unsafe_allow_html=True)

    # Filters
    f1, f2, f3, f4, f5 = st.columns(5)
    cat_opt = f1.selectbox("Category", ["All"] + sorted(df["category"].dropna().unique().tolist()))
    kind_opt = f2.selectbox("Object Kind", ["All"] + sorted(df["kind"].dropna().unique().tolist()))
    color_opt = f3.selectbox("Color", ["All"] + sorted(df["color"].dropna().unique().tolist()))
    zone_opt = f4.selectbox("Zone", ["All"] + sorted(df["zone"].dropna().unique().tolist()))
    act_opt = f5.selectbox("Activity", ["All"] + sorted(df["activity"].dropna().unique().tolist()))
    search_q = st.text_input("Search identity, plate, model, or description", placeholder="e.g., Ford F150, plate, hoodie, Storage Area...")

    filtered = df.copy()
    if cat_opt != "All":
        filtered = filtered[filtered["category"] == cat_opt]
    if kind_opt != "All":
        filtered = filtered[filtered["kind"] == kind_opt]
    if color_opt != "All":
        filtered = filtered[filtered["color"] == color_opt]
    if zone_opt != "All":
        filtered = filtered[filtered["zone"] == zone_opt]
    if act_opt != "All":
        filtered = filtered[filtered["activity"] == act_opt]
    if search_q.strip():
        q_low = search_q.strip().lower()
        mask = (
            filtered["display_id"].fillna("").str.lower().str.contains(q_low)
            | filtered["description"].fillna("").str.lower().str.contains(q_low)
            | filtered["zone"].fillna("").str.lower().str.contains(q_low)
            | filtered["plate"].fillna("").str.lower().str.contains(q_low)
        )
        filtered = filtered[mask]

    # Entry & Exit Summary + Appearance History
    tab_summary, tab_history = st.tabs(["Entry / Exit & Identity Summary", "Appearance History Log"])

    with tab_summary:
        if filtered.empty:
            st.warning("No object records match the selected filters.")
        else:
            grouped = (
                filtered.groupby(["display_id", "category"], as_index=False)
                .agg(
                    Sightings=("frame_id", "count"),
                    Entries=("activity", lambda s: int((s == "entering").sum())),
                    Exits=("activity", lambda s: int((s == "leaving").sum())),
                    Zones=("zone", lambda s: ", ".join(dict.fromkeys(s))),
                    First_Seen=("ts", "min"),
                    Last_Seen=("ts", "max"),
                )
                .sort_values(["Sightings", "Entries"], ascending=False)
            )
            st.dataframe(grouped, hide_index=True, width="stretch")

            io_melt = grouped.melt(
                id_vars=["display_id"],
                value_vars=["Entries", "Exits"],
                var_name="Movement",
                value_name="Count",
            )
            io_melt = io_melt[io_melt["Count"] > 0]
            if not io_melt.empty:
                io_chart = (
                    alt.Chart(io_melt)
                    .mark_bar(cornerRadiusTopRight=5, cornerRadiusBottomRight=5)
                    .encode(
                        x=alt.X("Count:Q", title="Event Count"),
                        y=alt.Y("display_id:N", sort="-x", title=None),
                        color=alt.Color(
                            "Movement:N",
                            scale=alt.Scale(domain=["Entries", "Exits"], range=["#00E5FF", "#F59E0B"]),
                            legend=alt.Legend(orient="top", title=None),
                        ),
                        tooltip=["display_id", "Movement", "Count"],
                    )
                    .properties(height=210, title="Entry vs. Exit Counts by Tracked Entity")
                )
                st.altair_chart(configure_chart(io_chart), width="stretch", theme=None)

    with tab_history:
        cols = ["frame_id", "ts", "zone", "category", "kind", "color", "model", "plate", "activity", "identity", "description"]
        st.dataframe(filtered[cols].sort_values(["ts", "frame_id"], ascending=False), hide_index=True, width="stretch")


def render_security_alerts(frames: list[dict], alerts: list[dict]) -> None:
    high_alerts = [a for a in alerts if a["severity"] in ("CRITICAL", "HIGH")]
    med_alerts = [a for a in alerts if a["severity"] == "WARNING"]
    low_alerts = [a for a in alerts if a["severity"] == "INFO"]

    pill = (
        f'<span class="ds-pill pill-alert">{len(high_alerts)} HIGH PRIORITY</span>'
        if high_alerts
        else '<span class="ds-pill pill-online">NO HIGH ALERTS</span>'
    )
    render_header(
        "SECURITY ALERTS // RULE ENGINE TRIAGE",
        "Threat & Anomaly Alert Console",
        "Deterministic security alerts evaluated over parsed observations, patrol zones, altitude limits, and time windows.",
        pill,
    )

    k1, k2, k3, k4 = st.columns(4)
    with k1:
        render_kpi_card("High Priority", len(high_alerts), "Critical & High severity rules", "#FF3B5C")
    with k2:
        render_kpi_card("Medium Priority", len(med_alerts), "Warning severity rules (altitude)", "#F59E0B")
    with k3:
        render_kpi_card("Low Priority", len(low_alerts), "Informational repeat-entry events", "#38BDF8")
    with k4:
        render_kpi_card("Total Alerts", len(alerts), "Deduplicated rule triggers", "#00E5FF")

    st.markdown("<div style='height:14px;'></div>", unsafe_allow_html=True)

    if not alerts:
        st.success("No security alerts have been triggered during this patrol session.")
        return

    c1, c2, c3, c4 = st.columns([1.1, 1.0, 1.0, 1.0])
    tier_filter = c1.selectbox("Priority Tier", ["All", "High (Critical / High)", "Medium (Warning)", "Low (Info)"])
    zone_filter = c2.selectbox("Zone", ["All"] + sorted({a["zone"] for a in alerts}))
    rule_filter = c3.selectbox("Rule", ["All"] + sorted({a["rule"] for a in alerts}))
    sort_order = c4.selectbox("Sort By", ["Priority (Highest First)", "Newest First", "Chronological"])

    filtered = list(alerts)
    if tier_filter == "High (Critical / High)":
        filtered = [a for a in filtered if a["severity"] in ("CRITICAL", "HIGH")]
    elif tier_filter == "Medium (Warning)":
        filtered = [a for a in filtered if a["severity"] == "WARNING"]
    elif tier_filter == "Low (Info)":
        filtered = [a for a in filtered if a["severity"] == "INFO"]

    if zone_filter != "All":
        filtered = [a for a in filtered if a["zone"] == zone_filter]
    if rule_filter != "All":
        filtered = [a for a in filtered if a["rule"] == rule_filter]

    if sort_order == "Priority (Highest First)":
        filtered.sort(key=lambda a: (SEVERITY_META.get(a["severity"], ("", "", "", "", 9))[4], a["ts"]))
    elif sort_order == "Newest First":
        filtered.sort(key=lambda a: a["ts"], reverse=True)
    else:
        filtered.sort(key=lambda a: a["ts"])

    frame_map = {f["id"]: f for f in frames}
    if not filtered:
        st.info("No alerts match the selected filters.")
    else:
        for alert in filtered:
            render_alert_card(alert, frame_map)


def render_frame_explorer(m: Monitor, frames: list[dict], objects: list[dict]) -> None:
    render_header(
        "FRAME EXPLORER // INDEXED OBSERVATION ARCHIVE",
        "Indexed Frame & Telemetry Explorer",
        "Query SQLite-indexed frames by object class, color, patrol zone, timestamp window, and observation text.",
        f'<span class="ds-pill pill-cyan">{len(frames)} INDEXED FRAMES</span>',
    )

    if not frames:
        st.info("No frames available to search.")
        return

    times = [f["ts"] for f in frames]
    colors = sorted({o["color"] for o in objects if o["color"]})
    zones = sorted({f["zone"] for f in frames})

    c1, c2, c3, c4 = st.columns([1.0, 0.9, 1.0, 1.3])
    kind = c1.selectbox("Object", ["", "vehicle", "truck", "suv", "van", "sedan", "car", "motorcycle", "person", "dog"])
    color = c2.selectbox("Color", [""] + colors)
    zone = c3.selectbox("Zone", [""] + zones)
    text_filter = c4.text_input("Description contains", placeholder="Filter observation text...")

    if len(times) >= 2:
        start_ts, end_ts = st.select_slider("Time range", options=times, value=(times[0], times[-1]))
    else:
        start_ts = end_ts = times[0]

    results = m.search(kind or None, color or None, zone or None, start_ts, end_ts)
    if text_filter.strip():
        needle = text_filter.strip().lower()
        results = [r for r in results if needle in (r.get("description") or "").lower()]

    frame_meta = {f["id"]: f for f in frames}
    enriched = []
    for r in results:
        fm = frame_meta.get(r["frame"], {})
        enriched.append(
            {
                "Frame": r["frame"],
                "Timestamp": r["ts"],
                "Zone": r["zone"],
                "Altitude (m)": fm.get("altitude"),
                "Engine": fm.get("engine"),
                "Kind": r["kind"],
                "Color": r["color"],
                "Activity": r["activity"],
                "Identity": r["identity"],
                "Description": r["description"],
            }
        )

    st.caption(f"Showing {len(enriched)} matching record(s) between {start_ts} and {end_ts}.")
    if enriched:
        st.dataframe(pd.DataFrame(enriched), hide_index=True, width="stretch")

        with st.expander("Inspect Detailed Telemetry Context by Frame", expanded=False):
            seen_ids = []
            for row in enriched:
                if row["Frame"] not in seen_ids:
                    seen_ids.append(row["Frame"])
            for fid in seen_ids[:15]:
                fm = frame_meta.get(fid, {})
                lat_str, lon_str, _, _, _ = get_sector_telemetry(fm.get("zone", ""))
                st.markdown(
                    f"**Frame #{fid}** · `{fm.get('ts')}` · **{fm.get('zone')}** "
                    f"(`Alt {fm.get('altitude')} m`, `{lat_str}`, `{lon_str}`, parser `{fm.get('engine')}`)\n\n"
                    f"> {fm.get('description')}"
                )
    else:
        st.warning("No indexed frames matched your query filters.")


def render_ai_assistant(m: Monitor) -> None:
    render_header(
        "AI SECURITY ASSISTANT // RECORD-GROUNDED Q&A",
        "Agentic Security Analyst Chat",
        "Ask natural-language questions over indexed patrol records. Every response executes a database tool and cites matching rows.",
        '<span class="ds-pill pill-cyan">TOOL-USE ENABLED</span>',
    )

    col_title, col_clear = st.columns([4, 1])
    col_title.markdown('<div class="ds-section-title">Suggested Investigations</div>', unsafe_allow_html=True)
    if col_clear.button("Clear chat", icon=":material/delete_sweep:", width="stretch"):
        st.session_state.chat_history = []
        st.rerun()

    p_cols = st.columns(len(DEFAULT_AI_PROMPTS))
    queued_prompt = None
    for idx, prompt_text in enumerate(DEFAULT_AI_PROMPTS):
        if p_cols[idx].button(prompt_text, key=f"quick_q_{idx}", width="stretch"):
            queued_prompt = prompt_text

    # Render conversation history
    if not st.session_state.chat_history:
        st.markdown(
            """
            <div class="ds-card">
                <div style="font-weight:600; color:#F8FAFC; margin-bottom:4px;">Ready for Security Interrogation</div>
                <div style="font-size:0.86rem; color:#94A3B8;">
                    Click a suggested prompt above or ask a question below (for example:
                    <code>How many times did the blue truck enter?</code>). Answers are generated strictly from SQLite records returned by <code>Monitor.ask()</code>.
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    for msg in st.session_state.chat_history:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])
            if msg["role"] == "assistant":
                st.caption(f"Tool used: `{msg['tool']}` · Args: `{msg['args']}` · Records retrieved: `{len(msg['records'])}`")
                if msg["records"]:
                    with st.expander(f"View {len(msg['records'])} supporting database record(s)", expanded=False):
                        st.dataframe(pd.DataFrame(msg["records"]), hide_index=True, width="stretch")

    user_q = st.chat_input("Ask about vehicles, people, alerts, timestamps, or zones...")
    active_q = queued_prompt or user_q

    if active_q:
        st.session_state.chat_history.append({"role": "user", "content": active_q})
        with st.chat_message("user"):
            st.markdown(active_q)

        with st.chat_message("assistant"):
            with st.spinner("Querying indexed patrol database..."):
                answer, tool, args, records = m.ask(active_q)
            st.markdown(answer)
            st.caption(f"Tool used: `{tool}` · Args: `{args}` · Records retrieved: `{len(records)}`")
            if records:
                with st.expander(f"View {len(records)} supporting database record(s)", expanded=True):
                    st.dataframe(pd.DataFrame(records), hide_index=True, width="stretch")

        st.session_state.chat_history.append(
            {
                "role": "assistant",
                "content": answer,
                "tool": tool,
                "args": args,
                "records": records,
            }
        )


def main() -> None:
    inject_styles()
    m = init_state()
    frames, objects, alerts = load_snapshot(m)
    page = render_sidebar(frames, alerts)

    if page == "Overview":
        render_overview(m, frames, objects, alerts)
    elif page == "Live Surveillance":
        render_live_surveillance(m, frames, objects, alerts)
    elif page == "Object Tracking":
        render_object_tracking(objects)
    elif page == "Security Alerts":
        render_security_alerts(frames, alerts)
    elif page == "Frame Explorer":
        render_frame_explorer(m, frames, objects)
    elif page == "AI Security Assistant":
        render_ai_assistant(m)


if __name__ == "__main__":
    main()
