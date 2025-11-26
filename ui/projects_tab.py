# ui/projects_tab.py (keine Dialoge im Ladepfad; alles wird geloggt)

from PyQt6.QtWidgets import QWidget, QVBoxLayout, QListWidget, QListWidgetItem, QHBoxLayout, QPushButton
from PyQt6.QtGui import QIcon
from PyQt6.QtCore import QSize
from pathlib import Path
import json
from logic.debug import log, log_exc

PROJECTS_DIR = Path(__file__).resolve().parent.parent / "projects"

class ProjectsTab(QWidget):
    def __init__(self, canvas_provider):
        super().__init__()
        self.canvas_provider = canvas_provider

        layout = QVBoxLayout(self)
        self.list = QListWidget()
        self.list.setViewMode(QListWidget.ViewMode.IconMode)
        self.list.setIconSize(QSize(220, 140))
        self.list.setResizeMode(QListWidget.ResizeMode.Adjust)
        self.list.setMovement(QListWidget.Movement.Static)
        self.list.setSpacing(12)
        layout.addWidget(self.list)

        btn_bar = QHBoxLayout()
        self.btn_load = QPushButton("Laden")
        self.btn_edit = QPushButton("Bearbeiten")
        self.btn_delete = QPushButton("Löschen")
        btn_bar.addStretch(1)
        btn_bar.addWidget(self.btn_load)
        btn_bar.addWidget(self.btn_edit)
        btn_bar.addWidget(self.btn_delete)
        btn_bar.addStretch(1)
        layout.addLayout(btn_bar)

        self.btn_load.clicked.connect(self.on_load)
        self.btn_edit.clicked.connect(self.on_edit)
        self.btn_delete.clicked.connect(self.on_delete)

    def refresh(self):
        log("ProjectsTab.refresh()")
        self.list.clear()
        PROJECTS_DIR.mkdir(exist_ok=True)
        for json_path in sorted(PROJECTS_DIR.glob("*.json")):
            png_path = json_path.with_suffix(".png")
            try:
                with open(json_path, "r", encoding="utf-8") as f:
                    meta = json.load(f)
                title = meta.get("name", json_path.stem)
            except Exception:
                title = json_path.stem
            item = QListWidgetItem(QIcon(str(png_path)) if png_path.exists() else QIcon(), title)
            item.setData(256, str(json_path))
            item.setSizeHint(QSize(240, 180))
            self.list.addItem(item)

    def _selected_json(self) -> Path | None:
        it = self.list.currentItem()
        if not it:
            return None
        p = Path(it.data(256))
        return p if p.exists() else None

    def on_load(self):
        p = self._selected_json()
        log(f"ProjectsTab.on_load() path={p}")
        if not p:
            log("No project selected; returning without dialog.")
            return
        canvas = self.canvas_provider()
        try:
            log("Calling canvas.load_project()")
            canvas.load_project(p)
            log("canvas.load_project() finished")
        except Exception:
            log_exc("on_load: exception during canvas.load_project()")

    def on_edit(self):
        log("ProjectsTab.on_edit()")
        self.on_load()
        # auf Editor-Tab umschalten, wenn möglich
        parent = self.parent()
        try:
            if hasattr(parent, "setCurrentIndex"):
                parent.setCurrentIndex(0)
                log("Switched to Editor tab")
        except Exception:
            log_exc("on_edit: tab switch failed")

    def on_delete(self):
        p = self._selected_json()
        log(f"ProjectsTab.on_delete() path={p}")
        if not p:
            log("No project selected for delete; returning.")
            return
        png = p.with_suffix(".png")
        try:
            if png.exists():
                png.unlink()
            p.unlink()
            log("Project deleted")
            self.refresh()
        except Exception:
            log_exc("on_delete: failed to delete project")