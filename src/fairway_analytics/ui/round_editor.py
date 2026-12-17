"""Dialog for adding or editing a round on a scorecard grid."""

from __future__ import annotations

from datetime import date

from PySide6.QtCore import QDate, Qt
from PySide6.QtGui import QBrush, QColor, QIntValidator, QKeyEvent
from PySide6.QtWidgets import (
    QComboBox,
    QDateEdit,
    QDialog,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLineEdit,
    QMessageBox,
    QPlainTextEdit,
    QStyledItemDelegate,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from fairway_analytics.services.round_input import HoleInput, RoundInput
from fairway_analytics.services.validation import validate_round
from fairway_analytics.ui.app_context import AppContext
from fairway_analytics.ui.theme import COLORS
from fairway_analytics.ui.widgets import button, label

ROW_PAR, ROW_SCORE, ROW_PUTTS, ROW_FIR, ROW_GIR, ROW_PEN = range(6)
ROW_LABELS = ["Par", "Score", "Putts", "Fairway", "GIR", "Penalties"]
NUMERIC_ROWS = (ROW_PAR, ROW_SCORE, ROW_PUTTS, ROW_PEN)
TOGGLE_ROWS = (ROW_FIR, ROW_GIR)
YES, NO = "✓", "✗"
HOLE_LAYOUTS = [("18 holes", list(range(1, 19))), ("Front 9 (holes 1-9)", list(range(1, 10))),
                ("Back 9 (holes 10-18)", list(range(10, 19)))]


class _IntDelegate(QStyledItemDelegate):
    def createEditor(self, parent, option, index):  # type: ignore[no-untyped-def]
        editor = QLineEdit(parent)
        editor.setValidator(QIntValidator(0, 30, editor))
        editor.setAlignment(Qt.AlignmentFlag.AlignCenter)
        return editor


class ScorecardTable(QTableWidget):
    """Holes as columns; numeric rows are typed, Fairway/GIR rows toggle on click."""

    def __init__(self) -> None:
        super().__init__(len(ROW_LABELS), 0)
        self.holes: list[int] = []
        self.setVerticalHeaderLabels(ROW_LABELS)
        self.setItemDelegate(_IntDelegate(self))
        self.verticalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Fixed)
        self.verticalHeader().setDefaultSectionSize(34)
        self.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.horizontalHeader().setMinimumSectionSize(34)
        self.setSelectionMode(QTableWidget.SelectionMode.SingleSelection)
        self.setMinimumHeight(34 * 6 + 40)
        self.cellClicked.connect(self._toggle)
        self.itemChanged.connect(self._on_item_changed)
        self._updating = False

    # ---------------------------------------------------------------- layout
    def set_holes(self, holes: list[int]) -> None:
        old = self.values()
        self._updating = True
        self.holes = holes
        self.setColumnCount(len(holes) + 1)
        self.setHorizontalHeaderLabels([str(h) for h in holes] + ["Total"])
        for c, hole in enumerate(holes):
            saved = old.get(hole, {})
            for r in range(len(ROW_LABELS)):
                item = QTableWidgetItem(saved.get(r, ""))
                item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
                if r in TOGGLE_ROWS:
                    item.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
                    item.setToolTip("Click to cycle: Hit ✓ / Miss ✗ / not recorded")
                self.setItem(r, c, item)
        total_col = len(holes)
        for r in range(len(ROW_LABELS)):
            item = QTableWidgetItem("")
            item.setFlags(Qt.ItemFlag.ItemIsEnabled)
            item.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            item.setBackground(QBrush(QColor("#F1F5F2")))
            f = item.font()
            f.setBold(True)
            item.setFont(f)
            self.setItem(r, total_col, item)
        self._updating = False
        self._refresh_derived()

    def values(self) -> dict[int, dict[int, str]]:
        out: dict[int, dict[int, str]] = {}
        for c, hole in enumerate(self.holes):
            out[hole] = {r: (self.item(r, c).text() if self.item(r, c) else "") for r in range(len(ROW_LABELS))}
        return out

    def set_cell(self, row: int, hole: int, text: str) -> None:
        if hole in self.holes:
            self.item(row, self.holes.index(hole)).setText(text)

    def cell_text(self, row: int, hole: int) -> str:
        item = self.item(row, self.holes.index(hole))
        return item.text().strip() if item else ""

    # ----------------------------------------------------------- behaviour
    def _toggle(self, row: int, col: int) -> None:
        if row not in TOGGLE_ROWS or col >= len(self.holes):
            return
        item = self.item(row, col)
        if not item.flags() & Qt.ItemFlag.ItemIsSelectable:
            return  # fairway disabled on par 3
        item.setText({"": YES, YES: NO, NO: ""}[item.text()])

    def keyPressEvent(self, event: QKeyEvent) -> None:
        row, col = self.currentRow(), self.currentColumn()
        if row in TOGGLE_ROWS and col < len(self.holes):
            key = event.text().lower()
            mapping = {"y": YES, "h": YES, "n": NO, "m": NO}
            item = self.item(row, col)
            if item and item.flags() & Qt.ItemFlag.ItemIsSelectable:
                if key in mapping:
                    item.setText(mapping[key])
                    return
                if event.key() in (Qt.Key.Key_Space,):
                    self._toggle(row, col)
                    return
                if event.key() in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace):
                    item.setText("")
                    return
        super().keyPressEvent(event)

    def _on_item_changed(self, _item: QTableWidgetItem) -> None:
        if not self._updating:
            self._refresh_derived()

    def _refresh_derived(self) -> None:
        """Update totals and disable fairway cells on par 3s."""
        self._updating = True
        try:
            for c, _hole in enumerate(self.holes):
                par_text = self.item(ROW_PAR, c).text().strip()
                fir = self.item(ROW_FIR, c)
                if par_text == "3":
                    fir.setText("")
                    fir.setFlags(Qt.ItemFlag.NoItemFlags)
                    fir.setBackground(QBrush(QColor("#F3F4F3")))
                    fir.setToolTip("Fairways are only tracked on par 4s and 5s")
                else:
                    fir.setFlags(Qt.ItemFlag.ItemIsEnabled | Qt.ItemFlag.ItemIsSelectable)
                    fir.setBackground(QBrush())
                    fir.setToolTip("Click to cycle: Hit ✓ / Miss ✗ / not recorded")
                for r in TOGGLE_ROWS:
                    it = self.item(r, c)
                    it.setForeground(QBrush(QColor(COLORS["good"] if it.text() == YES else COLORS["bad"])))
            total_col = len(self.holes)
            for r in NUMERIC_ROWS:
                nums = [self.item(r, c).text().strip() for c in range(len(self.holes))]
                filled = [int(n) for n in nums if n.isdigit()]
                self.item(r, total_col).setText(str(sum(filled)) if filled else "")
            for r in TOGGLE_ROWS:
                marks = [self.item(r, c).text() for c in range(len(self.holes))]
                tracked = [m for m in marks if m]
                self.item(r, total_col).setText(f"{marks.count(YES)}/{len(tracked)}" if tracked else "")
        finally:
            self._updating = False


class RoundEditorDialog(QDialog):
    def __init__(self, ctx: AppContext, round_id: int | None = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self.round_id = round_id
        self.saved_round_id: int | None = None
        self._is_sample = False
        self.setWindowTitle("Edit round" if round_id else "Add a round")
        self.resize(1120, 620)

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(14)
        root.addWidget(label("Edit round" if round_id else "Add a round", "PageTitle"))
        root.addWidget(label(
            "Enter par and your score for each hole. Putts, fairways, greens and penalties are optional - "
            "leave a cell blank if you didn't track it. Click (or press Y / N on) a Fairway or GIR cell "
            "to mark it hit ✓ or missed ✗.", "Muted", wrap=True))

        form_row = QHBoxLayout()
        form_row.setSpacing(24)
        left = QFormLayout()
        self.date_edit = QDateEdit(calendarPopup=True)
        self.date_edit.setDisplayFormat("ddd, MMM d, yyyy")
        self.date_edit.setDate(QDate.currentDate())
        self.date_edit.setMaximumDate(QDate.currentDate().addDays(1))
        self.course = QComboBox()
        self.course.setEditable(True)
        self.course.addItems(ctx.rounds.course_names())
        self.course.setCurrentText("")
        self.course.lineEdit().setPlaceholderText("e.g. Willow Creek Golf Club")
        self.course.setMinimumWidth(280)
        left.addRow("Date", self.date_edit)
        left.addRow("Course", self.course)
        right = QFormLayout()
        self.tee = QComboBox()
        self.tee.setEditable(True)
        self.tee.lineEdit().setPlaceholderText("e.g. White")
        self.layout_combo = QComboBox()
        for text, _ in HOLE_LAYOUTS:
            self.layout_combo.addItem(text)
        right.addRow("Tees", self.tee)
        right.addRow("Holes", self.layout_combo)
        form_row.addLayout(left)
        form_row.addLayout(right)
        form_row.addStretch(1)
        root.addLayout(form_row)

        self.card = ScorecardTable()
        root.addWidget(self.card, 1)

        self.notes = QPlainTextEdit()
        self.notes.setPlaceholderText("Notes (optional) - weather, who you played with, what went well...")
        self.notes.setFixedHeight(64)
        root.addWidget(self.notes)

        self.errors = label("", wrap=True)
        self.errors.setStyleSheet(
            f"color: {COLORS['danger']}; background: {COLORS['danger_soft']}; border-radius: 8px; padding: 8px;")
        self.errors.hide()
        root.addWidget(self.errors)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        buttons.addWidget(button("Cancel", on_click=self.reject))
        self.save_btn = button("Save round", "Primary", self._save)
        self.save_btn.setDefault(True)
        buttons.addWidget(self.save_btn)
        root.addLayout(buttons)

        self.layout_combo.currentIndexChanged.connect(self._layout_changed)
        self.course.currentTextChanged.connect(self._course_changed)
        self.card.set_holes(HOLE_LAYOUTS[0][1])
        if round_id is not None:
            self._load(round_id)

    # -------------------------------------------------------------- loading
    def _load(self, round_id: int) -> None:
        r = self.ctx.rounds.get_round_input(round_id)
        self._is_sample = r.is_sample
        self.date_edit.setDate(QDate(r.played_on.year, r.played_on.month, r.played_on.day))
        self.course.blockSignals(True)
        self.course.setCurrentText(r.course_name)
        self.course.blockSignals(False)
        self._refresh_tees()
        self.tee.setCurrentText(r.tee_name or "")
        numbers = sorted(h.hole_number for h in r.holes)
        for idx, (_, layout_holes) in enumerate(HOLE_LAYOUTS):
            if numbers == layout_holes:
                self.layout_combo.setCurrentIndex(idx)
                break
        else:
            self.card.set_holes(numbers)
        for h in r.holes:
            self.card.set_cell(ROW_PAR, h.hole_number, str(h.par))
            self.card.set_cell(ROW_SCORE, h.hole_number, str(h.strokes))
            self.card.set_cell(ROW_PUTTS, h.hole_number, "" if h.putts is None else str(h.putts))
            self.card.set_cell(ROW_PEN, h.hole_number, "" if h.penalty_strokes is None else str(h.penalty_strokes))
            for row, v in ((ROW_FIR, h.fairway_hit), (ROW_GIR, h.green_in_regulation)):
                self.card.set_cell(row, h.hole_number, "" if v is None else (YES if v else NO))
        self.notes.setPlainText(r.notes or "")

    def _layout_changed(self, idx: int) -> None:
        self.card.set_holes(HOLE_LAYOUTS[idx][1])
        self._prefill_pars()

    def _refresh_tees(self) -> None:
        current = self.tee.currentText()
        self.tee.blockSignals(True)
        self.tee.clear()
        self.tee.addItems(self.ctx.rounds.tee_names(self.course.currentText().strip() or None))
        self.tee.setCurrentText(current)
        self.tee.blockSignals(False)

    def _course_changed(self, _text: str) -> None:
        self._refresh_tees()
        if self.round_id is None:
            self._prefill_pars()

    def _prefill_pars(self) -> None:
        """Fill empty par cells from the last round played at this course."""
        name = self.course.currentText().strip()
        if not name:
            return
        pars = self.ctx.rounds.default_pars(name)
        for hole in self.card.holes:
            if hole in pars and not self.card.cell_text(ROW_PAR, hole):
                self.card.set_cell(ROW_PAR, hole, str(pars[hole]))

    # --------------------------------------------------------------- saving
    def build_input(self) -> tuple[RoundInput | None, list[str]]:
        errors: list[str] = []
        holes: list[HoleInput] = []

        def num(row: int, hole: int) -> int | None:
            t = self.card.cell_text(row, hole)
            return int(t) if t.isdigit() else None

        for hole in self.card.holes:
            par, strokes = num(ROW_PAR, hole), num(ROW_SCORE, hole)
            if par is None or strokes is None:
                missing = " and ".join(n for n, v in (("par", par), ("score", strokes)) if v is None)
                errors.append(f"Hole {hole}: {missing} missing.")
                continue
            fir_t, gir_t = self.card.cell_text(ROW_FIR, hole), self.card.cell_text(ROW_GIR, hole)
            holes.append(HoleInput(
                hole_number=hole, par=par, strokes=strokes,
                putts=num(ROW_PUTTS, hole), penalty_strokes=num(ROW_PEN, hole),
                fairway_hit=None if not fir_t else fir_t == YES,
                green_in_regulation=None if not gir_t else gir_t == YES,
            ))
        if errors:
            return None, errors
        played = self.date_edit.date().toPython()
        assert isinstance(played, date)
        r = RoundInput(
            played_on=played,
            course_name=self.course.currentText().strip(),
            tee_name=self.tee.currentText().strip() or None,
            holes_played=len(self.card.holes),
            holes=holes,
            notes=self.notes.toPlainText().strip() or None,
            is_sample=self._is_sample,
        )
        check = validate_round(r)
        return (r if check.ok else None), check.errors

    def _show_errors(self, errors: list[str]) -> None:
        shown = errors[:8] + ([f"...and {len(errors) - 8} more."] if len(errors) > 8 else [])
        self.errors.setText("Please fix the following:\n• " + "\n• ".join(shown))
        self.errors.show()

    def _save(self) -> None:
        r, errors = self.build_input()
        if r is None:
            self._show_errors(errors)
            return
        self.errors.hide()
        similar = self.ctx.rounds.similar_rounds(r, exclude_id=self.round_id)
        if similar:
            answer = QMessageBox.question(
                self, "Possible duplicate",
                f"You already have a {r.holes_played}-hole round at {r.course_name} on "
                f"{r.played_on:%b %d, %Y}.\n\nSave this one as well?",
            )
            if answer != QMessageBox.StandardButton.Yes:
                return
        try:
            if self.round_id is None:
                self.saved_round_id, _ = self.ctx.rounds.create_round(r)
            else:
                self.ctx.rounds.update_round(self.round_id, r)
                self.saved_round_id = self.round_id
        except Exception as exc:  # surface any database error instead of crashing
            QMessageBox.critical(self, "Could not save round", f"The round was not saved.\n\n{exc}")
            return
        self.ctx.notify_changed()
        self.accept()
