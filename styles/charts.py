"""Shared Plotly styling so every chart matches the CoachIQ theme.

Import `style_fig` and pass any figure through it before st.plotly_chart, or use
the small chart builders here. Keeping this centralized means charts never drift
from the palette.
"""
from __future__ import annotations

import plotly.graph_objects as go

from styles import palette as p


def style_fig(fig: go.Figure, height: int = 340, title: str | None = None) -> go.Figure:
    """Apply the dark CoachIQ look to any Plotly figure."""
    fig.update_layout(
        template="plotly_dark",
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(family=p.FONT_FAMILY, color=p.TEXT, size=13),
        title=dict(text=title or "", font=dict(size=15, color=p.TEXT)) if title else None,
        margin=dict(l=10, r=10, t=30 if title else 10, b=10),
        height=height,
        colorway=p.SEQ,
        legend=dict(bgcolor="rgba(0,0,0,0)", font=dict(color=p.TEXT_MUTED)),
        hoverlabel=dict(bgcolor=p.SURFACE_2, font=dict(color=p.TEXT, family=p.FONT_FAMILY)),
    )
    fig.update_xaxes(gridcolor=p.BORDER, zerolinecolor=p.BORDER, linecolor=p.BORDER,
                     tickfont=dict(color=p.TEXT_MUTED))
    fig.update_yaxes(gridcolor=p.BORDER, zerolinecolor=p.BORDER, linecolor=p.BORDER,
                     tickfont=dict(color=p.TEXT_MUTED))
    return fig


def radar(categories: list[str], values: list[float], name: str,
          color: str = p.ACCENT, compare_values: list[float] | None = None,
          compare_name: str | None = None, compare_color: str = p.WARNING) -> go.Figure:
    """Radar/spider chart for player or team profiles (0-100 scale)."""
    fig = go.Figure()

    def _closed(vals):
        return vals + [vals[0]]

    cats = categories + [categories[0]]
    fig.add_trace(go.Scatterpolar(
        r=_closed(values), theta=cats, fill="toself", name=name,
        line=dict(color=color, width=2), fillcolor=_rgba(color, 0.25),
    ))
    if compare_values is not None:
        fig.add_trace(go.Scatterpolar(
            r=_closed(compare_values), theta=cats, fill="toself",
            name=compare_name or "Comparison",
            line=dict(color=compare_color, width=2), fillcolor=_rgba(compare_color, 0.18),
        ))
    fig.update_layout(
        polar=dict(
            bgcolor="rgba(0,0,0,0)",
            radialaxis=dict(visible=True, range=[0, 100], gridcolor=p.BORDER,
                            tickfont=dict(color=p.TEXT_FAINT, size=10)),
            angularaxis=dict(gridcolor=p.BORDER, tickfont=dict(color=p.TEXT_MUTED, size=11)),
        ),
    )
    return style_fig(fig, height=360)


def _rgba(hex_color: str, alpha: float) -> str:
    h = hex_color.lstrip("#")
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return f"rgba({r},{g},{b},{alpha})"
