# ui/valve_item.py

from PyQt6.QtWidgets import QGraphicsItem, QStyleOptionGraphicsItem, QWidget
from PyQt6.QtGui import QBrush, QColor, QPen, QPainterPath, QPixmap
from PyQt6.QtCore import QRectF, QPointF, Qt
from pathlib import Path
from ui.dialogs.valve_properties_dialog import ValvePropertiesDialog

ASSETS_DIR = Path(__file__).resolve().parent / "assets"

class ValveItem(QGraphicsItem):
    HEIGHT = 120
    WIDTH = 25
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

        # Ganz oben zeichnen
        self.setZValue(2000)

        # hydraulische Eigenschaften
        self.diameter = 0.1
        self.K = 2.0

        # Verlustmodus / Öffnungszustand
        self.loss_mode = "K"     # "K" oder "opening"
        self.opening_deg = 90.0  # 0..90°
        self.is_open = True      # False: Kante wird gefiltert

        # Grafik
        self.sprite = QPixmap(str(ASSETS_DIR / "valve.png"))

        # Ports entlang der vertikalen Kanten
        self.left_y_frac = 0.75
        self.right_y_frac = 0.75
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

        # Körper einfärben je nach offen/geschlossen
        if not self.sprite.isNull():
            painter.drawPixmap(target.toRect(), self.sprite)
        else:
            body_color = QColor(70, 190, 70) if self.is_open else QColor(200, 60, 60)
            painter.setBrush(QBrush(body_color))
            painter.setPen(QPen(QColor(30, 30, 30), 1.2))
            painter.drawRect(target)

        # Ports farbig je nach Rolle oder Verbindung geschlossen (rot)
        roles = {}
        try:
            sc = self.scene()
            roles = sc.port_roles.get(self, {})
        except Exception:
            roles = {}

        for idx, p in enumerate(self.SNAP_PORTS):
            # geschlossene Verbindung hat Vorrang → rot
            closed_conn = False
            try:
                sc = self.scene()
                if hasattr(sc, "is_port_connection_closed"):
                    closed_conn = sc.is_port_connection_closed(self, idx)
            except Exception:
                pass

            if closed_conn:
                brush = QBrush(QColor(200, 60, 60))
                pen = QPen(QColor(120, 30, 30), 1.2)
            else:
                role = roles.get(idx)
                if role == 'inlet':
                    brush = QBrush(QColor(0, 170, 0))
                    pen = QPen(QColor(10, 80, 10), 1.2)
                elif role == 'outlet':
                    brush = QBrush(QColor(120, 220, 120))
                    pen = QPen(QColor(20, 100, 20), 1.2)
                else:
                    brush = QBrush(QColor(220, 220, 220))
                    pen = QPen(QColor(60, 60, 60), 1.0)

            painter.setBrush(brush)
            painter.setPen(pen)
            painter.drawEllipse(p, self.PORT_RADIUS, self.PORT_RADIUS)

        # Nummer-Badge
        if self.flow_index is not None:
            badge_r = 10
            badge_rect = QRectF(-self.HALF_W + 4, -self.HALF_H + 4, 2*badge_r, 2*badge_r)
            painter.setBrush(QBrush(QColor(50, 120, 210)))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(badge_rect)
            painter.setPen(QPen(QColor(255, 255, 255)))
            painter.drawText(badge_rect.toRect(), Qt.AlignmentFlag.AlignCenter, str(self.flow_index))

        # Hover-Buttons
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
        if self._hovered:
            del_rect, rot_rect = self._action_rects()
            local_pos = event.pos()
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
        dlg = ValvePropertiesDialog(self)
        if dlg.exec():
            dlg.apply_changes()
            sc = self.scene()
            if sc:
                sc.update_flow_numbering()
                sc.update_flow_roles()
        event.accept()
        super().mouseDoubleClickEvent(event)