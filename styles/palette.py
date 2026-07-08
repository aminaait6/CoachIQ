"""CoachIQ design tokens — the single source of truth for color and type.

Premium, dark, enterprise analytics identity. Both the CSS layer (styles/theme.py)
and the Plotly charts (styles/charts.py) import from here so the whole product reads
as one system. Change a value once, it changes everywhere.
"""

# --- Core surfaces -------------------------------------------------------------
BG = "#0F172A"            # app background (slate-900)
SURFACE = "#1E293B"       # secondary panels / sidebar (slate-800)
CARD = "#111827"          # cards (gray-900)
SURFACE_2 = "#223049"     # nested / hover surface
ELEV = "#152033"          # slightly elevated panel

# --- Borders -------------------------------------------------------------------
BORDER = "rgba(148,163,184,0.14)"   # subtle hairline
BORDER_STRONG = "rgba(148,163,184,0.24)"

# --- Accent + semantic ---------------------------------------------------------
ACCENT = "#38BDF8"        # primary accent (sky-400)
ACCENT_SOFT = "#0EA5E9"   # deeper accent for fills
SUCCESS = "#22C55E"
WARNING = "#F59E0B"
DANGER = "#EF4444"

# Back-compat aliases used across charts/components
BLUE = ACCENT
BLUE_SOFT = ACCENT_SOFT
GREEN = SUCCESS
GREEN_SOFT = "#16A34A"
AMBER = WARNING
WIN = SUCCESS
DRAW = "#94A3B8"
LOSS = DANGER

# --- Text ----------------------------------------------------------------------
TEXT = "#F8FAFC"          # primary text
TEXT_SECONDARY = "#CBD5E1"  # secondary text
TEXT_MUTED = "#94A3B8"    # muted text
TEXT_FAINT = "#64748B"    # tertiary / captions

# --- Chart sequence (categorical) ---------------------------------------------
SEQ = [ACCENT, SUCCESS, WARNING, "#A78BFA", "#2DD4BF", "#F472B6"]

FONT_FAMILY = ("Inter, Manrope, 'IBM Plex Sans', -apple-system, BlinkMacSystemFont, "
               "'Segoe UI', Roboto, Helvetica, Arial, sans-serif")
