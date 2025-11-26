# ui/heater_item.py

from PyQt6.QtWidgets import QGraphicsItem
from PyQt6.QtGui import QBrush, QColor, QPen, QPainterPath, QPixmap
from PyQt6.QtCore import QRectF, QPointF, Qt
from pathlib import Path
from ui.dialogs.heater_properties_dialog import HeaterPropertiesDialog

ASSETS_DIR = Path(__file__).resolve().parent / "assets"

class HeaterItem(QGraphicsItem):
    HEIGHT = 150
    WIDTH = int(HEIGHT * (2088/922))
    HALF_W = WIDTH / 2
    HALF_H = HEIGHT / 2
    PORT_RADIUS = 6
    ACTION_SIZE = 16

    def __init__(self):
        super().__init__()
        self.setFlags(
            QGraphicsItem.GraphicsItemFlag.ItemIsMovable
            | QGraphicsItem.GraphicsItemFlag.ItemIsSelectable
            | QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges
        )
        self.setAcceptHoverEvents(True)
        self.connections = {}
        self._hovered = False
        self.flow_index = None

        # Hydraulik
        self.diameter = 0.1
        self.dp_mode = "fixed"       # "fixed" oder "K"
        self.dp_fixed_Pa = 100.0     # fester Δp
        self.K = 2.0                 # Minor-Loss-K, wenn dp_mode="K"
        self.T_out_K = 293.15        # Austrittstemperatur in K

        # Grafik
        self.sprite = QPixmap(str(ASSETS_DIR / "heater.png")) if (ASSETS_DIR / "heater.png").exists() else QPixmap()

        # Port-Offsets (verschiebbar entlang der Kanten)
        self.left_y_frac = 0.22
        self.right_y_frac = 0.22
        self.SNAP_PORTS = []
        self._recompute_snap_ports()

    def set_port_offsets(self, left_y_frac: float = 0.0, right_y_frac: float = 0.0):
        def clamp(v): return max(-1.0, min(1.0, float(v)))
        self.left_y_frac = clamp(left_y_frac)
        self.right_y_frac = clamp(right_y_frac)
        self._recompute_snap_ports()

    def _recompute_snap_ports(self):
        y_left = self.HALF_H * self.left_y_frac
        y_right = self.HALF_H * self.right_y_frac
        self.SNAP_PORTS = [
            QPointF(-self.HALF_W, y_left),
            QPointF(self.HALF_W, y_right),
        ]
        self.update()

    def boundingRect(self) -> QRectF:
        margin = max(self.PORT_RADIUS + 2, self.ACTION_SIZE + 2)
        return QRectF(-self.HALF_W - margin, -self.HALF_H - margin,
                      self.WIDTH + 2 * margin, self.HEIGHT + 2 * margin)

    def _action_rects(self):
        br = self.boundingRect()
        size = self.ACTION_SIZE
        delete_rect = QRectF(br.right() - size - 2, br.top() + 2, size, size)
        rotate_rect = QRectF(br.right() - 2 * size - 4, br.top() + 2, size, size)
        return delete_rect, rotate_rect

    def shape(self) -> QPainterPath:
        path = QPainterPath()
        path.addRect(QRectF(-self.HALF_W, -self.HALF_H, self.WIDTH, self.HEIGHT))
        for p in self.SNAP_PORTS:
            path.addEllipse(p, self.PORT_RADIUS, self.PORT_RADIUS)
        del_rect, rot_rect = self._action_rects()
        path.addRect(del_rect)
        path.addRect(rot_rect)
        return path

    def paint(self, painter, option, widget):
        painter.setRenderHint(painter.RenderHint.Antialiasing)
        target = QRectF(-self.HALF_W, -self.HALF_H, self.WIDTH, self.HEIGHT)
        if not self.sprite.isNull():
            painter.drawPixmap(target.toRect(), self.sprite)
        else:
            painter.setBrush(QBrush(QColor(220, 140, 60)))
            painter.setPen(QPen(QColor(30, 30, 30), 1.2))
            painter.drawRect(target)

        painter.setBrush(QBrush(QColor(250, 250, 250)))
        painter.setPen(QPen(QColor(10, 10, 10), 1.0))
        for p in self.SNAP_PORTS:
            painter.drawEllipse(p, self.PORT_RADIUS, self.PORT_RADIUS)

        if self.flow_index is not None:
            badge_r = 10
            badge_rect = QRectF(-self.HALF_W + 4, -self.HALF_H + 4, 2*badge_r, 2*badge_r)
            painter.setBrush(QBrush(QColor(50, 120, 210)))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(badge_rect)
            painter.setPen(QPen(QColor(255, 255, 255)))
            painter.drawText(badge_rect.toRect(), Qt.AlignmentFlag.AlignCenter, str(self.flow_index))

        if self._hovered:
            del_rect, rot_rect = self._action_rects()
            painter.setBrush(QBrush(QColor(240, 80, 80)))
            painter.setPen(QPen(QColor(20, 20, 20), 1.0))
            painter.drawRect(del_rect)
            painter.setPen(QPen(QColor(255, 255, 255)))
            painter.drawText(del_rect.toRect(), Qt.AlignmentFlag.AlignCenter, "🗑")

            painter.setBrush(QBrush(QColor(90, 160, 240)))
            painter.setPen(QPen(QColor(20, 20, 20), 1.0))
            painter.drawRect(rot_rect)
            painter.setPen(QPen(QColor(255, 255, 255)))
            painter.drawText(rot_rect.toRect(), Qt.AlignmentFlag.AlignCenter, "⟳")

    def hoverEnterEvent(self, event):
        self._hovered = True
        self.update()
        super().hoverEnterEvent(event)

    def hoverLeaveEvent(self, event):
        self._hovered = False
        self.update()
        super().hoverLeaveEvent(event)

    def mousePressEvent(self, event):
        local_pos = event.pos()
        del_rect, rot_rect = self._action_rects()
        if del_rect.contains(local_pos):
            sc = self.scene()
            if hasattr(sc, "remove_item_and_connections"):
                sc.remove_item_and_connections(self)
            else:
                sc.removeItem(self)
            event.accept()
            return
        if rot_rect.contains(local_pos):
            self.setRotation((self.rotation() + 90) % 360)
            event.accept()
            return
        super().mousePressEvent(event)

    def port_scene_position(self, port_index: int):
        return self.mapToScene(self.SNAP_PORTS[port_index])

    def itemChange(self, change, value):
        from PyQt6.QtWidgets import QGraphicsItem as _QGI
        if change == _QGI.GraphicsItemChange.ItemPositionHasChanged:
            scene = self.scene()
            if hasattr(scene, 'on_item_moved'):
                scene.on_item_moved(self)
        return super().itemChange(change, value)

    def mouseDoubleClickEvent(self, event):
        dlg = HeaterPropertiesDialog(self)
        if dlg.exec():
            dlg.apply_changes()
        event.accept()
        super().mouseDoubleClickEvent(event)