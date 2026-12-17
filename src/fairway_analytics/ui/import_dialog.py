"""Preview an import before anything is written to the database."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QFrame,
    QHBoxLayout,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from fairway_analytics.services.import_service import ImportPreview, RoundPlan
from fairway_analytics.ui.formatting import fmt_date
from fairway_analytics.ui.theme import COLORS
from fairway_analytics.ui.widgets import button, label


def _chip(count: int, text: str, color: str) -> QFrame:
    f = QFrame()
    f.setObjectName("Card")
    lay = QVBoxLayout(f)
    lay.setContentsMargins(14, 10, 14, 10)
    n = label(str(count))
    n.setStyleSheet(f"font-size: 18pt; font-weight: 600; color: {color};")
    lay.addWidget(n)
    lay.addWidget(label(text, "Muted"))
    return f


def _describe(plan: RoundPlan) -> str:
    if plan.round is None:
        return plan.label
    r = plan.round
    return (f"{fmt_date(r.played_on)} - {r.course_name} ({r.holes_played} holes, "
            f"score {r.total_strokes})")


class ImportPreviewDialog(QDialog):
    def __init__(self, preview: ImportPreview, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.preview = preview
        self.setWindowTitle("Import preview")
        self.resize(760, 560)
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(12)
        root.addWidget(label("Review your import", "PageTitle"))
        root.addWidget(label(f"From: {preview.source}. Nothing has been saved yet.", "Muted", wrap=True))

        chips = QHBoxLayout()
        chips.addWidget(_chip(len(preview.new), "new rounds to import", COLORS["primary"]))
        chips.addWidget(_chip(len(preview.duplicates), "already imported (skipped)", COLORS["ink_secondary"]))
        chips.addWidget(_chip(len(preview.conflicts), "changed since last import", "#8A6D12"))
        chips.addWidget(_chip(len(preview.invalid), "with errors (skipped)", COLORS["danger"]))
        root.addLayout(chips)

        tree = QTreeWidget()
        tree.setHeaderHidden(True)
        tree.setRootIsDecorated(True)
        tree.setWordWrap(True)
        groups = [
            ("Rounds with errors - fix these in your spreadsheet and import again", preview.invalid, COLORS["danger"], True),
            ("Changed rounds - same day and course as a round you already have, but different numbers",
             preview.conflicts, "#8A6D12", True),
            ("New rounds", preview.new, COLORS["primary"], False),
            ("Already imported", preview.duplicates, COLORS["ink_secondary"], False),
        ]
        for title, plans, color, expand in groups:
            if not plans:
                continue
            top = QTreeWidgetItem([f"{title} ({len(plans)})"])
            top.setForeground(0, QColor(color))
            f = top.font(0)
            f.setBold(True)
            top.setFont(0, f)
            tree.addTopLevelItem(top)
            for plan in plans:
                item = QTreeWidgetItem([_describe(plan)])
                top.addChild(item)
                for msg in plan.errors:
                    child = QTreeWidgetItem([f"✗ {msg}"])
                    child.setForeground(0, QColor(COLORS["danger"]))
                    item.addChild(child)
                for msg in plan.warnings:
                    child = QTreeWidgetItem([f"⚠ {msg}"])
                    child.setForeground(0, QColor("#8A6D12"))
                    item.addChild(child)
                item.setExpanded(bool(plan.errors))
            top.setExpanded(expand)
        if not preview.plans:
            tree.addTopLevelItem(QTreeWidgetItem(
                ["No rounds were found. Add rows to the Rounds and Holes sheets, save, and try again."]))
        root.addWidget(tree, 1)

        self.replace_box = QCheckBox(
            f"Replace the {len(preview.conflicts)} changed round(s) with the spreadsheet version")
        self.replace_box.setVisible(bool(preview.conflicts))
        self.replace_box.toggled.connect(self._update_button)
        root.addWidget(self.replace_box)

        buttons = QHBoxLayout()
        buttons.addStretch(1)
        buttons.addWidget(button("Cancel", on_click=self.reject))
        self.import_btn = button("", "Primary", self.accept)
        buttons.addWidget(self.import_btn)
        root.addLayout(buttons)
        self._update_button()

    @property
    def replace_conflicts(self) -> bool:
        return self.replace_box.isChecked()

    def _update_button(self) -> None:
        n = len(self.preview.new) + (len(self.preview.conflicts) if self.replace_conflicts else 0)
        self.import_btn.setText(f"Import {n} round{'s' if n != 1 else ''}" if n else "Nothing to import")
        self.import_btn.setEnabled(n > 0)
        self.import_btn.setDefault(n > 0)
        self.import_btn.setFocus(Qt.FocusReason.OtherFocusReason)
