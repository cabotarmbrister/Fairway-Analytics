"""Hole-by-hole breakdown of a single round."""

from __future__ import annotations

import pandas as pd
from PySide6.QtCore import Qt
from PySide6.QtGui import QBrush, QColor, QFont
from PySide6.QtWidgets import QHBoxLayout, QHeaderView, QTableWidget, QTableWidgetItem

from fairway_analytics.charts import plots
from fairway_analytics.charts.canvas import ChartCanvas
from fairway_analytics.charts.style import OUTCOME_COLORS, OUTCOME_TEXT, outcome_for
from fairway_analytics.ui import actions
from fairway_analytics.ui.app_context import AppContext
from fairway_analytics.ui.formatting import fmt_date, fmt_int, fmt_ratio, fmt_signed
from fairway_analytics.ui.pages.dashboard import Navigator
from fairway_analytics.ui.theme import COLORS
from fairway_analytics.ui.widgets import Banner, Card, ResponsiveGrid, ScrollPage, StatCard, button, label

ROWS = ["Par", "Score", "To par", "Putts", "Fairway", "GIR", "Penalties"]


def _yes_no(v: object) -> str:
    if v is None or v is pd.NA or (isinstance(v, float) and pd.isna(v)):
        return ""
    return "✓" if bool(v) else "✗"


class RoundDetailPage(ScrollPage):
    def __init__(self, ctx: AppContext, nav: Navigator) -> None:
        super().__init__(ctx, "Round details")
        self.nav = nav
        self.round_id: int | None = None
        self.header_actions.addWidget(button("← Back to history", on_click=lambda: nav.go("history")))
        self.header_actions.addWidget(button("Edit round", on_click=self._edit))
        self.header_actions.addWidget(button("Delete", "Danger", self._delete))

        self.sample_banner = Banner("<b>Sample data:</b> this is a SYNTHETIC demo round, not a real result.")
        self.content.addWidget(self.sample_banner)

        self.cards = ResponsiveGrid(min_item_width=170, max_columns=6)
        self.c_score = StatCard("Score")
        self.c_to_par = StatCard("To par")
        self.c_putts = StatCard("Putts")
        self.c_fir = StatCard("Fairways")
        self.c_gir = StatCard("Greens in reg.")
        self.c_pen = StatCard("Penalties")
        for c in (self.c_score, self.c_to_par, self.c_putts, self.c_fir, self.c_gir, self.c_pen):
            self.cards.add(c)
        self.content.addWidget(self.cards)

        card = Card("Scorecard")
        self.scorecard = QTableWidget()
        self.scorecard.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.scorecard.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
        self.scorecard.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.scorecard.setShowGrid(True)
        self.scorecard.verticalHeader().setDefaultSectionSize(32)
        self.scorecard.horizontalHeader().setMinimumSectionSize(34)
        self.scorecard.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.scorecard.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        card.add(self.scorecard)
        legend = QHBoxLayout()
        legend.setSpacing(14)
        for name, color in OUTCOME_COLORS.items():
            sw = label("  ")
            sw.setFixedSize(14, 14)
            sw.setStyleSheet(f"background: {color}; border-radius: 3px;")
            legend.addWidget(sw)
            legend.addWidget(label(name, "Hint"))
        legend.addStretch(1)
        card.body.addLayout(legend)
        self.content.addWidget(card)

        chart_card = Card()
        self.chart = ChartCanvas(height=3.0, min_height=280)
        chart_card.add(self.chart)
        self.content.addWidget(chart_card)

        self.notes_card = Card("Notes")
        self.notes = label("", "Muted", wrap=True)
        self.notes_card.add(self.notes)
        self.content.addWidget(self.notes_card)
        self.content.addStretch(1)

    def show_round(self, round_id: int) -> None:
        self.round_id = round_id
        self.refresh_now()

    def refresh(self) -> None:
        if self.round_id is None:
            return
        data = self.ctx.data()
        rows = data.summary[data.summary["round_id"] == self.round_id]
        if rows.empty:  # round was deleted
            self.round_id = None
            self.nav.go("history")
            return
        r = rows.iloc[0]
        holes = data.holes[data.holes["round_id"] == self.round_id].sort_values("hole_number")

        self.title_label.setText(r["course_name"])
        tee = f"  ·  {r['tee_name']} tees" if r["tee_name"] else ""
        self.subtitle_label.setText(f"{r['date']:%A}, {fmt_date(r['date'])}{tee}  ·  {int(r['holes_played'])} holes")
        self.sample_banner.setVisible(bool(r["is_sample"]))

        self.c_score.set(str(int(r["score"])), f"Par {int(r['par'])}")
        self.c_to_par.set(fmt_signed(r["to_par"]), f"{(holes['strokes'] < holes['par']).sum()} under-par holes")
        if pd.notna(r["putts"]):
            self.c_putts.set(fmt_int(r["putts"]), f"{(holes['putts'] >= 3).sum()} three-putts")
        elif int(r["putts_recorded"]):
            self.c_putts.set(f"{r['putts_per18'] / 18:.2f}/hole", f"recorded on {int(r['putts_recorded'])} holes")
        else:
            self.c_putts.set(None, "Not recorded")
        self.c_fir.set(fmt_ratio(r["fairways_hit"], r["fairways_possible"]) if r["fairways_possible"] else None,
                       "par 4s & 5s" if r["fairways_possible"] else "Not recorded")
        self.c_gir.set(fmt_ratio(r["gir_hit"], r["gir_tracked"]) if r["gir_tracked"] else None,
                       "" if r["gir_tracked"] else "Not recorded")
        if pd.notna(r["penalties"]):
            self.c_pen.set(fmt_int(r["penalties"]))
        elif int(r["penalties_recorded"]):
            self.c_pen.set(f"{int(holes['penalty_strokes'].sum())}", f"on {int(r['penalties_recorded'])} recorded holes")
        else:
            self.c_pen.set(None, "Not recorded")

        self._fill_scorecard(holes)
        plots.plot_hole_by_hole(self.chart, holes)
        self.notes.setText(r["notes"] or "")
        hole_notes = [f"Hole {int(h['hole_number'])}: {h['notes']}" for _, h in holes.iterrows() if h["notes"]]
        if hole_notes:
            self.notes.setText("\n".join(([r["notes"]] if r["notes"] else []) + hole_notes))
        self.notes_card.setVisible(bool(self.notes.text()))

    def _fill_scorecard(self, holes: pd.DataFrame) -> None:
        t = self.scorecard
        t.clear()
        numbers = [int(n) for n in holes["hole_number"]]
        # Insert Out/In subtotals for 18-hole rounds.
        segments: list[tuple[str, pd.DataFrame]] = []
        if len(numbers) == 18:
            segments = [(str(n), holes[holes["hole_number"] == n]) for n in range(1, 10)]
            segments.append(("Out", holes[holes["hole_number"] <= 9]))
            segments += [(str(n), holes[holes["hole_number"] == n]) for n in range(10, 19)]
            segments.append(("In", holes[holes["hole_number"] >= 10]))
        else:
            segments = [(str(n), holes[holes["hole_number"] == n]) for n in numbers]
        segments.append(("Total", holes))

        t.setColumnCount(len(segments))
        t.setRowCount(len(ROWS))
        t.setHorizontalHeaderLabels([s[0] for s in segments])
        t.setVerticalHeaderLabels(ROWS)
        bold = QFont()
        bold.setBold(True)
        for c, (name, seg) in enumerate(segments):
            is_total = not name.isdigit()
            par, strokes = int(seg["par"].sum()), int(seg["strokes"].sum())
            putts = seg["putts"].dropna()
            pens = seg["penalty_strokes"].dropna()
            if is_total:
                fir = seg[(seg["par"] >= 4) & seg["fairway_hit"].notna()]
                gir = seg[seg["green_in_regulation"].notna()]
                values = [
                    str(par), str(strokes), fmt_signed(strokes - par),
                    str(int(putts.sum())) if len(putts) == len(seg) else (f"{int(putts.sum())}*" if len(putts) else "—"),
                    f"{int(fir['fairway_hit'].astype(bool).sum())}/{len(fir)}" if len(fir) else "—",
                    f"{int(gir['green_in_regulation'].astype(bool).sum())}/{len(gir)}" if len(gir) else "—",
                    str(int(pens.sum())) if len(pens) == len(seg) else (f"{int(pens.sum())}*" if len(pens) else "—"),
                ]
            else:
                h = seg.iloc[0]
                values = [
                    str(par), str(strokes), fmt_signed(strokes - par),
                    fmt_int(h["putts"]) if pd.notna(h["putts"]) else "",
                    _yes_no(h["fairway_hit"]) if par >= 4 else "–",
                    _yes_no(h["green_in_regulation"]),
                    fmt_int(h["penalty_strokes"]) if pd.notna(h["penalty_strokes"]) else "",
                ]
            for r, v in enumerate(values):
                item = QTableWidgetItem(v)
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                if is_total:
                    item.setBackground(QBrush(QColor("#F1F5F2")))
                    item.setFont(bold)
                if not is_total and r == 1:
                    outcome = outcome_for(strokes - par)
                    item.setBackground(QBrush(QColor(OUTCOME_COLORS[outcome])))
                    item.setForeground(QBrush(QColor(OUTCOME_TEXT[outcome])))
                    item.setFont(bold)
                    item.setToolTip(outcome)
                if not is_total and r in (4, 5) and v in ("✓", "✗"):
                    item.setForeground(QBrush(QColor(COLORS["good"] if v == "✓" else COLORS["bad"])))
                t.setItem(r, c, item)
        header = t.horizontalHeader()
        header.setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        t.setFixedHeight(t.horizontalHeader().sizeHint().height() + 32 * len(ROWS) + 4)
        t.setToolTip("* = total of the holes where this stat was recorded")

    def _edit(self) -> None:
        if self.round_id is not None:
            actions.edit_round(self, self.ctx, self.round_id)

    def _delete(self) -> None:
        if self.round_id is not None and actions.delete_round(self, self.ctx, self.round_id):
            self.round_id = None
            self.nav.go("history")
