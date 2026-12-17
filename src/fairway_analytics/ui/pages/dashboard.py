"""Dashboard: headline stats and key trends."""

from __future__ import annotations

from typing import Protocol

from fairway_analytics.analytics.filters import RoundFilter
from fairway_analytics.analytics.insights import generate_insights
from fairway_analytics.analytics.metrics import Overview, TypedAverage, overview
from fairway_analytics.analytics.trends import rolling_mean, rolling_pooled_pct
from fairway_analytics.charts import plots
from fairway_analytics.charts.canvas import ChartCanvas
from fairway_analytics.ui import actions
from fairway_analytics.ui.app_context import AppContext
from fairway_analytics.ui.formatting import fmt_date, fmt_signed
from fairway_analytics.ui.widgets import (
    Banner,
    Card,
    EmptyState,
    FilterBar,
    InsightCard,
    ResponsiveGrid,
    ScrollPage,
    StatCard,
    button,
    label,
)


class Navigator(Protocol):
    def open_round(self, round_id: int) -> None: ...
    def go(self, name: str) -> None: ...


def typed_value(avg: dict[int, TypedAverage], digits: int = 1) -> tuple[str | None, str]:
    """Prefer the 18-hole average; mention the 9-hole one in the detail line."""
    a18, a9 = avg.get(18), avg.get(9)
    if a18 and a18.value is not None:
        detail = f"18-hole rounds ({a18.n})"
        if a9 and a9.value is not None:
            detail += f"  ·  9-hole: {a9.value:.{digits}f}"
        return f"{a18.value:.{digits}f}", detail
    if a9 and a9.value is not None:
        return f"{a9.value:.{digits}f}", f"9-hole rounds ({a9.n})"
    return None, ""


class DashboardPage(ScrollPage):
    def __init__(self, ctx: AppContext, nav: Navigator) -> None:
        super().__init__(ctx, "Dashboard", "Your game at a glance.")
        self.nav = nav
        self.filter = RoundFilter()
        self.header_actions.addWidget(button("Import spreadsheet", on_click=lambda: actions.import_files(self, ctx)))
        self.header_actions.addWidget(button("+ Add round", "Primary", lambda: self._add_round()))

        self.banner = Banner("", "Remove sample data", lambda: actions.remove_sample_data(self, ctx))
        self.content.addWidget(self.banner)
        self.filters = FilterBar()
        self.filters.changed.connect(self._filter_changed)
        self.content.addWidget(self.filters)

        self.empty = EmptyState(
            "Welcome to Fairway Analytics",
            "Track your rounds and see how your game is changing. Start by importing your golf "
            "spreadsheet, entering a round by hand, or exploring with sample data.",
            [("Import spreadsheet", "Primary", lambda: actions.import_files(self, ctx)),
             ("Add a round", None, self._add_round),
             ("Get blank template", None, lambda: actions.save_template(self)),
             ("Try sample data", None, lambda: actions.load_sample_data(self, ctx))],
        )
        self.content.addWidget(self.empty)
        self.no_match = EmptyState("No rounds match these filters",
                                   "Try a wider date range or a different course.",
                                   [("Reset filters", "Primary", self.filters.reset)])
        self.content.addWidget(self.no_match)

        self.cards = ResponsiveGrid(min_item_width=230, max_columns=4)
        self.c_rounds = StatCard("Rounds played")
        self.c_avg = StatCard("Average score", "Mean total strokes. 9- and 18-hole rounds are averaged separately.")
        self.c_to_par = StatCard("Average vs par", "Total strokes over par divided by holes played, times 18.")
        self.c_best = StatCard("Best round", "Lowest 18-hole score (9-hole if no 18-hole rounds).")
        self.c_putts = StatCard("Putts per round", "Average total putts in rounds where putts were recorded on every hole.")
        self.c_fir = StatCard("Fairways hit", "Fairways hit / par-4 and par-5 holes where the result was recorded.")
        self.c_gir = StatCard("Greens in regulation", "Greens hit in regulation / holes where GIR was recorded.")
        self.c_pen = StatCard("Penalties per round", "Average penalty strokes in rounds where penalties were recorded on every hole.")
        for c in (self.c_rounds, self.c_avg, self.c_to_par, self.c_best, self.c_putts, self.c_fir, self.c_gir, self.c_pen):
            self.cards.add(c)
        self.content.addWidget(self.cards)

        self.highlights_title = label("Highlights", "SectionTitle")
        self.content.addWidget(self.highlights_title)
        self.highlights = ResponsiveGrid(min_item_width=320, max_columns=3, spacing=12)
        self.content.addWidget(self.highlights)

        self.charts = ResponsiveGrid(min_item_width=340, max_columns=3)
        self.score_chart = ChartCanvas(height=3.2, min_height=300)
        self.putts_chart = ChartCanvas()
        self.fir_chart = ChartCanvas()
        self.gir_chart = ChartCanvas()
        score_card = Card()
        score_card.add(self.score_chart)
        self.charts.add(score_card, full_width=True)
        for canvas in (self.putts_chart, self.fir_chart, self.gir_chart):
            card = Card(margins=12)
            card.add(canvas)
            self.charts.add(card)
        self.content.addWidget(self.charts)
        self.content.addStretch(1)

    def _add_round(self) -> None:
        rid = actions.add_round(self, self.ctx)
        if rid is not None:
            self.nav.open_round(rid)

    def _filter_changed(self, f: RoundFilter) -> None:
        self.filter = f
        self.refresh()

    def refresh(self) -> None:
        data = self.ctx.data()
        self.filters.set_courses(sorted(data.summary["course_name"].unique()) if not data.empty else [])
        has_any = not data.empty
        summary = self.filter.apply(data.summary) if has_any else data.summary
        has_rows = not summary.empty

        n_sample = int(summary["is_sample"].sum()) if has_rows else 0
        self.banner.setVisible(n_sample > 0)
        if n_sample:
            self.banner.text.setText(
                f"<b>Sample data:</b> {n_sample} of these rounds are SYNTHETIC demo rounds, not real results.")
        self.filters.setVisible(has_any)
        self.empty.setVisible(not has_any)
        self.no_match.setVisible(has_any and not has_rows)
        for w in (self.cards, self.charts, self.highlights, self.highlights_title):
            w.setVisible(has_rows)
        if not has_rows:
            return

        ov = overview(summary, data.holes)
        self._fill_cards(ov)
        insights = generate_insights(summary, data.holes, ov)[:3]
        self.highlights.clear()
        for ins in insights:
            self.highlights.add(InsightCard(ins.title, ins.detail, ins.tone))
        self.highlights_title.setVisible(bool(insights))
        self.highlights.setVisible(bool(insights))

        plots.plot_score_trend(self.score_chart, summary, windows=(5,))
        plots.plot_metric_trend(
            self.putts_chart, summary, title="Putting", column="putts_per18", ylabel="Putts per 18 holes",
            rolling=rolling_mean(summary, "putts_per18", 5), value_fmt=lambda v: f"{v:.1f}")
        plots.plot_metric_trend(
            self.fir_chart, summary, title="Fairway accuracy", column="fir_pct", ylabel="Fairways hit",
            rolling=rolling_pooled_pct(summary, "fairways_hit", "fairways_possible", 5),
            value_fmt=lambda v: f"{v:.0f}%", is_percent=True)
        plots.plot_metric_trend(
            self.gir_chart, summary, title="Greens in regulation", column="gir_pct", ylabel="Greens hit",
            rolling=rolling_pooled_pct(summary, "gir_hit", "gir_tracked", 5),
            value_fmt=lambda v: f"{v:.0f}%", is_percent=True)

    def _fill_cards(self, ov: Overview) -> None:
        parts = []
        if ov.rounds_18:
            parts.append(f"{ov.rounds_18} × 18 holes")
        if ov.rounds_9:
            parts.append(f"{ov.rounds_9} × 9 holes")
        self.c_rounds.set(str(ov.rounds_total), "  ·  ".join(parts))

        self.c_avg.set(*typed_value(ov.avg_score))
        if ov.avg_to_par_per18 is not None:
            note = "per 18 holes" + (" (9-hole rounds scaled ×2)" if ov.rounds_9 and ov.rounds_18 else "")
            self.c_to_par.set(fmt_signed(ov.avg_to_par_per18, 1), note)
        else:
            self.c_to_par.set(None)

        b = ov.best_round
        if b:
            self.c_best.set(f"{b.score} ({fmt_signed(b.to_par)})",
                            f"{b.course_name}  ·  {fmt_date(b.date)}" + ("" if b.holes_played == 18 else "  ·  9 holes"))
        else:
            self.c_best.set(None)

        value, detail = typed_value(ov.avg_putts)
        if value is None and ov.putts_per18 is not None:
            value, detail = f"{ov.putts_per18:.1f}", "per 18 holes (some holes not recorded)"
        if value is not None and ov.putts_per_hole is not None:
            detail += f"  ·  {ov.putts_per_hole:.2f} per hole"
        self.c_putts.set(value, detail)

        self.c_fir.set(f"{ov.fir_pct:.0f}%" if ov.fir_pct is not None else None,
                       f"of {ov.fir_opportunities} par-4/5 holes tracked" if ov.fir_opportunities else
                       "Record fairway_hit to see this")
        self.c_gir.set(f"{ov.gir_pct:.0f}%" if ov.gir_pct is not None else None,
                       f"of {ov.gir_opportunities} holes tracked" if ov.gir_opportunities else
                       "Record green_in_regulation to see this")
        value, detail = typed_value(ov.avg_penalties)
        if value is None and ov.penalties_per18 is not None:
            value, detail = f"{ov.penalties_per18:.1f}", "per 18 holes (some holes not recorded)"
        self.c_pen.set(value, detail)
