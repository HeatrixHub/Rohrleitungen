# ui/main_window.py ganze datei

from PyQt6.QtCore import Qt, QMimeData, QSize, QRect
from PyQt6.QtWidgets import QMainWindow, QDockWidget, QListWidget, QTabWidget, QScrollArea, QListWidgetItem, QStyledItemDelegate, QStyle
from PyQt6.QtGui import QDrag, QIcon, QPixmap, QPainter, QFont
from pathlib import Path
from .canvas_widget import CanvasWidget
from .projects_tab import ProjectsTab
from .dn_defaults_widget import DNDefaultsWidget
from .startblock_panel import StartBlockPanel

ASSETS_DIR = Path(__file__).resolve().parent / "assets"

# Toolbox-Layout-Parameter – hier zentral anpassen
ICON_HEIGHT = 72               # gewünschte Icon-Höhe (wird mit KeepAspectRatio skaliert)
ICON_AREA_WIDTH = 180          # reservierte Breite für den Icon-Bereich (Text startet danach)
ITEM_HEIGHT = 96               # Zeilenhöhe der Toolbox
ICON_LEFT_PAD = 14             # linker Rand vor dem Icon-Bereich
TEXT_GAP = 18                  # Abstand zwischen Icon-Bereich und Text
TEXT_POINT_SIZE = 14           # Schriftgröße (Punkt)

# Einträge der Toolbox (Label, Asset-Datei)
TOOL_ITEMS = [
    ("Straight Pipe", "pipe.png"),
    ("Start Block", ""),           # kein Icon → transparenter Platzhalter
    ("90° Elbow", "elbow90.png"),
    ("T‑Stück", "tee.png"),
    ("Klappe", "valve.png"),
    ("Reduzierung", "reducer.png"),
    ("Heizer", "heater.png"),
    ("Speicher", "storage.png"),
]

def _load_icon(name: str) -> QIcon:
    if name:
        p = ASSETS_DIR / name
        if p.exists():
            return QIcon(str(p))
    # Transparenter Platzhalter (damit Text immer gleich beginnt)
    pm = QPixmap(1, 1)
    pm.fill(Qt.GlobalColor.transparent)
    return QIcon(pm)

class ToolboxDelegate(QStyledItemDelegate):
    """
    Zeichnet jeden Toolbox-Eintrag:
      - Auswahlhintergrund durch Style
      - fixen Icon-Bereich (ICON_AREA_WIDTH) links
      - Icon proportional (KeepAspectRatio) auf ICON_HEIGHT skaliert und im Bereich zentriert
      - Text startet immer rechts des Icon-Bereichs, vertikal zentriert
    """
    def paint(self, painter: QPainter, option, index):
        opt = option
        text = index.data(Qt.ItemDataRole.DisplayRole) or ""
        icon: QIcon = index.data(Qt.ItemDataRole.DecorationRole)

        # Hintergrund inkl. Auswahl zeichnen
        opt.widget.style().drawPrimitive(QStyle.PrimitiveElement.PE_PanelItemViewItem, opt, painter, opt.widget)

        rect = opt.rect

        # Icon-Bereich
        icon_area_left = rect.x() + ICON_LEFT_PAD
        icon_area_top = rect.y() + (rect.height() - ICON_HEIGHT) // 2
        icon_area = QRect(icon_area_left, icon_area_top, ICON_AREA_WIDTH, ICON_HEIGHT)

        # Pixmap holen (groß genug) und proportional skalieren
        avail = icon.availableSizes()
        if avail:
            pm = icon.pixmap(avail[-1])  # größte verfügbare Größe
        else:
            pm = icon.pixmap(512, 512)

        if pm.isNull():
            # Fallback: transparenter Platzhalter
            pm = QPixmap(2, 2)
            pm.fill(Qt.GlobalColor.transparent)

        # proportional auf den Bereich skalieren (max Breite = ICON_AREA_WIDTH, max Höhe = ICON_HEIGHT)
        scaled = pm.scaled(ICON_AREA_WIDTH, ICON_HEIGHT, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation)

        # zentriert im Icon-Bereich positionieren
        x = icon_area.left() + (icon_area.width() - scaled.width()) // 2
        y = icon_area.top() + (icon_area.height() - scaled.height()) // 2
        target = QRect(x, y, scaled.width(), scaled.height())

        painter.save()
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        painter.drawPixmap(target, scaled)
        painter.restore()

        # Text-Rechteck: beginnt rechts vom Icon-Bereich (+ TEXT_GAP)
        text_x = icon_area.right() + TEXT_GAP
        text_rect = QRect(text_x, rect.y(), rect.right() - text_x - 10, rect.height())

        # Text zeichnen (größere Schrift)
        painter.save()
        f = QFont(opt.font)
        f.setPointSize(TEXT_POINT_SIZE)
        painter.setFont(f)
        # Farbe abhängig von Auswahl
        if opt.state & QStyle.StateFlag.State_Selected:
            painter.setPen(opt.palette.highlightedText().color())
        else:
            painter.setPen(opt.palette.text().color())
        painter.drawText(text_rect, Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, str(text))
        painter.restore()

    def sizeHint(self, option, index):
        return QSize(option.rect.width(), ITEM_HEIGHT)

class ToolboxList(QListWidget):
    def __init__(self):
        super().__init__()
        # Darstellung
        self.setViewMode(QListWidget.ViewMode.ListMode)
        self.setSpacing(8)
        self.setUniformItemSizes(True)
        # Grundschrift etwas größer (Delegate setzt ohnehin TEXT_POINT_SIZE)
        f = self.font()
        f.setPointSize(max(f.pointSize(), TEXT_POINT_SIZE))
        self.setFont(f)
        # Eigener Delegate für perfekte Ausrichtung
        self.setItemDelegate(ToolboxDelegate(self))

        # DnD
        self.setDragEnabled(True)
        self.setSelectionMode(QListWidget.SelectionMode.SingleSelection)

        self._populate()

    def _populate(self):
        self.clear()
        for label, icon_name in TOOL_ITEMS:
            it = QListWidgetItem(_load_icon(icon_name), label)
            it.setSizeHint(QSize(0, ITEM_HEIGHT))  # Höhe fixieren; Breite passt sich an
            self.addItem(it)

    def startDrag(self, supportedActions):
        item = self.currentItem()
        if not item:
            return
        mime = QMimeData()
        mapping = {
            "Straight Pipe": "pipe",
            "Start Block": "start",
            "90° Elbow": "elbow",
            "T‑Stück": "tee",
            "Klappe": "valve",
            "Reduzierung": "reducer",
            "Heizer": "heater",
            "Speicher": "storage",
        }
        mime.setText(mapping.get(item.text(), "pipe"))
        drag = QDrag(self)
        drag.setMimeData(mime)
        drag.exec(Qt.DropAction.CopyAction)

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Pipeline Designer – Snap Points")
        self.resize(1280, 860)

        # Tabs: Editor + Projekte
        self.tabs = QTabWidget()
        self.tabs.setTabPosition(QTabWidget.TabPosition.North)
        self.canvas = CanvasWidget()
        self.tabs.addTab(self.canvas, "Editor")

        def get_canvas():
            return self.canvas
        self.projects_tab = ProjectsTab(get_canvas)
        self.tabs.addTab(self.projects_tab, "Projekte")
        self.setCentralWidget(self.tabs)

        # Toolbox-Dock
        self.dock_tools = QDockWidget("Toolbox", self)
        self.toolbox_list = ToolboxList()
        self.toolbox_list.itemDoubleClicked.connect(self._on_toolbox_double_clicked)
        self.dock_tools.setWidget(self.toolbox_list)
        self.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, self.dock_tools)

        # Rohr-Standard-Dock (scrollbar)
        self.dock_std = QDockWidget("Rohr-Standard", self)
        self.std_widget = DNDefaultsWidget()
        self.std_widget.defaultsChanged.connect(self._on_defaults_changed)
        self.std_widget.applyAllClicked.connect(self.canvas.apply_defaults_to_all)
        self.std_widget.applySectionClicked.connect(self._apply_defaults_to_section)
        self.std_widget.refreshRequested.connect(self._refresh_sections)
        scroll = QScrollArea()
        scroll.setWidget(self.std_widget)
        scroll.setWidgetResizable(True)
        self.dock_std.setWidget(scroll)
        self.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, self.dock_std)

        # Startblock-Dock
        self.dock_start = QDockWidget("Startblock", self)
        self.start_panel = StartBlockPanel(get_canvas)
        self.dock_start.setWidget(self.start_panel)
        self.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, self.dock_start)

        # Docks tabben
        self.tabifyDockWidget(self.dock_tools, self.dock_std)
        self.tabifyDockWidget(self.dock_std, self.dock_start)
        self.dock_tools.raise_()

        # Tab-Wechsel
        self.tabs.currentChanged.connect(self._on_tab_changed)
        self._refresh_sections()

    def _on_tab_changed(self, idx: int):
        if self.tabs.tabText(idx) == "Projekte":
            self.projects_tab.refresh()

    def _on_toolbox_double_clicked(self, item):
        text = item.text()
        if text == "Straight Pipe":
            self.canvas.add_pipe()
        elif text == "Start Block":
            if self.canvas.scene.start_block is None:
                self.canvas.add_start_block()
        elif text == "90° Elbow":
            self.canvas.add_elbow()
        elif text == "T‑Stück":
            self.canvas.add_tee()
        elif text == "Klappe":
            self.canvas.add_valve()
        elif text == "Reduzierung":
            self.canvas.add_reducer()
        elif text == "Heizer":
            self.canvas.add_heater()
        elif text == "Speicher":
            self.canvas.add_storage()

    def _on_defaults_changed(self, d: dict):
        self.canvas.set_pipe_defaults(d)

    def _refresh_sections(self):
        names = self.canvas.get_section_names()
        self.std_widget.set_sections(names)

    def _apply_defaults_to_section(self, d: dict, idx: int):
        self.canvas.apply_defaults_to_section(d, idx if idx >= 0 else 0)
        self.std_widget._apply_defaults_to_one_section_ui(
            idx if idx >= 0 else 0,
            d,
            use_custom_s=self.std_widget.chk_custom_s.isChecked(),
            use_insul=self.std_widget.chk_insul.isChecked(),
        )