# ui/pipe_item.py

from PyQt6.QtWidgets import QGraphicsItem, QStyleOptionGraphicsItem, QWidget
from PyQt6.QtGui import QBrush, QPen, QColor, QPainterPath, QPixmap
from PyQt6.QtCore import QRectF, QPointF, Qt
from pathlib import Path
from logic.pipe_segment import PipeSegment
from ui.dialogs.pipe_properties_dialog import PipePropertiesDialog

ASSETS_DIR = Path(__file__).resolve().parent / "assets"

class PipeItem(QGraphicsItem):
    HEIGHT = 50
    WIDTH = int(HEIGHT * (1769/651))
    HALF_W = WIDTH / 2
    HALF_H = HEIGHT / 2
    PORT_RADIUS = 6
    ACTION_SIZE = 16

    SNAP_PORTS = [
        QPointF(-HALF_W, 0),
        QPointF(HALF_W, 0),
    ]

    def __init__(self, pipe_segment=None):
        super().__init__()
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsMovable, True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable, True)
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges, True)
        self.setAcceptHoverEvents(True)

        # ganz unten halten
        self.setZValue(0)

        self.pipe_segment = pipe_segment or PipeSegment()
        self.connections = {}
        self._hovered = False
        self.flow_index = None

        self.sprite = QPixmap(str(ASSETS_DIR / "pipe.png"))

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

    def paint(self, painter, option: QStyleOptionGraphicsItem, widget: QWidget):
        painter.setRenderHint(painter.RenderHint.Antialiasing)
        target = QRectF(-self.HALF_W, -self.HALF_H, self.WIDTH, self.HEIGHT)
        if not self.sprite.isNull():
            painter.drawPixmap(target.toRect(), self.sprite)
        else:
            painter.setBrush(QBrush(QColor(180, 180, 200)))
            painter.setPen(QPen(QColor(30, 30, 30), 1.2))
            painter.drawRect(target)

        # Ports: rot, wenn Verbindung geschlossen, sonst neutral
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
                brush = QBrush(QColor(250, 250, 250))
                pen = QPen(QColor(10, 10, 10), 1.0)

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

    def port_scene_position(self, port_index):
        return self.mapToScene(self.SNAP_PORTS[port_index])

    def itemChange(self, change, value):
        from PyQt6.QtWidgets import QGraphicsItem as _QGI
        if change == _QGI.GraphicsItemChange.ItemPositionHasChanged:
            scene = self.scene()
            if hasattr(scene, 'on_item_moved'):
                scene.on_item_moved(self)
        return super().itemChange(change, value)

    def mouseDoubleClickEvent(self, event):
        dlg = PipePropertiesDialog(self.pipe_segment)
        if dlg.exec():
            dlg.apply_changes()
        event.accept()
        super().mouseDoubleClickEvent(event)