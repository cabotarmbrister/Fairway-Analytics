"""Advanced analytics: trends, distributions, breakdowns and comparisons."""

from __future__ import annotations

import pandas as pd
from PySide6.QtWidgets import QVBoxLayout, QWidget

from fairway_analytics.analytics.breakdowns import (
    best_worst_rounds,
    course_performance,
    par_type_performance,
    scoring_distribution,
    trouble_holes,
)
from fairway_analytics.analytics.filters import RoundFilter
from fairway_analytics.analytics.insights import generate_insights
from fairway_analytics.analytics.metrics import overview
from fairway_analytics.analytics.round_summary import holes_with_context
from fairway_analytics.analytics.trends import (
    linear_trend,
    monthly_average,
    recent_vs_older,
    rolling_mean,
    rolling_pooled_pct,
)
from fairway_analytics.charts import plots
from fairway_analytics.charts.canvas import ChartCanvas
from fairway_analytics.ui import actions
from fairway_analytics.ui.app_context import AppContext
from fairway_analytics.ui.formatting import DASH, fmt_date, fmt_num, fmt_pct, fmt_signed
from fairway_analytics.ui.pages.dashboard import Navigator
from fairway_analytics.ui.theme import COLORS
from fairway_analytics.ui.widgets import (
    Banner,
    Card,
    EmptyState,
    FilterBar,
    InsightCard,
    ResponsiveGrid,
    ScrollPage,
    StatCard,
    fill_table,
    label,
    make_table,
)

MIN_ROUNDS = 3


def _chart_card(canvas: ChartCanvas, note: str | None = None) -> Card:
    card = Card(margins=12)
    card.add(canvas)
    if note:
        card.add(label(note, "Hint", wrap=True))
    return card


class AnalyticsPage(ScrollPage):
    def __init__(self, ctx: AppContext, nav: Navigator) -> None:
        super().__init__(ctx, "Analytics", "Dig into trends, strengths and the parts of your game to work on.")
        self.nav = nav
        self.filter = RoundFilter()

        self.banner = Banner("", "Remove sample data", lambda: actions.remove_sample_data(self, ctx))
        self.content.addWidget(self.banner)
        self.filters = FilterBar()
        self.filters.changed.connect(self._filter_changed)
        self.content.addWidget(self.filters)
        self.empty = EmptyState(
            "Not enough rounds yet",
            f"Analytics need at least {MIN_ROUNDS} rounds. Import your spreadsheet or add rounds to get started.",
            [("Import spreadsheet", "Primary", lambda: actions.import_files(self, ctx)),
             ("Try sample data", None, lambda: actions.load_sample_data(self, ctx))])
        self.content.addWidget(self.empty)

        self.body = QWidget()
        self.body.setObjectName("ScrollContent")
        b = QVBoxLayout(self.body)
        b.setContentsMargins(0, 0, 0, 0)
        b.setSpacing(16)
        self.content.addWidget(self.body)
        self.content.addStretch(1)

        # 1. Observations
        b.addWidget(label("What the numbers say", "SectionTitle"))
        b.addWidget(label("Observations drawn only from your own rounds. This app does not calculate an "
                          "official handicap index or strokes gained (those need course ratings and "
                          "shot-by-shot data).", "Hint", wrap=True))
        self.insights = ResponsiveGrid(min_item_width=330, max_columns=3, spacing=12)
        b.addWidget(self.insights)

        # 2. Scoring over time
        b.addWidget(label("Scoring over time", "SectionTitle"))
        self.rolling_chart = ChartCanvas(height=3.2, min_height=300)
        self.monthly_chart = ChartCanvas()
        grid = ResponsiveGrid(min_item_width=460, max_columns=2)
        grid.add(_chart_card(self.rolling_chart,
                             "Each dot is a round. Rolling averages smooth out good and bad days."), full_width=True)
        grid.add(_chart_card(self.monthly_chart))
        self.trend_card = Card("Improvement trend")
        self.trend_value = label("", "StatValue")
        self.trend_text = label("", "Muted", wrap=True)
        self.trend_card.add(self.trend_value)
        self.trend_card.add(self.trend_text)
        self.trend_card.body.addStretch(1)
        grid.add(self.trend_card)
        b.addWidget(grid)

        # 3. Best & worst
        bw = ResponsiveGrid(min_item_width=460, max_columns=2)
        self.best_table = make_table()
        self.worst_table = make_table()
        c1 = Card("Best rounds", "Ranked by score vs par per 18 holes, so 9- and 18-hole rounds compare fairly.")
        c1.add(self.best_table)
        c2 = Card("Toughest rounds", "The highest scores vs par per 18 holes, for comparison.")
        c2.add(self.worst_table)
        bw.add(c1)
        bw.add(c2)
        b.addWidget(bw)

        # 4-6. Putting, fairways, GIR
        b.addWidget(label("Short game & ball striking", "SectionTitle"))
        self.putts_chart = ChartCanvas()
        self.fir_chart = ChartCanvas()
        self.gir_chart = ChartCanvas()
        self.pen_chart = ChartCanvas()
        g2 = ResponsiveGrid(min_item_width=460, max_columns=2)
        g2.add(_chart_card(self.putts_chart))
        g2.add(_chart_card(self.fir_chart, "Line = fairways hit ÷ fairways tracked over the last 5 rounds that tracked them."))
        g2.add(_chart_card(self.gir_chart))
        g2.add(_chart_card(self.pen_chart))
        b.addWidget(g2)
        self.short_cards = ResponsiveGrid(min_item_width=210, max_columns=4)
        self.c_putt_gir = StatCard("Putts per GIR", "Average putts on holes where the green was hit in regulation.")
        self.c_three = StatCard("Three-putt rate", "Share of holes (with putts recorded) needing 3 or more putts.")
        self.c_one = StatCard("One-putt rate", "Share of holes (with putts recorded) finished with 0 or 1 putts.")
        self.c_scramble = StatCard("Scrambling", "Par or better on holes where the green was missed in regulation.")
        for c in (self.c_putt_gir, self.c_three, self.c_one, self.c_scramble):
            self.short_cards.add(c)
        b.addWidget(self.short_cards)

        # 7. Distribution
        b.addWidget(label("Scoring patterns", "SectionTitle"))
        self.dist_chart = ChartCanvas()
        self.hist_chart = ChartCanvas()
        g3 = ResponsiveGrid(min_item_width=460, max_columns=2)
        g3.add(_chart_card(self.dist_chart))
        g3.add(_chart_card(self.hist_chart))
        b.addWidget(g3)

        # 8-9. Course & par type
        self.course_chart = ChartCanvas(height=3.0)
        self.par_chart = ChartCanvas()
        g4 = ResponsiveGrid(min_item_width=460, max_columns=2)
        g4.add(_chart_card(self.course_chart))
        g4.add(_chart_card(self.par_chart))
        b.addWidget(g4)
        self.course_table = make_table()
        cc = Card("Course breakdown")
        cc.add(self.course_table)
        b.addWidget(cc)

        # 10. Consistency
        b.addWidget(label("Consistency", "SectionTitle"))
        self.cons_cards = ResponsiveGrid(min_item_width=230, max_columns=3)
        self.c_sd18 = StatCard("Std. deviation (18-hole)", "Sample standard deviation of 18-hole scores.")
        self.c_sdall = StatCard("Std. deviation (per 18)", "Sample standard deviation of score vs par per 18 holes, all rounds.")
        self.c_range = StatCard("Typical range (18-hole)", "Middle 50% of 18-hole scores (25th to 75th percentile).")
        for c in (self.c_sd18, self.c_sdall, self.c_range):
            self.cons_cards.add(c)
        b.addWidget(self.cons_cards)
        self.cons_chart = ChartCanvas()
        b.addWidget(_chart_card(self.cons_chart, "Standard deviation measures how much your scores vary. "
                                                  "A falling line means you're becoming more consistent."))

        # 12. Recent vs older + trouble holes
        b.addWidget(label("Recent form & trouble spots", "SectionTitle"))
        g5 = ResponsiveGrid(min_item_width=460, max_columns=2)
        self.recent_card = Card("Recent vs earlier rounds", "Your last 10 rounds compared with everything before them.")
        self.recent_table = make_table()
        self.recent_card.add(self.recent_table)
        self.trouble_card = Card("Trouble holes", "Holes played at least twice, ranked by average score vs par.")
        self.trouble_table = make_table()
        self.trouble_card.add(self.trouble_table)
        g5.add(self.recent_card)
        g5.add(self.trouble_card)
        b.addWidget(g5)

        self.par_card = Card("Par 3s, 4s and 5s")
        self.par_table = make_table()
        self.par_card.add(self.par_table)
        b.addWidget(self.par_card)

    def _filter_changed(self, f: RoundFilter) -> None:
        self.filter = f
        self.refresh()

    # ------------------------------------------------------------------ data
    def refresh(self) -> None:
        data = self.ctx.data()
        self.filters.set_courses(sorted(data.summary["course_name"].unique()) if not data.empty else [])
        summary = self.filter.apply(data.summary) if not data.empty else data.summary
        enough = len(summary) >= MIN_ROUNDS
        self.filters.setVisible(not data.empty)
        self.empty.setVisible(not enough)
        self.body.setVisible(enough)
        n_sample = int(summary["is_sample"].sum()) if not summary.empty else 0
        self.banner.setVisible(n_sample > 0)
        self.banner.text.setText(f"<b>Sample data:</b> {n_sample} of these rounds are SYNTHETIC demo rounds.")
        if not enough:
            return

        holes = data.holes[data.holes["round_id"].isin(summary["round_id"])]
        hctx = holes_with_context(summary, holes)
        ov = overview(summary, holes)

        self.insights.clear()
        insights = generate_insights(summary, holes, ov)
        for ins in insights:
            self.insights.add(InsightCard(ins.title, ins.detail, ins.tone))
        if not insights:
            self.insights.add(InsightCard("Keep logging rounds", "Observations appear once there is enough data."))

        # Scoring over time
        plots.plot_score_trend(self.rolling_chart, summary, windows=(5, 10),
                               title="Rolling 5- and 10-round averages")
        mixed = summary["holes_played"].nunique() > 1
        col = "to_par_per18" if mixed else "score"
        plots.plot_monthly_average(
            self.monthly_chart, monthly_average(summary, col),
            title="Scoring average by month" + (" (vs par, per 18)" if mixed else ""),
            ylabel="Strokes vs par per 18" if mixed else "Average score", signed_axis=mixed)
        trend = linear_trend(summary)
        if trend is None:
            self.trend_value.setText(DASH)
            self.trend_text.setText("Needs at least 5 rounds spread over two weeks or more.")
        else:
            v = trend.slope_per_30_days
            self.trend_value.setText(f"{v:+.1f} / month")
            color = COLORS["good"] if v < -0.1 else COLORS["bad"] if v > 0.1 else COLORS["ink"]
            self.trend_value.setStyleSheet(f"color: {color};")
            direction = "improving" if v < -0.1 else "getting higher" if v > 0.1 else "holding steady"
            self.trend_text.setText(
                f"Your score vs par (per 18 holes) is {direction}: the best-fit line through "
                f"{trend.rounds} rounds over {trend.days} days changes by {v:+.2f} strokes every 30 days. "
                "Negative is better.")

        # Best / worst
        best, worst = best_worst_rounds(summary, 5)
        for table, df in ((self.best_table, best), (self.worst_table, worst)):
            fill_table(table, ["Date", "Course", "Holes", "Score", "To par", "Per 18"],
                       [[fmt_date(r["date"]), r["course_name"], int(r["holes_played"]), int(r["score"]),
                         fmt_signed(r["to_par"]), fmt_signed(r["to_par_per18"], 1)] for _, r in df.iterrows()],
                       stretch_column=1)

        # Short game charts
        plots.plot_metric_trend(self.putts_chart, summary, title="Putts per 18 holes", column="putts_per18",
                                ylabel="Putts per 18", rolling=rolling_mean(summary, "putts_per18", 5),
                                value_fmt=lambda v: f"{v:.1f}")
        plots.plot_metric_trend(self.fir_chart, summary, title="Fairways hit", column="fir_pct",
                                ylabel="Fairways hit",
                                rolling=rolling_pooled_pct(summary, "fairways_hit", "fairways_possible", 5),
                                value_fmt=lambda v: f"{v:.0f}%", is_percent=True)
        plots.plot_metric_trend(self.gir_chart, summary, title="Greens in regulation", column="gir_pct",
                                ylabel="Greens hit", rolling=rolling_pooled_pct(summary, "gir_hit", "gir_tracked", 5),
                                value_fmt=lambda v: f"{v:.0f}%", is_percent=True)
        plots.plot_penalties(self.pen_chart, summary)
        self.c_putt_gir.set(fmt_num(ov.putts_per_gir, 2) if ov.putts_per_gir is not None else None,
                            "lower is better")
        self.c_three.set(fmt_pct(ov.three_putt_pct) if ov.three_putt_pct is not None else None, "of holes")
        self.c_one.set(fmt_pct(ov.one_putt_pct) if ov.one_putt_pct is not None else None, "of holes")
        self.c_scramble.set(fmt_pct(ov.scrambling_pct) if ov.scrambling_pct is not None else None,
                            f"{ov.scrambling_opportunities} missed greens" if ov.scrambling_opportunities else "")

        # Distribution
        plots.plot_outcome_distribution(self.dist_chart, scoring_distribution(holes))
        plots.plot_score_histogram(self.hist_chart, summary)

        # Course & par
        cp = course_performance(summary)
        plots.plot_course_performance(self.course_chart, cp)
        fill_table(self.course_table,
                   ["Course", "Rounds", "Avg 18-hole score", "Best 18", "Vs par / 18", "Fairways", "GIR", "Putts / 18",
                    "Last played"],
                   [[r["course_name"], int(r["rounds"]), fmt_num(r["avg_score_18"]),
                     DASH if pd.isna(r["best_score_18"]) else int(r["best_score_18"]),
                     fmt_signed(r["avg_to_par_per18"], 1), fmt_pct(r["fir_pct"]), fmt_pct(r["gir_pct"]),
                     fmt_num(r["putts_per18"]), fmt_date(r["last_played"])] for _, r in cp.iterrows()])
        pt = par_type_performance(holes)
        plots.plot_par_type(self.par_chart, pt)
        fill_table(self.par_table,
                   ["Hole type", "Holes", "Avg score", "Vs par", "Birdie+", "Par", "Bogey", "Double+", "Putts", "GIR"],
                   [[f"Par {int(r['par'])}", int(r["holes"]), fmt_num(r["avg_strokes"], 2),
                     fmt_signed(r["avg_to_par"], 2), fmt_pct(r["birdie_or_better_pct"]), fmt_pct(r["par_pct"]),
                     fmt_pct(r["bogey_pct"]), fmt_pct(r["double_plus_pct"]), fmt_num(r["putts_per_hole"], 2),
                     fmt_pct(r["gir_pct"])] for _, r in pt.iterrows()])

        # Consistency
        self.c_sd18.set(f"{ov.std_score_18:.1f}" if ov.std_score_18 is not None else None,
                        f"strokes, across {ov.rounds_18} rounds" if ov.std_score_18 is not None else "needs 3+ 18-hole rounds")
        self.c_sdall.set(f"{ov.std_to_par_per18:.1f}" if ov.std_to_par_per18 is not None else None,
                         "strokes, 9-hole rounds scaled ×2" if ov.rounds_9 and ov.rounds_18 else "strokes")
        s18 = summary.loc[summary["holes_played"] == 18, "score"]
        if len(s18) >= 4:
            self.c_range.set(f"{s18.quantile(0.25):.0f} – {s18.quantile(0.75):.0f}", "half your rounds fall here")
        else:
            self.c_range.set(None, "needs 4+ 18-hole rounds")
        plots.plot_consistency(self.cons_chart, summary)

        # Recent vs older
        table, k, older_n = recent_vs_older(summary, holes)
        self.recent_card.setVisible(not table.empty)
        if not table.empty:
            colors: dict[tuple[int, int], str] = {}
            rows = []
            for i, (_, r) in enumerate(table.iterrows()):
                fmt = r["fmt"]
                change = r["recent"] - r["older"]
                change_s = (f"{change:+.1f}" + ("%" if fmt.endswith("%") else "")) if r["improved"] is not None else "about the same"
                verdict = {True: "▲ better", False: "▼ worse"}.get(r["improved"], "–")
                if r["improved"] is not None:
                    colors[(i, 4)] = COLORS["good"] if r["improved"] else COLORS["bad"]
                rows.append([r["metric"], fmt.format(r["older"]), fmt.format(r["recent"]), change_s, verdict])
            fill_table(self.recent_table, ["Stat", f"Earlier {older_n}", f"Last {k}", "Change", ""], rows,
                       colors=colors)

        th = trouble_holes(hctx, min_plays=2, top=8)
        self.trouble_card.setVisible(not th.empty)
        fill_table(self.trouble_table, ["Course", "Hole", "Par", "Played", "Avg", "Vs par", "Double+"],
                   [[r["course_name"], int(r["hole_number"]), int(r["par"]), int(r["plays"]),
                     fmt_num(r["avg_strokes"], 1), fmt_signed(r["avg_to_par"], 1), fmt_pct(r["double_plus_pct"])]
                    for _, r in th.iterrows()])
