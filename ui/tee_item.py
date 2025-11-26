# ui/tee_item.py

from PyQt6.QtWidgets import QGraphicsItem, QStyleOptionGraphicsItem, QWidget
from PyQt6.QtGui import QBrush, QColor, QPen, QPainterPath, QPixmap
from PyQt6.QtCore import QRectF, QPointF, Qt
from pathlib import Path
from ui.dialogs.tee_properties_dialog import TeePropertiesDialog

ASSETS_DIR = Path(__file__).resolve().parent / "assets"

class TeeItem(QGraphicsItem):
    BASE_H = 60
    HEIGHT = BASE_H
    WIDTH = int(HEIGHT * (1170/993))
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

        # Ganz oben (unterhalb Valve, aber über Rohren)
        self.setZValue(1900)

        self.d_main = 0.1
        self.d_branch = 0.1
        self.mode = "through"
        self.K_through = 0.6
        self.K_branch = 1.8

        # Bevorzugter Ausgangsport (None oder 0/1/2)
        self.preferred_out_port = None

        self.sprite = QPixmap(str(ASSETS_DIR / "tee.png"))

        self.main_y_frac = 0.173
        self.branch_x_frac = 0.0
        self.SNAP_PORTS = []
        self._recompute_snap_ports()

    def set_port_offsets(self, main_y_frac: float = 0.0, branch_x_frac: float = 0.0):
        def clamp(v): return max(-1.0, min(1.0, float(v)))
        self.main_y_frac = clamp(main_y_frac)
        self.branch_x_frac = clamp(branch_x_frac)
        self._recompute_snap_ports()

    def _recompute_snap_ports(self):
        y_main = self.HALF_H * self.main_y_frac
        x_branch = self.HALF_W * self.branch_x_frac
        self.SNAP_PORTS = [
            QPointF(-self.HALF_W, y_main),  # Port 0: links
            QPointF(self.HALF_W, y_main),   # Port 1: rechts
            QPointF(x_branch, -self.HALF_H) # Port 2: oben (branch)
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
            painter.setBrush(QBrush(QColor(180, 200, 180)))
            painter.setPen(QPen(QColor(30, 30, 30), 1.2))
            painter.drawRect(target)

        # Ports farbig nach Rollen; Verbindung geschlossen → rot
        roles = {}
        try:
            sc = self.scene()
            roles = sc.port_roles.get(self, {})
        except Exception:
            roles = {}

        for idx, p in enumerate(self.SNAP_PORTS):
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

            # preferred_out_port dicker umranden
            if self.preferred_out_port is not None and idx == self.preferred_out_port and not closed_conn:
                pen = QPen(QColor(30, 160, 30), 2.0)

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
        dlg = TeePropertiesDialog(self)
        if dlg.exec():
            dlg.apply_changes()
            sc = self.scene()
            if sc:
                sc.update_flow_numbering()
                sc.update_flow_roles()
        event.accept()
        super().mouseDoubleClickEvent(event)