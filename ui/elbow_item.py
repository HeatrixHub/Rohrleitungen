# ui/elbow_item.py
from PyQt6.QtWidgets import QGraphicsItem, QStyleOptionGraphicsItem, QWidget
from PyQt6.QtGui import QBrush, QColor, QPen, QPainterPath, QPixmap
from PyQt6.QtCore import QRectF, QPointF, Qt
from pathlib import Path
from ui.dialogs.elbow_properties_dialog import ElbowPropertiesDialog

ASSETS_DIR = Path(__file__).resolve().parent / "assets"

class ElbowItem(QGraphicsItem):
    BASE_H = 49.5
    HEIGHT = int(1.5 * BASE_H)
    WIDTH = HEIGHT
    HALF = WIDTH / 2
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

        # hydraulische Eigenschaften (Innen-Durchmesser D für v-Berechnung)
        self.diameter = 0.1

        # Methode oben auswählbar: "K" (Zeta direkt) oder "Leq" (äquivalente Länge)
        self.loss_method = "K"
        self.K = 0.9              # K-Wert, wenn Methode "K"
        self.Leq_over_D = 30      # nur falls explizit benötigt; normalerweise aus r/D und w abgeleitet

        # NEU für L_eq/D: Krümmungsradius R (Mittellinie) und Winkel w in Grad
        self.radius = 0.15        # [m]
        self.theta_deg = 90.0     # [°]
        # NEU: Rauheit des Fittings (für f bei Leq-Auswertung, falls benötigt)
        self.roughness = 1e-4     # [m]

        # Grafik
        self.sprite = QPixmap(str(ASSETS_DIR / "elbow90.png"))

        # Verschiebung entlang der Kanten (normiert):
        # top_x in [-1..+1] entlang der oberen Kante; -1=linke obere Ecke, +1=rechte obere Ecke
        # left_y in [-1..+1] entlang der linken Kante; -1=linke obere Ecke, +1=linke untere Ecke
        self.port_top_x_frac = 0.25
        self.port_left_y_frac = 0.25

        # initiale Ports berechnen (links + oben)
        self._recompute_snap_ports()

    # Hilfsmethode: r/D aus Radius und Durchmesser
    def r_over_D(self) -> float:
        d = float(self.diameter)
        return (self.radius / d) if d > 0 else 1.5

    def set_port_offsets(self, top_x_frac: float = 0.0, left_y_frac: float = 0.0):
        """Setzt die Port-Positionen entlang der Kanten. Werte in [-1..+1]."""
        def clamp(v): return max(-1.0, min(1.0, float(v)))
        self.port_top_x_frac = clamp(top_x_frac)
        self.port_left_y_frac = clamp(left_y_frac)
        self._recompute_snap_ports()

    def _recompute_snap_ports(self):
        # Mittelpunkt auf der Kante: x = +/- HALF bzw. y = +/- HALF.
        # Verschiebung entlang der Kante über den normierten Faktor.
        x_top = self.HALF * self.port_top_x_frac
        y_left = self.HALF * self.port_left_y_frac
        # Ports: linker Rand (x = -HALF, y variabel) und oberer Rand (y = -HALF, x variabel)
        self.SNAP_PORTS = [
            QPointF(-self.HALF, y_left),   # links, entlang der linken Kante
            QPointF(x_top, -self.HALF),    # oben, entlang der oberen Kante
        ]
        self.update()

    def boundingRect(self) -> QRectF:
        margin = max(self.PORT_RADIUS + 2, self.ACTION_SIZE + 2)
        return QRectF(-self.HALF - margin, -self.HALF - margin,
                      self.WIDTH + 2 * margin, self.HEIGHT + 2 * margin)

    def _action_rects(self):
        br = self.boundingRect()
        size = self.ACTION_SIZE
        delete_rect = QRectF(br.right() - size - 2, br.top() + 2, size, size)
        rotate_rect = QRectF(br.right() - 2 * size - 4, br.top() + 2, size, size)
        return delete_rect, rotate_rect

    def shape(self) -> QPainterPath:
        path = QPainterPath()
        path.addRect(QRectF(-self.HALF, -self.HALF, self.WIDTH, self.HEIGHT))
        for p in self.SNAP_PORTS:
            path.addEllipse(p, self.PORT_RADIUS, self.PORT_RADIUS)
        del_rect, rot_rect = self._action_rects()
        path.addRect(del_rect)
        path.addRect(rot_rect)
        return path

    def paint(self, painter, option, widget):
        painter.setRenderHint(painter.RenderHint.Antialiasing)
        target = QRectF(-self.HALF, -self.HALF, self.WIDTH, self.HEIGHT)
        if not self.sprite.isNull():
            painter.drawPixmap(target.toRect(), self.sprite)
        else:
            painter.setBrush(QBrush(QColor(180, 200, 220)))
            painter.setPen(QPen(QColor(30, 30, 30), 1.2))
            painter.drawRect(target)

        # Ports (Kreise liegen weiterhin 50% über der Item-Kante, nur entlang der Kante verschoben)
        painter.setBrush(QBrush(QColor(250, 250, 250)))
        painter.setPen(QPen(QColor(10, 10, 10), 1.0))
        for p in self.SNAP_PORTS:
            painter.drawEllipse(p, self.PORT_RADIUS, self.PORT_RADIUS)

        # Nummer-Badge (optional)
        if self.flow_index is not None:
            badge_r = 10
            badge_rect = QRectF(-self.HALF + 4, -self.HALF + 4, 2*badge_r, 2*badge_r)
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
        local_pos = event.pos()
        if self._hovered:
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
        dlg = ElbowPropertiesDialog(self)
        if dlg.exec():
            dlg.apply_changes()
        event.accept()
        super().mouseDoubleClickEvent(event)