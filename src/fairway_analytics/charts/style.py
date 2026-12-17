"""Chart palette and Matplotlib defaults.

Series colours were checked with a CVD/contrast validator: green, orange and
blue pass all-pairs colour-blind separation on white. Orange sits just under
3:1 contrast, so it is only used alongside a legend and a distinct line style.
"""

from __future__ import annotations

import matplotlib as mpl

SURFACE = "#FFFFFF"
INK = "#1C2B22"
INK_SECONDARY = "#5F6B64"
GRID = "#E7EBE8"
AXIS = "#C4CCC6"

SERIES_1 = "#1F7A4D"  # brand green - primary series
SERIES_2 = "#F47230"  # orange - comparison / rolling average
SERIES_3 = "#257DE0"  # blue - second comparison
POINT_FILL = "#9CC9B0"  # light green for individual-round dots

# Diverging scale for hole results: blue = under par, grey = par, warm = over.
OUTCOME_COLORS = {
    "Eagle or better": "#1757AC",
    "Birdie": "#519CED",
    "Par": "#D9DED9",
    "Bogey": "#F6B98F",
    "Double bogey": "#E8743B",
    "Triple+": "#B8322A",
}
# Text colour that stays readable on each outcome fill.
OUTCOME_TEXT = {
    "Eagle or better": "#FFFFFF",
    "Birdie": "#0B1F33",
    "Par": INK,
    "Bogey": "#3A1F0E",
    "Double bogey": "#FFFFFF",
    "Triple+": "#FFFFFF",
}


def outcome_for(to_par: int) -> str:
    if to_par <= -2:
        return "Eagle or better"
    if to_par == -1:
        return "Birdie"
    if to_par == 0:
        return "Par"
    if to_par == 1:
        return "Bogey"
    if to_par == 2:
        return "Double bogey"
    return "Triple+"


PREFERRED_FONTS = ["Segoe UI", "Helvetica Neue", "Helvetica", "Arial", "DejaVu Sans"]


def _available_fonts() -> list[str]:
    """Preferred fonts that are actually installed (avoids findfont warnings)."""
    from matplotlib import font_manager

    installed = {f.name for f in font_manager.fontManager.ttflist}
    fonts = [f for f in PREFERRED_FONTS if f in installed]
    return fonts or ["DejaVu Sans"]


def apply_defaults() -> None:
    mpl.rcParams.update(
        {
            "font.family": _available_fonts(),
            "font.size": 9.5,
            "axes.facecolor": SURFACE,
            "figure.facecolor": SURFACE,
            "axes.edgecolor": AXIS,
            "axes.labelcolor": INK_SECONDARY,
            "axes.titlecolor": INK,
            "axes.titlesize": 11,
            "axes.titleweight": "bold",
            "axes.titlelocation": "left",
            "axes.titlepad": 10,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.grid": True,
            "axes.grid.axis": "y",
            "axes.axisbelow": True,
            "grid.color": GRID,
            "grid.linewidth": 0.8,
            "xtick.color": INK_SECONDARY,
            "ytick.color": INK_SECONDARY,
            "xtick.major.size": 0,
            "ytick.major.size": 0,
            "legend.frameon": False,
            "legend.fontsize": 8.5,
            "lines.linewidth": 2.0,
            "lines.solid_capstyle": "round",
        }
    )
