"""CoachIQ reusable UI components.

Pure presentation: pass already-computed values (from utils/data.py) and these emit
consistent premium HTML that renders the design-system classes in styles/theme.py.
No data/ML logic lives here — components stay reusable, the data boundary stays clean.
"""
from __future__ import annotations

import html as _html
from contextlib import contextmanager

import streamlit as st

from styles import palette as p


def _esc(s) -> str:
    return _html.escape(str(s))


def _md_bold(s: str) -> str:
    """Convert **bold** to <b> while escaping everything else."""
    out, bold = [], False
    for chunk in _esc(s).split("**"):
        out.append(chunk if not bold else f"<b>{chunk}</b>")
        bold = not bold
    return "".join(out)


def _icon(name: str) -> str:
    return f'<span class="material-icons-round">{name}</span>'


# ------------------------------------------------------------------ section
def section_header(title: str, question: str | None = None) -> None:
    """Section title with an optional football QUESTION on the right.

    Enforces the rule: every visualization answers a stated football question.
    """
    q = f'<div class="s-q">{_esc(question)}</div>' if question else "<div></div>"
    st.markdown(
        f'<div class="ciq-section"><div class="s-title">{_esc(title)}</div>{q}</div>'
        f'<hr class="ciq-divider"/>',
        unsafe_allow_html=True,
    )


def page_header(eyebrow: str, title: str, subtitle: str) -> None:
    st.markdown(
        f'<div class="ciq-page-head"><div class="ciq-eyebrow">{_esc(eyebrow)}</div>'
        f'<div class="title">{_esc(title)}</div>'
        f'<div class="sub">{_esc(subtitle)}</div></div>',
        unsafe_allow_html=True,
    )


# ------------------------------------------------------------------ KPI
def kpi_card(label: str, value, icon: str = "insights", sub: str | None = None) -> None:
    """Large dashboard KPI tile with an icon."""
    sub_html = f'<div class="sub">{_esc(sub)}</div>' if sub else ""
    st.markdown(
        f'<div class="ciq-kpi"><div class="top"><span class="label">{_esc(label)}</span>'
        f'<span class="ico">{_icon(icon)}</span></div>'
        f'<div class="value">{_esc(value)}</div>{sub_html}</div>',
        unsafe_allow_html=True,
    )


def kpi_row(items: list[dict]) -> None:
    cols = st.columns(len(items))
    for col, it in zip(cols, items):
        with col:
            kpi_card(**it)


# ------------------------------------------------------------------ metric
def metric_card(label: str, value, delta: str | None = None,
                delta_dir: str = "up", sub: str | None = None) -> None:
    delta_html = ""
    if delta is not None:
        cls = "delta-up" if delta_dir == "up" else "delta-down"
        arrow = "▲" if delta_dir == "up" else "▼"
        delta_html = f'<div class="{cls}">{arrow} {_esc(delta)}</div>'
    sub_html = f'<div class="sub">{_esc(sub)}</div>' if sub else ""
    st.markdown(
        f'<div class="ciq-metric"><div class="label">{_esc(label)}</div>'
        f'<div class="value">{_esc(value)}</div>{delta_html}{sub_html}</div>',
        unsafe_allow_html=True,
    )


def metric_row(metrics: list[dict]) -> None:
    cols = st.columns(len(metrics))
    for col, m in zip(cols, metrics):
        with col:
            metric_card(**m)


# ------------------------------------------------------------------ insight (exec report)
def insight_card(headline: str, bullets: list[str] | None = None,
                 recommendation: str | None = None,
                 title: str = "Analysis Summary") -> None:
    """The product's signature — an executive-report insight block."""
    bullets_html = ""
    if bullets:
        items = "".join(f"<li>{_md_bold(b)}</li>" for b in bullets)
        bullets_html = f"<ul>{items}</ul>"
    rec_html = ""
    if recommendation:
        rec_html = (f'<div class="ciq-rec"><span class="tag">Recommendation</span>'
                    f'{_md_bold(recommendation)}</div>')
    st.markdown(
        f'<div class="ciq-insight"><div class="kicker">{_icon("auto_awesome")} {_esc(title)}</div>'
        f'<div class="head">{_md_bold(headline)}</div>'
        f'<div class="body">{bullets_html}</div>{rec_html}</div>',
        unsafe_allow_html=True,
    )


# ------------------------------------------------------------------ feature (dashboard)
def feature_card(icon: str, title: str, desc: str) -> None:
    st.markdown(
        f'<div class="ciq-card"><span class="ico" style="display:inline-flex;width:36px;'
        f'height:36px;border-radius:10px;align-items:center;justify-content:center;'
        f'color:{p.ACCENT};background:rgba(56,189,248,0.10);border:1px solid rgba(56,189,248,0.22)">'
        f'{_icon(icon)}</span>'
        f'<div style="font-family:Manrope;font-weight:700;font-size:1.1rem;color:{p.TEXT};'
        f'margin:0.7rem 0 0.35rem">{_esc(title)}</div>'
        f'<div class="ciq-muted" style="font-size:0.94rem;line-height:1.5">{_esc(desc)}</div></div>',
        unsafe_allow_html=True,
    )


# ------------------------------------------------------------------ pills / form
def pill(text: str, kind: str = "gray") -> str:
    return f'<span class="ciq-pill pill-{kind}">{_esc(text)}</span>'


def form_chips(results: list[str]) -> str:
    chips = "".join(f'<span class="form-{r}">{r}</span>' for r in results)
    return f'<span class="ciq-form">{chips}</span>'


# ------------------------------------------------------------------ entity headers
def _crest(short: str) -> str:
    return f'<div class="ciq-crest">{_esc(str(short)[:3].upper())}</div>'


def team_header_card(hdr: dict) -> None:
    delta = hdr.get("elo_delta", 0)
    dcls = "delta-up" if delta >= 0 else "delta-down"
    darrow = "▲" if delta >= 0 else "▼"
    st.markdown(
        f'<div class="ciq-entity">'
        f'<div style="display:flex;justify-content:space-between;align-items:flex-start;gap:1rem;flex-wrap:wrap">'
        f'<div style="display:flex;gap:14px;align-items:center">{_crest(hdr.get("short", hdr["name"]))}'
        f'<div><div class="name">{_esc(hdr["name"])}</div>'
        f'<div class="meta">{pill(hdr["league"], "accent")} &nbsp; League position #{_esc(hdr.get("rank", "—"))}</div>'
        f'</div></div>'
        f'<div style="text-align:right"><div class="ciq-faint">CURRENT ELO</div>'
        f'<div style="font-family:Manrope;font-size:2.0rem;font-weight:800;color:{p.TEXT};line-height:1.1">{_esc(hdr["elo"])}</div>'
        f'<div class="{dcls}">{darrow} {abs(delta)} this season</div></div></div>'
        f'<div style="margin-top:1.1rem;display:flex;align-items:center;gap:14px">'
        f'<span class="ciq-faint">RECENT FORM</span>{form_chips(hdr["form"])}</div>'
        f'</div>',
        unsafe_allow_html=True,
    )


def player_header_card(name: str, meta_line: str, archetype: str | None = None,
                       rating: int | None = None) -> None:
    right = ""
    if rating is not None:
        right = (f'<div style="text-align:right"><div class="ciq-faint">OVERALL</div>'
                 f'<div style="font-family:Manrope;font-size:2.0rem;font-weight:800;color:{p.ACCENT};line-height:1.1">'
                 f'{_esc(rating)}</div></div>')
    arche = f'<div style="margin-top:0.7rem">{pill(archetype, "accent")}</div>' if archetype else ""
    st.markdown(
        f'<div class="ciq-entity">'
        f'<div style="display:flex;justify-content:space-between;align-items:flex-start;gap:1rem;flex-wrap:wrap">'
        f'<div style="display:flex;gap:14px;align-items:center">{_crest(name)}'
        f'<div><div class="name">{_esc(name)}</div><div class="meta">{_esc(meta_line)}</div>{arche}</div></div>'
        f'{right}</div></div>',
        unsafe_allow_html=True,
    )


# ------------------------------------------------------------------ player / sim card
def player_card(name: str, club: str, position: str, age: int,
                similarity: float | None = None, archetype: str | None = None) -> None:
    sim_html = ""
    if similarity is not None:
        sim_html = (f'<div style="text-align:right"><div class="sim">{similarity*100:.0f}%</div>'
                    f'<div class="sim-lab">similarity</div></div>')
    arche_html = pill(archetype, "accent") if archetype else ""
    st.markdown(
        f'<div class="ciq-pcard"><div><div class="nm">{_esc(name)}</div>'
        f'<div class="mt">{_esc(club)} · {_esc(position)} · Age {_esc(age)}</div>{arche_html}</div>'
        f'{sim_html}</div>',
        unsafe_allow_html=True,
    )


# ------------------------------------------------------------------ probability
def probability_card(label: str, prob: float, color: str, lead: bool = False) -> None:
    lead_cls = " lead" if lead else ""
    st.markdown(
        f'<div class="ciq-prob{lead_cls}">'
        f'<div class="row"><span class="plabel">{_esc(label)}</span>'
        f'<span class="pval" style="color:{color}">{prob*100:.0f}%</span></div>'
        f'<div class="track"><div class="fill" style="width:{prob*100:.0f}%;background:{color}"></div></div>'
        f'</div>',
        unsafe_allow_html=True,
    )


# ------------------------------------------------------------------ contributor row (SHAP)
def shap_factor(label: str, value: float, max_abs: float) -> None:
    """Signed contribution row centered on zero. +green pushes toward home win."""
    pos = value >= 0
    color = p.SUCCESS if pos else p.DANGER
    frac = 0 if max_abs == 0 else min(abs(value) / max_abs, 1.0)
    half = frac * 50  # each side up to 50% of the track
    left = 50 if pos else 50 - half
    sign = "+" if pos else "−"
    st.markdown(
        f'<div class="ciq-factor"><div class="txt">{_esc(label)}</div>'
        f'<div class="meter"><div style="position:absolute;left:50%;top:-3px;height:15px;'
        f'width:1px;background:{p.BORDER_STRONG}"></div>'
        f'<div class="bar" style="left:{left:.1f}%;width:{half:.1f}%;background:{color}"></div></div>'
        f'<div class="val {"val-pos" if pos else "val-neg"}">{sign}{abs(value):.2f}</div></div>',
        unsafe_allow_html=True,
    )


# ------------------------------------------------------------------ comparison card
def comparison_card(label: str, value: str, accent: str | None = None) -> None:
    color = accent or p.TEXT
    st.markdown(
        f'<div class="ciq-compare"><div class="c-lab">{_esc(label)}</div>'
        f'<div class="c-val" style="color:{color}">{_esc(value)}</div></div>',
        unsafe_allow_html=True,
    )


# ------------------------------------------------------------------ generic panel
@contextmanager
def panel(title: str | None = None):
    if title:
        st.markdown(f'<div class="ciq-cap">{_esc(title)}</div>', unsafe_allow_html=True)
    with st.container():
        yield


def caption(text: str) -> None:
    st.markdown(f'<div class="ciq-cap">{_esc(text)}</div>', unsafe_allow_html=True)


# Back-compat alias
@contextmanager
def chart_container(title: str | None = None):
    with panel(title):
        yield


def sample_badge() -> None:
    st.markdown(
        f'<div style="text-align:right;margin-top:-0.4rem">{pill("Sample data · illustrative", "gray")}</div>',
        unsafe_allow_html=True,
    )
