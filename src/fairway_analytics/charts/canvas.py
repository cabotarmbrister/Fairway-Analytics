"""A Matplotlib canvas widget with hover tooltips."""

from __future__ import annotations

import os
from collections.abc import Sequence
from dataclasses import dataclass

os.environ.setdefault("QT_API", "pyside6")

import numpy as np
from matplotlib.axes import Axes
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from matplotlib.patches import Rectangle
from PySide6.QtWidgets import QSizePolicy

from fairway_analytics.charts.style import INK, INK_SECONDARY, apply_defaults

apply_defaults()

HOVER_RADIUS_PX = 14


@dataclass
class _PointTarget:
    ax: Axes
    xy: np.ndarray  # data coordinates, shape (n, 2)
    labels: list[str]


@dataclass
class _BarTarget:
    ax: Axes
    bars: list[Rectangle]
    labels: list[str]


class ChartCanvas(FigureCanvasQTAgg):
    """Figure canvas that shows a tooltip when the mouse nears a data point or bar."""

    def __init__(self, height: float = 2.8, min_height: int = 240) -> None:
        self.figure = Figure(figsize=(6, height), dpi=100, layout="constrained")
        super().__init__(self.figure)
        self.setMinimumHeight(min_height)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self._points: list[_PointTarget] = []
        self._bars: list[_BarTarget] = []
        self._annotation = None
        self.mpl_connect("motion_notify_event", self._on_move)
        self.mpl_connect("figure_leave_event", lambda _e: self._hide())

    def wheelEvent(self, event) -> None:  # noqa: N802
        # Matplotlib's canvas swallows wheel events; pass them to the scroll area instead.
        event.ignore()

    # ------------------------------------------------------------- building
    def reset(self) -> Axes:
        """Clear the figure and return a fresh single Axes."""
        self.figure.clear()
        self._points.clear()
        self._bars.clear()
        self._annotation = None
        return self.figure.add_subplot(111)

    def add_point_hover(self, ax: Axes, xs: Sequence[float], ys: Sequence[float], labels: Sequence[str]) -> None:
        xy = np.column_stack([np.asarray(xs, dtype=float), np.asarray(ys, dtype=float)])
        keep = ~np.isnan(xy).any(axis=1)
        self._points.append(_PointTarget(ax, xy[keep], [l for l, k in zip(labels, keep, strict=False) if k]))

    def add_bar_hover(self, ax: Axes, bars: Sequence[Rectangle], labels: Sequence[str]) -> None:
        self._bars.append(_BarTarget(ax, list(bars), list(labels)))

    def title(self, text: str) -> None:
        """Chart title at the figure's left edge, so it lines up with the card's own text."""
        self.figure.suptitle(text, x=0.012, ha="left", fontsize=11, fontweight="bold", color=INK)

    def legend(self, ax: Axes, handles: Sequence | None = None, ncols: int = 4) -> None:
        """Legend in its own row beneath the plot (never overlaps the title or data)."""
        h, labels = ax.get_legend_handles_labels() if handles is None else (handles, None)
        if labels is not None:
            seen = dict(zip(labels, h, strict=False))  # drop duplicate entries
            self.figure.legend(list(seen.values()), list(seen.keys()), loc="outside lower center",
                               ncols=ncols, frameon=False)
        else:
            self.figure.legend(handles=h, loc="outside lower center", ncols=ncols, frameon=False)

    def show_message(self, title: str, message: str) -> None:
        """Render a friendly 'not enough data' placeholder instead of a chart."""
        ax = self.reset()
        ax.set_axis_off()
        self.title(title)
        ax.text(0.5, 0.45, message, ha="center", va="center", color=INK_SECONDARY,
                fontsize=10, wrap=True, transform=ax.transAxes)
        self.draw_idle()

    # --------------------------------------------------------------- hover
    def _ensure_annotation(self, ax: Axes):  # type: ignore[no-untyped-def]
        if self._annotation is None or self._annotation.axes is not ax:
            if self._annotation is not None:
                self._annotation.remove()
            self._annotation = ax.annotate(
                "",
                xy=(0, 0),
                xytext=(12, 12),
                textcoords="offset points",
                fontsize=9,
                color=INK,
                bbox={"boxstyle": "round,pad=0.5", "fc": "#FFFFFF", "ec": "#C4CCC6", "lw": 0.8},
                zorder=100,
                annotation_clip=False,
            )
        return self._annotation

    def _hide(self) -> None:
        if self._annotation is not None and self._annotation.get_visible():
            self._annotation.set_visible(False)
            self.draw_idle()

    def _on_move(self, event) -> None:  # type: ignore[no-untyped-def]
        if event.inaxes is None:
            self._hide()
            return
        best: tuple[float, Axes, tuple[float, float], str] | None = None
        for target in self._points:
            if target.ax is not event.inaxes or not len(target.xy):
                continue
            disp = target.ax.transData.transform(target.xy)
            d = np.hypot(disp[:, 0] - event.x, disp[:, 1] - event.y)
            i = int(np.argmin(d))
            if d[i] <= HOVER_RADIUS_PX and (best is None or d[i] < best[0]):
                best = (float(d[i]), target.ax, tuple(target.xy[i]), target.labels[i])
        if best is None:
            for target in self._bars:
                if target.ax is not event.inaxes:
                    continue
                for bar, label in zip(target.bars, target.labels, strict=False):
                    if bar.contains(event)[0]:
                        x = bar.get_x() + bar.get_width() / 2
                        y = bar.get_y() + bar.get_height()
                        best = (0.0, target.ax, (x, y), label)
                        break
        if best is None:
            self._hide()
            return
        _, ax, xy, label = best
        ann = self._ensure_annotation(ax)
        ann.xy = xy
        ann.set_text(label)
        # Flip the tooltip to the left when near the right edge.
        x_frac = ax.transAxes.inverted().transform(ax.transData.transform(xy))[0]
        ann.set_position((-12, 12) if x_frac > 0.65 else (12, 12))
        ann.set_horizontalalignment("right" if x_frac > 0.65 else "left")
        ann.set_visible(True)
        self.draw_idle()
