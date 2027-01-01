# PyInstaller spec: one-folder build (never one-file), so Qt stays dynamically linked (ADR 0002).
# Run through packaging/build.py, which also signs and archives the result (D-056).
import sys
from pathlib import Path

REPO = Path(SPECPATH).parent
# the app icon, made from src/audiosequencer/app-icon.svg by packaging/make_icons.py (M5 #31)
ICON = REPO / "packaging" / "icon" / ("AudioSequencer.icns" if sys.platform == "darwin"
                                      else "AudioSequencer.ico")

# Qt modules and other packages the app never imports; left out to stay well under 150 MB.
EXCLUDES = [
    # not unittest or pydoc: numpy and scipy import them at start-up
    "tkinter", "pytest", "IPython", "matplotlib", "PIL",
    "scipy",  # tests only: the engine resamples with numpy (scipy on Windows is about 60 MB)
    "PySide6.QtNetwork", "PySide6.QtQml", "PySide6.QtQuick", "PySide6.QtQuickWidgets",
    "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.QtWebChannel",
    "PySide6.QtMultimedia", "PySide6.QtPdf", "PySide6.QtSql", "PySide6.QtSvg",
    "PySide6.QtOpenGL", "PySide6.QtOpenGLWidgets", "PySide6.Qt3DCore", "PySide6.QtCharts",
    "PySide6.QtDataVisualization", "PySide6.QtBluetooth", "PySide6.QtPrintSupport",
    "PySide6.QtDBus", "PySide6.QtXml", "PySide6.QtTest", "PySide6.QtDesigner",
]

a = Analysis(
    [str(REPO / "packaging" / "launcher.py")],
    pathex=[str(REPO / "src")],
    # the window's small SVG icons, read beside the gui package (gui/icons.py), and the app icon
    # drawing the window icon and the Report header are made from
    datas=[(str(REPO / "src" / "audiosequencer" / "gui" / "icons"), "audiosequencer/gui/icons"),
           (str(REPO / "src" / "audiosequencer" / "app-icon.svg"), "audiosequencer")],
    excludes=EXCLUDES,
    noarchive=False,
)
# Qt libraries and plugins PyInstaller collects that no window here uses. QtDBus and QtSvg stay:
# QtGui links QtDBus, and the SVG icon and image plugins link QtSvg.
UNUSED_QT = ("QtPdf", "QtQml", "QtQuick", "QtVirtualKeyboard", "QtNetwork", "QtOpenGL",
             "Qt6Pdf", "Qt6Qml", "Qt6Quick", "Qt6VirtualKeyboard", "Qt6Network", "Qt6OpenGL",
             "qtvirtualkeyboardplugin", "qpdf", "qtuiotouchplugin",
             # Windows' software OpenGL fallback (20 MB): the widgets are drawn without OpenGL
             "opengl32sw")


def used(toc):
    """Leave out unused Qt, and Qt's own translations (.qm): the app is in English only."""
    return [entry for entry in toc
            if not any(name in entry[0] for name in UNUSED_QT) and not entry[0].endswith(".qm")]


a.binaries = used(a.binaries)
a.datas = used(a.datas)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,  # one folder
    name="AudioSequencer",
    console=False,
    upx=False,
    target_arch="arm64" if sys.platform == "darwin" else None,
    codesign_identity=None,
    icon=str(ICON) if sys.platform == "win32" else None,  # the .exe's icon in Explorer, taskbar
)
coll = COLLECT(exe, a.binaries, a.datas, upx=False, name="AudioSequencer")

if sys.platform == "darwin":
    app = BUNDLE(
        coll,
        name="AudioSequencer.app",
        bundle_identifier="io.github.shivanshv.audiosequencer",
        icon=str(ICON),  # Contents/Resources/AudioSequencer.icns: Finder and Dock
        info_plist={
            "CFBundleShortVersionString": "0.0.0",
            "LSMinimumSystemVersion": "15.0",
            "NSHighResolutionCapable": True,
        },
    )
