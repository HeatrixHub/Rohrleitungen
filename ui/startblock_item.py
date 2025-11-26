# ui/startblock_item.py
from PyQt6.QtWidgets import QGraphicsItem, QStyleOptionGraphicsItem, QWidget
from PyQt6.QtGui import QBrush, QColor, QPen, QPainterPath
from PyQt6.QtCore import QRectF, QPointF, Qt
from ui.dialogs.startblock_dialog import StartBlockDialog

class StartBlockItem(QGraphicsItem):
    SIZE = 40
    HALF = SIZE / 2
    PORT_RADIUS = 6
    ACTION_SIZE = 16

    SNAP_PORTS = [
        QPointF(-HALF, 0),   # links
        QPointF(HALF, 0),    # rechts
        QPointF(0, -HALF),   # oben
        QPointF(0, HALF),    # unten
    ]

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
        # Eigenschaften für Berechnung
        self.properties = {
            "pressure": 101325.0,
            "temperature": 293.15,
            "rho": 1.2,
            "mass_flow": 0.1,
        }

    def boundingRect(self) -> QRectF:
        margin = max(self.PORT_RADIUS + 2, self.ACTION_SIZE + 2)
        return QRectF(-self.HALF - margin, -self.HALF - margin,
                      self.SIZE + 2 * margin, self.SIZE + 2 * margin)

    def _rotate_rect(self) -> QRectF:
        br = self.boundingRect()
        size = self.ACTION_SIZE
        return QRectF(br.right() - size - 2, br.top() + 2, size, size)

    def shape(self) -> QPainterPath:
        path = QPainterPath()
        path.addRect(QRectF(-self.HALF, -self.HALF, self.SIZE, self.SIZE))
        for p in self.SNAP_PORTS:
            path.addEllipse(p, self.PORT_RADIUS, self.PORT_RADIUS)
        # Nur der Rotate-Button ist bedienbar (Startblock darf nicht gelöscht werden)
        path.addRect(self._rotate_rect())
        return path

    def paint(self, painter, option: QStyleOptionGraphicsItem, widget: QWidget):
        painter.setRenderHint(painter.RenderHint.Antialiasing)

        # Block
        painter.setBrush(QBrush(QColor(250, 230, 150)))
        painter.setPen(QPen(QColor(40, 40, 40), 1.4))
        painter.drawRect(QRectF(-self.HALF, -self.HALF, self.SIZE, self.SIZE))

        # Ports
        painter.setBrush(QBrush(QColor(250, 250, 250)))
        painter.setPen(QPen(QColor(10, 10, 10), 1.0))
        for p in self.SNAP_PORTS:
            painter.drawEllipse(p, self.PORT_RADIUS, self.PORT_RADIUS)

        # Kennzeichnung "S" für Start
        painter.setPen(QPen(QColor(40, 40, 40)))
        painter.drawText(QRectF(-self.HALF, -self.HALF, self.SIZE, self.SIZE).toRect(),
                         Qt.AlignmentFlag.AlignCenter, "S")

        # Hover: nur Rotate-Button anzeigen
        if self._hovered:
            rot_rect = self._rotate_rect()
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
        # Startblock darf NICHT gelöscht werden; nur rotation zulässig
        rot_rect = self._rotate_rect()
        local_pos = event.pos()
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
        dlg = StartBlockDialog(self.properties)
        if dlg.exec():
            self.properties = dlg.get_values()
        event.accept()
        super().mouseDoubleClickEvent(event)