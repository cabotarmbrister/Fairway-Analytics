"""Main window: sidebar navigation plus a stack of pages."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QCloseEvent, QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from fairway_analytics import APP_NAME, __version__
from fairway_analytics.ui import actions
from fairway_analytics.ui.app_context import AppContext
from fairway_analytics.ui.pages.analytics import AnalyticsPage
from fairway_analytics.ui.pages.dashboard import DashboardPage
from fairway_analytics.ui.pages.data_page import DataPage
from fairway_analytics.ui.pages.history import HistoryPage
from fairway_analytics.ui.pages.round_detail import RoundDetailPage
from fairway_analytics.ui.widgets import button, label

NAV_ITEMS = [
    ("dashboard", "Dashboard"),
    ("history", "Round History"),
    ("analytics", "Analytics"),
    ("data", "Data && Import"),  # "&&" renders a literal ampersand in Qt buttons
]


class MainWindow(QMainWindow):
    def __init__(self, ctx: AppContext) -> None:
        super().__init__()
        self.ctx = ctx
        self.setWindowTitle(APP_NAME)
        self.resize(1360, 880)
        self.setMinimumSize(980, 640)

        root = QWidget()
        layout = QHBoxLayout(root)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self._build_sidebar())

        self.stack = QStackedWidget()
        self.pages: dict[str, QWidget] = {
            "dashboard": DashboardPage(ctx, self),
            "history": HistoryPage(ctx, self),
            "analytics": AnalyticsPage(ctx, self),
            "data": DataPage(ctx, self),
            "round": RoundDetailPage(ctx, self),
        }
        for page in self.pages.values():
            self.stack.addWidget(page)
        layout.addWidget(self.stack, 1)
        self.setCentralWidget(root)

        for i, (key, _) in enumerate(NAV_ITEMS, start=1):
            QShortcut(QKeySequence(f"Ctrl+{i}"), self, activated=lambda k=key: self.go(k))
        QShortcut(QKeySequence("Ctrl+N"), self, activated=lambda: actions.add_round(self, ctx))
        QShortcut(QKeySequence("Ctrl+I"), self, activated=lambda: actions.import_files(self, ctx))
        self.go("dashboard")

    def _build_sidebar(self) -> QWidget:
        side = QFrame()
        side.setObjectName("Sidebar")
        side.setFixedWidth(232)
        lay = QVBoxLayout(side)
        lay.setContentsMargins(0, 22, 0, 18)
        lay.setSpacing(2)

        brand = QHBoxLayout()
        brand.setContentsMargins(18, 0, 18, 0)
        logo = QLabel("⛳")
        logo.setStyleSheet("font-size: 22pt;")
        brand.addWidget(logo)
        names = QVBoxLayout()
        names.setSpacing(0)
        names.addWidget(label("Fairway", "AppTitle"))
        names.addWidget(label("ANALYTICS", "AppSubtitle"))
        brand.addLayout(names, 1)
        lay.addLayout(brand)
        lay.addSpacing(26)

        self.nav_group = QButtonGroup(self)
        self.nav_group.setExclusive(True)
        self.nav_buttons: dict[str, QPushButton] = {}
        for key, text in NAV_ITEMS:
            btn = QPushButton(text)
            btn.setObjectName("NavButton")
            btn.setCheckable(True)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _c=False, k=key: self.go(k))
            self.nav_group.addButton(btn)
            self.nav_buttons[key] = btn
            lay.addWidget(btn)

        lay.addStretch(1)
        add = button("+  Add a round", "SidebarAction", lambda: actions.add_round(self, self.ctx))
        wrap = QHBoxLayout()
        wrap.setContentsMargins(16, 0, 16, 0)
        wrap.addWidget(add)
        lay.addLayout(wrap)
        lay.addSpacing(14)
        footer = label(f"Your data stays on this computer.\nVersion {__version__}", "SidebarFooter")
        footer.setContentsMargins(18, 0, 18, 0)
        lay.addWidget(footer)
        return side

    # ------------------------------------------------------------ navigation
    def go(self, name: str) -> None:
        page = self.pages[name]
        self.stack.setCurrentWidget(page)
        nav_key = "history" if name == "round" else name
        if nav_key in self.nav_buttons:
            self.nav_buttons[nav_key].setChecked(True)

    def open_round(self, round_id: int) -> None:
        page = self.pages["round"]
        assert isinstance(page, RoundDetailPage)
        page.show_round(round_id)
        self.go("round")

    def closeEvent(self, event: QCloseEvent) -> None:
        self.ctx.db.dispose()
        super().closeEvent(event)
