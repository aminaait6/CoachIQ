"""Global CSS injection for CoachIQ — the premium enterprise look.

Streamlit provides the base dark theme via config.toml; this layer overrides
Streamlit's default chrome and adds the full design system: typography, sidebar
navigation, cards, KPI tiles, executive insight cards, probability meters,
buttons, inputs, tabs, tables, and subtle motion.

Usage (once, at the top of every page — handled by utils/page.setup):
    from styles.theme import inject_theme
    inject_theme()
"""
import streamlit as st

from styles import palette as p

_CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=Manrope:wght@600;700;800&display=swap');

/* ============================ BASE ==================================== */
html, body, [class*="css"], .stApp, button, input, textarea, select {{
    font-family: {p.FONT_FAMILY};
}}
.stApp {{ background: {p.BG}; color: {p.TEXT_SECONDARY}; }}

/* Roomy, centered work area for large monitors */
.block-container {{
    padding-top: 2.4rem; padding-bottom: 5rem;
    max-width: 1400px;
}}
@media (min-width: 1600px) {{ .block-container {{ max-width: 1520px; }} }}

/* Hide Streamlit chrome */
#MainMenu, footer, [data-testid="stToolbar"], [data-testid="stDecoration"] {{ display: none !important; }}
[data-testid="stStatusWidget"] {{ display: none !important; }}
header[data-testid="stHeader"] {{ background: transparent; height: 0; }}
[data-testid="stSidebarNav"] {{ display: none; }}   /* replaced by custom nav */

/* Vertical rhythm */
div[data-testid="stVerticalBlock"] {{ gap: 0.7rem; }}

/* ============================ TYPOGRAPHY ============================== */
h1, h2, h3, h4 {{
    color: {p.TEXT}; font-family: Manrope, {p.FONT_FAMILY};
    font-weight: 800; letter-spacing: -0.02em;
}}
h1 {{ font-size: 2.6rem; line-height: 1.05; }}
h2 {{ font-size: 1.6rem; }}
h3 {{ font-size: 1.2rem; }}
p, span, label, li {{ color: {p.TEXT_SECONDARY}; }}
a {{ color: {p.ACCENT}; text-decoration: none; }}

.ciq-eyebrow {{
    color: {p.ACCENT}; font-weight: 700; font-size: 0.74rem;
    text-transform: uppercase; letter-spacing: 0.18em;
}}
.ciq-muted {{ color: {p.TEXT_MUTED}; }}
.ciq-faint {{ color: {p.TEXT_FAINT}; font-size: 0.8rem; letter-spacing: 0.02em; }}

/* Page header block */
.ciq-page-head {{ margin: 0.2rem 0 1.4rem; }}
.ciq-page-head .title {{
    font-family: Manrope, {p.FONT_FAMILY}; font-size: 2.15rem; font-weight: 800;
    color: {p.TEXT}; letter-spacing: -0.025em; margin: 0.35rem 0 0.15rem;
}}
.ciq-page-head .sub {{ color: {p.TEXT_MUTED}; font-size: 1.0rem; }}

/* ============================ SIDEBAR / NAV ========================== */
/* Force the sidebar permanently visible and non-collapsible. Streamlit collapses
   it by applying a negative margin / translate and remembers that state across
   reruns; these !important overrides keep it pinned open regardless. */
section[data-testid="stSidebar"] {{
    background: {p.SURFACE};
    border-right: 1px solid {p.BORDER};
    width: 268px !important; min-width: 268px !important; max-width: 268px !important;
    transform: none !important;
    margin-left: 0 !important;
    left: 0 !important;
    visibility: visible !important;
    display: flex !important;
    opacity: 1 !important;
}}
section[data-testid="stSidebar"][aria-expanded="false"] {{
    transform: none !important; margin-left: 0 !important;
    width: 268px !important; min-width: 268px !important;
}}
/* Remove every variant of the collapse / reopen control so it can't be hidden */
[data-testid="stSidebarCollapseButton"],
[data-testid="stSidebarCollapsedControl"],
[data-testid="collapsedControl"],
[data-testid="stSidebarHeader"] button {{ display: none !important; }}
section[data-testid="stSidebar"] .block-container {{ padding-top: 1.4rem; }}
section[data-testid="stSidebar"] [data-testid="stVerticalBlock"] {{ gap: 0.15rem; }}

.ciq-brand {{ padding: 0.2rem 0.4rem 0.4rem; }}
.ciq-brand .logo {{
    display: flex; align-items: center; gap: 10px;
    font-family: Manrope, {p.FONT_FAMILY}; font-size: 1.35rem; font-weight: 800;
    color: {p.TEXT}; letter-spacing: -0.02em;
}}
.ciq-brand .mark {{
    width: 30px; height: 30px; border-radius: 9px; flex: none;
    background: linear-gradient(135deg, {p.ACCENT}, {p.ACCENT_SOFT});
    display: inline-flex; align-items: center; justify-content: center;
    color: {p.BG}; font-weight: 800; font-size: 1rem;
    box-shadow: 0 4px 14px rgba(56,189,248,0.35);
}}
.ciq-brand .tag {{ color: {p.TEXT_FAINT}; font-size: 0.72rem; letter-spacing: 0.14em;
    text-transform: uppercase; margin: 6px 0 0 2px; }}
.ciq-nav-label {{ color: {p.TEXT_FAINT}; font-size: 0.68rem; letter-spacing: 0.16em;
    text-transform: uppercase; margin: 1.1rem 0 0.35rem 0.5rem; }}

/* Custom page-link nav items */
section[data-testid="stSidebar"] a[data-testid="stPageLink-NavLink"] {{
    border-radius: 10px; padding: 0.5rem 0.65rem; margin: 1px 0;
    color: {p.TEXT_SECONDARY}; font-weight: 500; font-size: 0.94rem;
    transition: background 140ms ease, color 140ms ease, transform 140ms ease;
}}
section[data-testid="stSidebar"] a[data-testid="stPageLink-NavLink"]:hover {{
    background: {p.SURFACE_2}; color: {p.TEXT}; transform: translateX(2px);
}}
section[data-testid="stSidebar"] a[data-testid="stPageLink-NavLink"][aria-current="page"] {{
    background: rgba(56,189,248,0.12); color: {p.TEXT};
    box-shadow: inset 3px 0 0 {p.ACCENT};
}}
section[data-testid="stSidebar"] a[data-testid="stPageLink-NavLink"] p {{
    font-weight: 500; font-size: 0.94rem;
}}
.ciq-side-foot {{ color: {p.TEXT_FAINT}; font-size: 0.72rem; line-height: 1.5;
    border-top: 1px solid {p.BORDER}; padding-top: 0.8rem; margin-top: 1rem; }}

/* ============================ CARDS ================================== */
.ciq-card {{
    background: {p.CARD};
    border: 1px solid {p.BORDER};
    border-radius: 16px;
    padding: 1.3rem 1.4rem;
    transition: border-color 160ms ease, box-shadow 160ms ease, transform 160ms ease;
}}
.ciq-card:hover {{ border-color: {p.BORDER_STRONG}; box-shadow: 0 10px 30px rgba(0,0,0,0.28); }}

.ciq-panel {{
    background: {p.SURFACE}; border: 1px solid {p.BORDER};
    border-radius: 16px; padding: 1.2rem 1.35rem;
}}

/* KPI tile */
.ciq-kpi {{
    background: {p.CARD}; border: 1px solid {p.BORDER}; border-radius: 16px;
    padding: 1.15rem 1.25rem; height: 100%;
    transition: transform 160ms ease, border-color 160ms ease, box-shadow 160ms ease;
}}
.ciq-kpi:hover {{ transform: translateY(-3px); border-color: rgba(56,189,248,0.4);
    box-shadow: 0 14px 34px rgba(0,0,0,0.32); }}
.ciq-kpi .top {{ display:flex; align-items:center; justify-content:space-between; }}
.ciq-kpi .ico {{
    width: 34px; height: 34px; border-radius: 9px; display:inline-flex;
    align-items:center; justify-content:center; color: {p.ACCENT};
    background: rgba(56,189,248,0.10); border: 1px solid rgba(56,189,248,0.22);
}}
.ciq-kpi .ico .material-icons-round {{ font-size: 19px; }}
.ciq-kpi .label {{ color: {p.TEXT_MUTED}; font-size: 0.76rem; text-transform: uppercase;
    letter-spacing: 0.09em; font-weight: 600; }}
.ciq-kpi .value {{ color: {p.TEXT}; font-family: Manrope, {p.FONT_FAMILY};
    font-size: 2.05rem; font-weight: 800; line-height: 1.05; margin-top: 6px; }}
.ciq-kpi .sub {{ color: {p.TEXT_FAINT}; font-size: 0.8rem; margin-top: 3px; }}

/* Metric card */
.ciq-metric {{
    background: {p.CARD}; border: 1px solid {p.BORDER}; border-radius: 14px;
    padding: 1.0rem 1.15rem; height: 100%;
}}
.ciq-metric .label {{ color: {p.TEXT_MUTED}; font-size: 0.74rem; text-transform: uppercase;
    letter-spacing: 0.08em; font-weight: 600; }}
.ciq-metric .value {{ color: {p.TEXT}; font-family: Manrope, {p.FONT_FAMILY};
    font-size: 1.75rem; font-weight: 800; margin-top: 4px; line-height: 1.1; }}
.ciq-metric .sub {{ color: {p.TEXT_FAINT}; font-size: 0.78rem; margin-top: 2px; }}
.ciq-metric .delta-up {{ color: {p.SUCCESS}; font-size: 0.82rem; font-weight: 600; }}
.ciq-metric .delta-down {{ color: {p.DANGER}; font-size: 0.82rem; font-weight: 600; }}

/* ============================ SECTION HEADER ========================= */
.ciq-section {{ margin: 2.1rem 0 0.5rem; display:flex; align-items:baseline;
    justify-content:space-between; gap: 1rem; }}
.ciq-section .s-title {{ font-family: Manrope, {p.FONT_FAMILY}; font-size: 1.28rem;
    font-weight: 800; color: {p.TEXT}; letter-spacing: -0.01em; }}
.ciq-section .s-q {{ color: {p.TEXT_MUTED}; font-size: 0.92rem; }}
.ciq-divider {{ height: 1px; background: {p.BORDER}; border: none; margin: 0.5rem 0 0.2rem; }}

/* ============================ INSIGHT (EXEC REPORT) ================== */
.ciq-insight {{
    background: {p.CARD};
    border: 1px solid {p.BORDER};
    border-left: 3px solid {p.ACCENT};
    border-radius: 14px; padding: 1.4rem 1.5rem; margin-top: 0.3rem;
}}
.ciq-insight .kicker {{ display:flex; align-items:center; gap:8px; color: {p.ACCENT};
    font-weight: 700; font-size: 0.72rem; text-transform: uppercase; letter-spacing: 0.16em; }}
.ciq-insight .head {{ color: {p.TEXT}; font-family: Manrope, {p.FONT_FAMILY};
    font-size: 1.16rem; font-weight: 700; line-height: 1.45; margin: 0.55rem 0 0.2rem; }}
.ciq-insight .body {{ color: {p.TEXT_SECONDARY}; font-size: 0.98rem; line-height: 1.6; }}
.ciq-insight b {{ color: {p.TEXT}; font-weight: 700; }}
.ciq-insight ul {{ margin: 0.6rem 0 0; padding-left: 0; list-style: none; }}
.ciq-insight li {{ position: relative; padding-left: 1.1rem; margin: 0.4rem 0;
    color: {p.TEXT_SECONDARY}; }}
.ciq-insight li::before {{ content: ""; position:absolute; left:0; top:0.62em;
    width:6px; height:6px; border-radius:50%; background:{p.ACCENT}; }}
.ciq-rec {{ margin-top: 0.9rem; padding-top: 0.85rem; border-top: 1px solid {p.BORDER};
    color: {p.TEXT_SECONDARY}; font-size: 0.95rem; }}
.ciq-rec .tag {{ color: {p.ACCENT}; font-weight: 700; font-size: 0.72rem;
    text-transform: uppercase; letter-spacing: 0.12em; margin-right: 8px; }}

/* ============================ ENTITY HEADER ========================= */
.ciq-entity {{
    background: {p.SURFACE}; border: 1px solid {p.BORDER};
    border-radius: 16px; padding: 1.35rem 1.5rem;
}}
.ciq-entity .name {{ font-family: Manrope, {p.FONT_FAMILY}; font-size: 1.7rem;
    font-weight: 800; color: {p.TEXT}; line-height: 1.1; letter-spacing: -0.02em; }}
.ciq-entity .meta {{ color: {p.TEXT_MUTED}; font-size: 0.95rem; margin-top: 5px; }}
.ciq-crest {{ width: 52px; height: 52px; border-radius: 13px; flex:none;
    background: linear-gradient(135deg, {p.SURFACE_2}, {p.CARD});
    border: 1px solid {p.BORDER_STRONG}; display:inline-flex; align-items:center;
    justify-content:center; font-family: Manrope; font-weight: 800; font-size: 1.15rem;
    color: {p.ACCENT}; }}

/* ============================ PILLS / CHIPS ========================= */
.ciq-pill {{ display:inline-block; padding: 3px 11px; border-radius: 999px;
    font-size: 0.76rem; font-weight: 600; letter-spacing: 0.01em; }}
.pill-accent {{ background: rgba(56,189,248,0.12); color: {p.ACCENT}; border:1px solid rgba(56,189,248,0.3); }}
.pill-green {{ background: rgba(34,197,94,0.12); color: {p.SUCCESS}; border:1px solid rgba(34,197,94,0.3); }}
.pill-amber {{ background: rgba(245,158,11,0.12); color: {p.WARNING}; border:1px solid rgba(245,158,11,0.3); }}
.pill-gray {{ background: rgba(148,163,184,0.10); color: {p.TEXT_MUTED}; border:1px solid {p.BORDER}; }}

.ciq-form {{ display:inline-flex; gap:6px; }}
.ciq-form span {{ width:26px; height:26px; border-radius:7px; display:inline-flex;
    align-items:center; justify-content:center; font-weight:800; font-size:0.78rem; }}
.form-W {{ background: rgba(34,197,94,0.18); color:{p.SUCCESS}; border:1px solid rgba(34,197,94,0.35); }}
.form-D {{ background: rgba(148,163,184,0.16); color:{p.TEXT_MUTED}; border:1px solid {p.BORDER}; }}
.form-L {{ background: rgba(239,68,68,0.16); color:{p.DANGER}; border:1px solid rgba(239,68,68,0.35); }}

/* ============================ PROBABILITY METER ===================== */
.ciq-prob {{ background: {p.CARD}; border:1px solid {p.BORDER}; border-radius:16px;
    padding: 1.15rem 1.25rem; }}
.ciq-prob.lead {{ border-color: rgba(56,189,248,0.45); box-shadow: 0 0 0 1px rgba(56,189,248,0.15); }}
.ciq-prob .row {{ display:flex; align-items:baseline; justify-content:space-between; }}
.ciq-prob .plabel {{ color:{p.TEXT_SECONDARY}; font-size:0.9rem; font-weight:600; }}
.ciq-prob .pval {{ font-family: Manrope, {p.FONT_FAMILY}; font-size:2.0rem; font-weight:800;
    line-height:1; }}
.ciq-prob .track {{ height:8px; background:{p.SURFACE_2}; border-radius:999px; overflow:hidden;
    margin-top:0.7rem; }}
.ciq-prob .fill {{ height:100%; border-radius:999px; animation: ciqGrow 900ms cubic-bezier(.22,.61,.36,1); }}
@keyframes ciqGrow {{ from {{ width: 0 !important; }} }}

/* ============================ CONTRIBUTOR ROWS ====================== */
.ciq-factor {{ display:flex; align-items:center; gap:12px; margin:9px 0; }}
.ciq-factor .txt {{ flex: 1.1; color:{p.TEXT_SECONDARY}; font-size:0.92rem; }}
.ciq-factor .meter {{ flex:1.4; height:9px; background:{p.SURFACE_2}; border-radius:999px; position:relative; }}
.ciq-factor .meter .bar {{ position:absolute; top:0; height:100%; border-radius:999px;
    animation: ciqGrow 800ms cubic-bezier(.22,.61,.36,1); }}
.ciq-factor .val {{ width:54px; text-align:right; font-weight:700; font-size:0.86rem; font-variant-numeric: tabular-nums; }}
.val-pos {{ color:{p.SUCCESS}; }}
.val-neg {{ color:{p.DANGER}; }}

/* ============================ COMPARISON ============================ */
.ciq-compare {{ background:{p.CARD}; border:1px solid {p.BORDER}; border-radius:14px;
    padding:1.0rem 1.15rem; }}
.ciq-compare .c-lab {{ color:{p.TEXT_MUTED}; font-size:0.76rem; text-transform:uppercase;
    letter-spacing:0.08em; font-weight:600; }}
.ciq-compare .c-val {{ font-family:Manrope; font-size:1.5rem; font-weight:800; color:{p.TEXT}; }}

/* ============================ PLAYER / SIM CARD ==================== */
.ciq-pcard {{ background:{p.CARD}; border:1px solid {p.BORDER}; border-radius:14px;
    padding:0.95rem 1.1rem; display:flex; align-items:center; justify-content:space-between;
    gap:0.8rem; transition: border-color 150ms ease, transform 150ms ease; }}
.ciq-pcard:hover {{ border-color: rgba(56,189,248,0.35); transform: translateY(-2px); }}
.ciq-pcard .nm {{ font-weight:700; color:{p.TEXT}; font-size:1.02rem; }}
.ciq-pcard .mt {{ color:{p.TEXT_MUTED}; font-size:0.85rem; margin:2px 0 6px; }}
.ciq-pcard .sim {{ font-family:Manrope; font-size:1.5rem; font-weight:800; color:{p.ACCENT}; line-height:1; }}
.ciq-pcard .sim-lab {{ color:{p.TEXT_FAINT}; font-size:0.68rem; text-transform:uppercase; letter-spacing:0.08em; }}

/* ============================ STREAMLIT WIDGETS ==================== */
/* Inputs */
[data-testid="stSelectbox"] label, [data-testid="stSlider"] label,
[data-testid="stRadio"] label {{ color:{p.TEXT_MUTED} !important; font-weight:600;
    font-size:0.8rem; text-transform:uppercase; letter-spacing:0.06em; }}
[data-baseweb="select"] > div {{
    background:{p.CARD}; border:1px solid {p.BORDER}; border-radius:10px;
}}
[data-baseweb="select"] > div:hover {{ border-color:{p.BORDER_STRONG}; }}

/* Buttons */
.stButton > button, .stDownloadButton > button {{
    background: linear-gradient(135deg, {p.ACCENT}, {p.ACCENT_SOFT});
    color:{p.BG}; border:none; border-radius:10px; font-weight:700;
    padding:0.55rem 1.2rem; letter-spacing:0.01em;
    transition: transform 140ms ease, box-shadow 140ms ease, filter 140ms ease;
    box-shadow: 0 6px 18px rgba(56,189,248,0.25);
}}
.stButton > button:hover, .stDownloadButton > button:hover {{
    transform: translateY(-1px); filter: brightness(1.05);
    box-shadow: 0 10px 26px rgba(56,189,248,0.35);
}}
.stButton > button:active {{ transform: translateY(0); }}

/* Tabs */
.stTabs [data-baseweb="tab-list"] {{ gap: 4px; border-bottom:1px solid {p.BORDER}; }}
.stTabs [data-baseweb="tab"] {{ background:transparent; color:{p.TEXT_MUTED};
    border-radius:9px 9px 0 0; padding:0.5rem 1rem; font-weight:600; }}
.stTabs [aria-selected="true"] {{ background:{p.CARD}; color:{p.TEXT} !important;
    box-shadow: inset 0 -2px 0 {p.ACCENT}; }}

/* Expander */
[data-testid="stExpander"] {{ border:1px solid {p.BORDER}; border-radius:12px;
    background:{p.CARD}; }}
[data-testid="stExpander"] summary {{ color:{p.TEXT_SECONDARY}; font-weight:600; }}

/* Slider accent */
[data-testid="stSlider"] [data-baseweb="slider"] div[role="slider"] {{ background:{p.ACCENT}; }}

/* Dataframe / tables */
[data-testid="stDataFrame"], [data-testid="stTable"] {{
    border:1px solid {p.BORDER}; border-radius:12px; overflow:hidden; }}

/* Alerts a touch softer */
[data-testid="stAlert"] {{ border-radius:12px; }}

/* Plotly chart container as a card */
[data-testid="stPlotlyChart"] {{
    background:{p.CARD}; border:1px solid {p.BORDER}; border-radius:16px;
    padding:0.6rem 0.7rem;
}}
[data-testid="stPlotlyChart"]:hover {{ border-color:{p.BORDER_STRONG}; }}

.ciq-cap {{ color:{p.TEXT_FAINT}; font-size:0.8rem; margin:0.2rem 0 0.4rem; }}
</style>
<link href="https://fonts.googleapis.com/icon?family=Material+Icons+Round" rel="stylesheet">
"""


def inject_theme() -> None:
    """Inject the CoachIQ CSS + icon font. Call once at the top of each page."""
    st.markdown(_CSS, unsafe_allow_html=True)
