"""Reusable UI building blocks."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from datetime import date

from PySide6.QtCore import QDate, QEvent, QObject, QPoint, QRect, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics
from PySide6.QtWidgets import (
    QAbstractSpinBox,
    QComboBox,
    QAbstractItemView,
    QDateEdit,
    QFrame,
    QGraphicsDropShadowEffect,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLayout,
    QLayoutItem,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from fairway_analytics.analytics.filters import ROUND_TYPES, RoundFilter
from fairway_analytics.ui.app_context import AppContext
from fairway_analytics.ui.theme import COLORS


def label(text: str = "", object_name: str | None = None, wrap: bool = False) -> QLabel:
    lbl = QLabel(text)
    if object_name:
        lbl.setObjectName(object_name)
    lbl.setWordWrap(wrap)
    return lbl


def button(text: str, kind: str | None = None, on_click: Callable[[], object] | None = None,
           tooltip: str | None = None) -> QPushButton:
    btn = QPushButton(text)
    if kind:
        btn.setObjectName(kind)
    btn.setCursor(Qt.CursorShape.PointingHandCursor)
    if on_click:
        btn.clicked.connect(lambda _checked=False: on_click())
    if tooltip:
        btn.setToolTip(tooltip)
    return btn


def soft_shadow(widget: QWidget) -> None:
    effect = QGraphicsDropShadowEffect(widget)
    effect.setBlurRadius(18)
    effect.setOffset(0, 2)
    effect.setColor(QColor(20, 50, 35, 22))
    widget.setGraphicsEffect(effect)


class Card(QFrame):
    """White rounded panel with an optional title row."""

    def __init__(self, title: str | None = None, subtitle: str | None = None, margins: int = 16) -> None:
        super().__init__()
        self.setObjectName("Card")
        soft_shadow(self)
        self.body = QVBoxLayout(self)
        self.body.setContentsMargins(margins, margins, margins, margins)
        self.body.setSpacing(10)
        self.header = QHBoxLayout()
        self.header.setSpacing(8)
        if title:
            text_col = QVBoxLayout()
            text_col.setSpacing(2)
            text_col.addWidget(label(title, "CardTitle"))
            if subtitle:
                text_col.addWidget(label(subtitle, "Hint", wrap=True))
            self.header.addLayout(text_col, 1)
            self.body.addLayout(self.header)

    def add(self, widget: QWidget, stretch: int = 0) -> QWidget:
        self.body.addWidget(widget, stretch)
        return widget


class StatCard(QFrame):
    """Headline number with a label and a short explanatory line."""

    def __init__(self, title: str, tooltip: str = "") -> None:
        super().__init__()
        self.setObjectName("StatCard")
        soft_shadow(self)
        self.setMinimumHeight(112)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 14, 16, 14)
        lay.setSpacing(2)
        self.title = label(title.upper(), "StatLabel")
        self.value = label("—", "StatValue")
        self.detail = label("", "StatDetail", wrap=True)
        lay.addWidget(self.title)
        lay.addWidget(self.value)
        lay.addWidget(self.detail)
        lay.addStretch(1)
        if tooltip:
            self.setToolTip(tooltip)

    def set(self, value: str | None, detail: str = "") -> None:
        """Show ``value``; ``None`` shows a 'not enough data' placeholder."""
        if value is None:
            self.value.setText("Not enough data")
            self.value.setObjectName("StatValueEmpty")
        else:
            self.value.setText(value)
            self.value.setObjectName("StatValue")
        self.value.style().unpolish(self.value)
        self.value.style().polish(self.value)
        self.detail.setText(detail)


class InsightCard(QFrame):
    TONE_COLORS = {"good": COLORS["good"], "bad": COLORS["bad"], "neutral": COLORS["ink_secondary"]}
    TONE_ICONS = {"good": "▲", "bad": "▼", "neutral": "●"}

    def __init__(self, title: str, detail: str, tone: str = "neutral") -> None:
        super().__init__()
        self.setObjectName("InsightCard")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 12, 14, 12)
        lay.setSpacing(10)
        icon = QLabel(self.TONE_ICONS.get(tone, "●"))
        icon.setStyleSheet(f"color: {self.TONE_COLORS.get(tone)}; font-size: 11pt;")
        icon.setAlignment(Qt.AlignmentFlag.AlignTop)
        lay.addWidget(icon)
        col = QVBoxLayout()
        col.setSpacing(2)
        col.addWidget(label(title, "InsightTitle", wrap=True))
        col.addWidget(label(detail, "Muted", wrap=True))
        lay.addLayout(col, 1)


class Banner(QFrame):
    """Yellow notice strip with an optional action button."""

    def __init__(self, text: str = "", action_text: str | None = None,
                 on_action: Callable[[], object] | None = None) -> None:
        super().__init__()
        self.setObjectName("Banner")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 10, 10, 10)
        self.text = label(text, wrap=True)
        lay.addWidget(self.text, 1)
        if action_text and on_action:
            lay.addWidget(button(action_text, on_click=on_action))


class _FittedLabel(QLabel):
    """Word-wrapped label of fixed width that always reserves enough height.

    Wrapped labels in centred layouts are otherwise clipped, because the height
    must be measured with the final font, which only exists once shown.
    """

    POINT_SIZE = 10.5

    def __init__(self, text: str, width: int = 520) -> None:
        super().__init__(text)
        self.setWordWrap(True)
        self.setFixedWidth(width)
        # The stylesheet sets the same family/size, so the metrics measured here
        # match what is drawn. Measuring directly avoids depending on layout events.
        font = QFont("Segoe UI")
        font.setPointSizeF(self.POINT_SIZE)
        self.setFont(font)
        self.setStyleSheet(f"color: {COLORS['ink']}; font-size: {self.POINT_SIZE}pt;")
        rect = QFontMetrics(font).boundingRect(
            0, 0, width, 10_000, int(Qt.TextFlag.TextWordWrap | Qt.AlignmentFlag.AlignCenter), text
        )
        self.setMinimumHeight(rect.height() + 16)


class EmptyState(QFrame):
    def __init__(self, title: str, message: str, actions: Sequence[tuple[str, str | None, Callable[[], object]]] = ()) -> None:
        super().__init__()
        self.setObjectName("EmptyState")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(40, 40, 40, 40)
        lay.setSpacing(10)
        lay.setAlignment(Qt.AlignmentFlag.AlignCenter)
        flag = QLabel("⛳")
        flag.setStyleSheet("font-size: 34pt;")
        flag.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(flag)
        t = label(title, "EmptyTitle")
        t.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(t)
        m = _FittedLabel(message)
        m.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(m, 0, Qt.AlignmentFlag.AlignHCenter)
        if actions:
            row = QHBoxLayout()
            row.setSpacing(10)
            row.addStretch(1)
            for text, kind, cb in actions:
                row.addWidget(button(text, kind, cb))
            row.addStretch(1)
            lay.addSpacing(8)
            lay.addLayout(row)


class ResponsiveGrid(QWidget):
    """Lays children out in as many columns as fit (between 1 and ``max_columns``)."""

    def __init__(self, min_item_width: int = 220, max_columns: int = 4, spacing: int = 14) -> None:
        super().__init__()
        self.min_item_width = min_item_width
        self.max_columns = max_columns
        self._items: list[tuple[QWidget, bool]] = []
        self._columns = 0
        self.grid = QGridLayout(self)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setSpacing(spacing)

    def add(self, widget: QWidget, full_width: bool = False) -> QWidget:
        self._items.append((widget, full_width))
        self._columns = 0
        self._relayout(self.width() or 1200)
        return widget

    def clear(self) -> None:
        for w, _ in self._items:
            self.grid.removeWidget(w)
            w.setParent(None)
            w.deleteLater()
        self._items.clear()
        self._columns = 0

    def _relayout(self, width: int) -> None:
        cols = max(1, min(self.max_columns, width // self.min_item_width))
        if cols == self._columns:
            return
        self._columns = cols
        for w, _ in self._items:
            self.grid.removeWidget(w)
        for c in range(self.max_columns):
            self.grid.setColumnStretch(c, 1 if c < cols else 0)
        row = col = 0
        for w, full in self._items:
            if full:
                if col:
                    row, col = row + 1, 0
                self.grid.addWidget(w, row, 0, 1, cols)
                row += 1
                continue
            self.grid.addWidget(w, row, col)
            col += 1
            if col >= cols:
                row, col = row + 1, 0

    def resizeEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        self._relayout(event.size().width())
        super().resizeEvent(event)


class BasePage(QWidget):
    """Page that refreshes lazily when data changes."""

    def __init__(self, ctx: AppContext) -> None:
        super().__init__()
        self.setObjectName("Page")
        self.ctx = ctx
        self._dirty = True
        ctx.data_changed.connect(self._on_data_changed)

    def _on_data_changed(self) -> None:
        self._dirty = True
        if self.isVisible():
            self.refresh_now()

    def showEvent(self, event) -> None:  # type: ignore[no-untyped-def]
        super().showEvent(event)
        if self._dirty:
            self.refresh_now()

    def refresh_now(self) -> None:
        self._dirty = False
        self.refresh()

    def refresh(self) -> None:  # pragma: no cover - overridden
        raise NotImplementedError


class ScrollPage(BasePage):
    """Page with a title header and scrollable content column."""

    def __init__(self, ctx: AppContext, title: str, subtitle: str = "") -> None:
        super().__init__(ctx)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        header = QWidget()
        hl = QHBoxLayout(header)
        hl.setContentsMargins(32, 26, 32, 10)
        titles = QVBoxLayout()
        titles.setSpacing(2)
        self.title_label = label(title, "PageTitle")
        titles.addWidget(self.title_label)
        self.subtitle_label = label(subtitle, "PageSubtitle", wrap=True)
        titles.addWidget(self.subtitle_label)
        hl.addLayout(titles, 1)
        self.header_actions = QHBoxLayout()
        self.header_actions.setSpacing(8)
        hl.addLayout(self.header_actions)
        outer.addWidget(header)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        content = QWidget()
        content.setObjectName("ScrollContent")
        self.content = QVBoxLayout(content)
        self.content.setContentsMargins(32, 8, 32, 32)
        self.content.setSpacing(16)
        self.scroll.setWidget(content)
        outer.addWidget(self.scroll, 1)


class FlowLayout(QLayout):
    """Places items left to right and wraps onto new rows when out of space."""

    def __init__(self, parent: QWidget | None = None, h_spacing: int = 10, v_spacing: int = 8) -> None:
        super().__init__(parent)
        self._items: list[QLayoutItem] = []
        self._h, self._v = h_spacing, v_spacing

    def addItem(self, item: QLayoutItem) -> None:
        self._items.append(item)

    def count(self) -> int:
        return len(self._items)

    def itemAt(self, index: int) -> QLayoutItem | None:
        return self._items[index] if 0 <= index < len(self._items) else None

    def takeAt(self, index: int) -> QLayoutItem | None:
        return self._items.pop(index) if 0 <= index < len(self._items) else None

    def expandingDirections(self) -> Qt.Orientation:
        return Qt.Orientation(0)

    def hasHeightForWidth(self) -> bool:
        return True

    def heightForWidth(self, width: int) -> int:
        return self._do_layout(QRect(0, 0, width, 0), apply=False)

    def setGeometry(self, rect: QRect) -> None:
        super().setGeometry(rect)
        self._do_layout(rect, apply=True)

    def sizeHint(self) -> QSize:
        return self.minimumSize()

    def minimumSize(self) -> QSize:
        size = QSize()
        for item in self._items:
            size = size.expandedTo(item.minimumSize())
        m = self.contentsMargins()
        return size + QSize(m.left() + m.right(), m.top() + m.bottom())

    def _do_layout(self, rect: QRect, apply: bool) -> int:
        m = self.contentsMargins()
        area = rect.adjusted(m.left(), m.top(), -m.right(), -m.bottom())
        x, y, line_h = area.x(), area.y(), 0
        for item in self._items:
            hint = item.sizeHint()
            if x + hint.width() > area.right() + 1 and line_h > 0:
                x, y, line_h = area.x(), y + line_h + self._v, 0
            if apply:
                # Vertically centre items within the row.
                item.setGeometry(QRect(QPoint(x, y), hint))
            x += hint.width() + self._h
            line_h = max(line_h, hint.height())
        return y + line_h - rect.y() + m.bottom()


def _field(text: str, widget: QWidget) -> QWidget:
    """A caption + control pair that stays together when the filter bar wraps."""
    box = QWidget()
    lay = QHBoxLayout(box)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(6)
    lay.addWidget(label(text, "Muted"))
    lay.addWidget(widget)
    return box


class FilterBar(QFrame):
    """Date range, course and round-type filters (wraps on narrow windows)."""

    changed = Signal(object)  # RoundFilter

    PRESETS = ["All time", "Last 30 days", "Last 90 days", "Last 12 months", "This year", "Custom range"]

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("Card")
        lay = FlowLayout(self)
        lay.setContentsMargins(14, 10, 14, 10)

        self.preset = QComboBox()
        self.preset.addItems(self.PRESETS)
        self.start = QDateEdit(calendarPopup=True)
        self.end = QDateEdit(calendarPopup=True)
        for d in (self.start, self.end):
            d.setDisplayFormat("MMM d, yyyy")
            d.setEnabled(False)
        today = QDate.currentDate()
        self.start.setDate(today.addYears(-1))
        self.end.setDate(today)
        self.course = QComboBox()
        self.course.setMinimumWidth(190)
        self.course.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToContents)
        self.course.addItem("All courses", None)
        self.round_type = QComboBox()
        self.round_type.addItems(list(ROUND_TYPES))

        for text, w in (("Dates", self.preset), ("From", self.start), ("To", self.end),
                        ("Course", self.course), ("Rounds", self.round_type)):
            lay.addWidget(_field(text, w))
        self.reset_btn = button("Reset filters", "Link", self.reset)
        lay.addWidget(self.reset_btn)

        self.preset.currentIndexChanged.connect(self._preset_changed)
        for sig in (self.start.dateChanged, self.end.dateChanged, self.course.currentIndexChanged,
                    self.round_type.currentIndexChanged):
            sig.connect(self._emit)

    def set_courses(self, names: Sequence[str]) -> None:
        current = self.course.currentData()
        self.course.blockSignals(True)
        self.course.clear()
        self.course.addItem("All courses", None)
        for n in names:
            self.course.addItem(n, n)
        idx = self.course.findData(current)
        self.course.setCurrentIndex(max(0, idx))
        self.course.blockSignals(False)
        if current is not None and idx < 0:
            self._emit()

    def reset(self) -> None:
        for w in (self.preset, self.course, self.round_type):
            w.blockSignals(True)
            w.setCurrentIndex(0)
            w.blockSignals(False)
        self._preset_changed()

    def _preset_changed(self) -> None:
        custom = self.preset.currentText() == "Custom range"
        self.start.setEnabled(custom)
        self.end.setEnabled(custom)
        self._emit()

    def current(self) -> RoundFilter:
        preset = self.preset.currentText()
        today = date.today()
        start: date | None = None
        end: date | None = None
        if preset == "Last 30 days":
            start = QDate.currentDate().addDays(-30).toPython()
        elif preset == "Last 90 days":
            start = QDate.currentDate().addDays(-90).toPython()
        elif preset == "Last 12 months":
            start = QDate.currentDate().addYears(-1).toPython()
        elif preset == "This year":
            start = date(today.year, 1, 1)
        elif preset == "Custom range":
            start, end = self.start.date().toPython(), self.end.date().toPython()
        return RoundFilter(start=start, end=end, course=self.course.currentData(),
                           round_type=self.round_type.currentText())

    def is_default(self) -> bool:
        return self.current() == RoundFilter()

    def _emit(self) -> None:
        self.changed.emit(self.current())


def make_table(min_height: int = 0) -> QTableWidget:
    t = QTableWidget()
    t.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    t.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
    t.setFocusPolicy(Qt.FocusPolicy.NoFocus)
    t.verticalHeader().setVisible(False)
    t.setAlternatingRowColors(True)
    t.setShowGrid(False)
    t.horizontalHeader().setHighlightSections(False)
    t.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    t.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
    if min_height:
        t.setMinimumHeight(min_height)
    return t


def fill_table(table: QTableWidget, headers: Sequence[str], rows: Sequence[Sequence[object]],
               stretch_column: int = 0, colors: dict[tuple[int, int], str] | None = None) -> None:
    """Populate a read-only table and size it to fit its rows (no inner scrolling)."""
    table.clear()
    table.setColumnCount(len(headers))
    table.setRowCount(len(rows))
    table.setHorizontalHeaderLabels(list(headers))
    for r, row in enumerate(rows):
        for c, value in enumerate(row):
            item = QTableWidgetItem(str(value))
            item.setTextAlignment(
                (Qt.AlignmentFlag.AlignLeft if c == stretch_column else Qt.AlignmentFlag.AlignCenter)
                | Qt.AlignmentFlag.AlignVCenter
            )
            if colors and (r, c) in colors:
                item.setForeground(QColor(colors[(r, c)]))
            table.setItem(r, c, item)
    header = table.horizontalHeader()
    header.setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents)
    header.setSectionResizeMode(stretch_column, QHeaderView.ResizeMode.Stretch)
    table.resizeRowsToContents()
    height = header.sizeHint().height() + sum(table.rowHeight(r) for r in range(len(rows))) + 6
    table.setFixedHeight(max(height, 60))


def hline() -> QFrame:
    line = QFrame()
    line.setFrameShape(QFrame.Shape.HLine)
    line.setStyleSheet(f"color: {COLORS['border']};")
    return line


class WheelGuard(QObject):
    """Stops dropdowns and number boxes from grabbing the mouse wheel while scrolling a page."""

    def eventFilter(self, obj, event):  # noqa: N802
        if (
            event.type() == QEvent.Type.Wheel
            and isinstance(obj, (QComboBox, QAbstractSpinBox))
            and not obj.hasFocus()
        ):
            event.ignore()
            return True
        return False
