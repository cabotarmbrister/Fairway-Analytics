# PyInstaller build specification for Fairway Analytics.
#
#   pyinstaller --noconfirm --clean fairway_analytics.spec
#
# Produces a one-folder app (faster start-up and fewer antivirus false
# positives than one-file mode):
#   Windows: dist/FairwayAnalytics/FairwayAnalytics.exe
#   macOS:   dist/Fairway Analytics.app
# Must be run on the target OS - PyInstaller does not cross-compile.
# ruff: noqa
import sys
from pathlib import Path

ROOT = Path(SPECPATH)
ICON_WIN = ROOT / "assets" / "icon.ico"
ICON_MAC = ROOT / "assets" / "icon.icns"

# Large Qt modules the app never uses - excluding them keeps the download small.
# (Do not exclude "unittest": pyparsing, used by matplotlib, imports it at runtime.)
EXCLUDES = [
    "tkinter", "pytest", "IPython", "jupyter", "notebook",
    "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.QtWebEngineQuick",
    "PySide6.QtWebChannel", "PySide6.QtWebSockets", "PySide6.QtQml", "PySide6.QtQuick",
    "PySide6.QtQuickWidgets", "PySide6.Qt3DCore", "PySide6.Qt3DRender", "PySide6.QtMultimedia",
    "PySide6.QtMultimediaWidgets", "PySide6.QtPdf", "PySide6.QtPdfWidgets", "PySide6.QtCharts",
    "PySide6.QtDataVisualization", "PySide6.QtBluetooth", "PySide6.QtPositioning",
    "PySide6.QtSensors", "PySide6.QtSerialPort", "PySide6.QtNetworkAuth", "PySide6.QtDesigner",
    "PySide6.QtSql", "PySide6.QtTest", "PySide6.QtSvgWidgets", "PySide6.QtOpenGLWidgets",
]

a = Analysis(
    [str(ROOT / "packaging" / "launch.py")],
    pathex=[str(ROOT / "src")],
    binaries=[],
    datas=[(str(ROOT / "src" / "fairway_analytics" / "resources"), "fairway_analytics/resources")],
    hiddenimports=["matplotlib.backends.backend_qtagg"],
    hookspath=[],
    runtime_hooks=[],
    excludes=EXCLUDES,
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="FairwayAnalytics",
    debug=False,
    strip=False,
    upx=False,
    console=False,  # windowed app - no black console window
    icon=str(ICON_WIN) if sys.platform == "win32" else (str(ICON_MAC) if ICON_MAC.exists() else None),
)

coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name="FairwayAnalytics")

if sys.platform == "darwin":
    app = BUNDLE(
        coll,
        name="Fairway Analytics.app",
        icon=str(ICON_MAC) if ICON_MAC.exists() else None,
        bundle_identifier="io.github.fairwayanalytics",
        info_plist={
            "CFBundleShortVersionString": "1.0.0",
            "NSHighResolutionCapable": True,
            "LSApplicationCategoryType": "public.app-category.sports",
        },
    )
