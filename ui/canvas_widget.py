# ui/canvas_widget.py

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QGraphicsScene, QDialog, QLabel, QGraphicsView,
    QVBoxLayout as QVLayout, QHBoxLayout, QPushButton, QInputDialog, QLineEdit
)
from PyQt6.QtGui import QTransform, QPainter, QWheelEvent, QPixmap, QKeySequence, QCursor
from PyQt6.QtCore import QPointF, Qt
from pathlib import Path
import json
import uuid

from .pipe_item import PipeItem
from .startblock_item import StartBlockItem
from .elbow_item import ElbowItem
from .tee_item import TeeItem
from .valve_item import ValveItem
from .reducer_item import ReducerItem
from .heater_item import HeaterItem
from .storage_item import StorageItem

from logic.pressure_loss import (
    velocity_from_mass_flow,
    darcy_pipe_loss,
    elbow_pressure_loss,
    valve_pressure_loss,
    reducer_pressure_loss,
    tee_pressure_loss,
    default_air_properties,
    dynamic_pressure,
)
from logic.debug import log, log_exc

SNAP_THRESHOLD = 14.0
DISCONNECT_THRESHOLD = 28.0
PROJECTS_DIR = Path(__file__).resolve().parent.parent / "projects"
PROJECTS_DIR.mkdir(exist_ok=True)


def _is_snap_item(it) -> bool:
    return hasattr(it, "SNAP_PORTS") and callable(getattr(it, "port_scene_position", None))


def _slugify(name: str) -> str:
    s = "".join(ch if ch.isalnum() or ch in ("-", "_") else "_" for ch in name.strip())
    return s or f"proj_{uuid.uuid4().hex[:6]}"


class PipelineScene(QGraphicsScene):
    def __init__(self, parent_canvas=None):
        super().__init__()
        self.parent_canvas = parent_canvas
        self.connections = []  # list[(itemA, portA, itemB, portB)]
        self.start_block = None
        self.port_roles = {}   # item -> {port_index: 'inlet'|'outlet'}
        self.suspend_snap = False

    def on_item_moved(self, moved_item):
        if self.suspend_snap:
            return
        if not _is_snap_item(moved_item):
            return

        for my_port_idx in range(len(moved_item.SNAP_PORTS)):
            my_pos = moved_item.port_scene_position(my_port_idx)
            nearest_dist = float("inf")
            nearest_item = None
            nearest_port = None

            for it in self.items():
                if it is moved_item:
                    continue
                if not _is_snap_item(it):
                    continue
                for other_port_idx in range(len(it.SNAP_PORTS)):
                    other_pos = it.port_scene_position(other_port_idx)
                    d = (other_pos - my_pos).manhattanLength()
                    if d < nearest_dist:
                        nearest_dist = d
                        nearest_item = it
                        nearest_port = other_port_idx

            if nearest_item and nearest_dist <= SNAP_THRESHOLD:
                if isinstance(moved_item, PipeItem) and isinstance(nearest_item, StartBlockItem):
                    if nearest_port in (2, 3):  # top/bottom
                        moved_item.setRotation(90)
                    else:
                        moved_item.setRotation(0)
                    my_pos = moved_item.port_scene_position(my_port_idx)

                target_pos = nearest_item.port_scene_position(nearest_port)
                delta = target_pos - my_pos
                moved_item.setPos(moved_item.pos() + delta)

                self._remove_connection(moved_item, my_port_idx)
                self._register_connection(moved_item, my_port_idx, nearest_item, nearest_port)

        self._cleanup_broken_connections(for_item=moved_item)
        self.update_flow_numbering()
        self.update_flow_roles()

    def mouseDoubleClickEvent(self, event):
        item = self.itemAt(event.scenePos(), QTransform())
        if isinstance(item, (PipeItem, StartBlockItem, ElbowItem, TeeItem, ValveItem, ReducerItem, HeaterItem, StorageItem)):
            item.mouseDoubleClickEvent(event)
            return
        super().mouseDoubleClickEvent(event)

    def _register_connection(self, a, a_port, b, b_port):
        for conn in self.connections:
            if (conn[0] is a and conn[1] == a_port and conn[2] is b and conn[3] == b_port) or \
               (conn[0] is b and conn[1] == b_port and conn[2] is a and conn[3] == a_port):
                return
        self.connections.append((a, a_port, b, b_port))
        if hasattr(a, "connections"):
            a.connections[a_port] = (b, b_port)
        if hasattr(b, "connections"):
            b.connections[b_port] = (a, a_port)

    def _remove_connection(self, item, port_index):
        new_conns = []
        for (a, ap, b, bp) in self.connections:
            if a is item and ap == port_index:
                if hasattr(a, "connections"):
                    a.connections.pop(ap, None)
                if hasattr(b, "connections"):
                    b.connections.pop(bp, None)
                continue
            if b is item and bp == port_index:
                if hasattr(b, "connections"):
                    b.connections.pop(bp, None)
                if hasattr(a, "connections"):
                    a.connections.pop(ap, None)
                continue
            new_conns.append((a, ap, b, bp))
        self.connections = new_conns

    def _cleanup_broken_connections(self, for_item=None):
        new_conns = []
        for (a, ap, b, bp) in self.connections:
            if for_item is not None and not (a is for_item or b is for_item):
                new_conns.append((a, ap, b, bp))
                continue
            try:
                pa = a.port_scene_position(ap)
                pb = b.port_scene_position(bp)
            except Exception:
                continue
            d = (pa - pb).manhattanLength()
            if d > DISCONNECT_THRESHOLD:
                if hasattr(a, "connections"):
                    a.connections.pop(ap, None)
                if hasattr(b, "connections"):
                    b.connections.pop(bp, None)
                continue
            new_conns.append((a, ap, b, bp))
        self.connections = new_conns

    def remove_item_and_connections(self, item):
        if isinstance(item, StartBlockItem):
            return
        new_conns = []
        for (a, ap, b, bp) in self.connections:
            if a is item or b is item:
                if a is item and hasattr(b, "connections"):
                    b.connections.pop(bp, None)
                if b is item and hasattr(a, "connections"):
                    a.connections.pop(ap, None)
                continue
            new_conns.append((a, ap, b, bp))
        self.connections = new_conns
        self.removeItem(item)
        self.update_flow_numbering()
        self.update_flow_roles()

    def build_adjacency(self):
        """
        Baut den Nachbarschaftsgraphen aus self.connections.
        Kanten über geschlossene Ventile werden herausgefiltert.
        """
        from .valve_item import ValveItem
        adj = {}
        for (a, ap, b, bp) in self.connections:
            if isinstance(a, ValveItem) and getattr(a, "is_open", True) is False:
                continue
            if isinstance(b, ValveItem) and getattr(b, "is_open", True) is False:
                continue
            adj.setdefault(a, set()).add(b)
            adj.setdefault(b, set()).add(a)
        return adj

    def _get_connection_ports(self, a, b):
        """
        Hilfsmethode: finde Port-Indizes (ap,bp) für die Verbindung a<->b.
        """
        for (x, xp, y, yp) in self.connections:
            if (x is a and y is b):
                return xp, yp
            if (y is a and x is b):
                return yp, xp
        return None, None

    def is_port_connection_closed(self, item, port_index) -> bool:
        """
        True, wenn die Verbindung an diesem Port direkt an ein geschlossenes Ventil grenzt.
        """
        from .valve_item import ValveItem
        for (a, ap, b, bp) in self.connections:
            if a is item and ap == port_index:
                if isinstance(a, ValveItem) and getattr(a, "is_open", True) is False:
                    return True
                if isinstance(b, ValveItem) and getattr(b, "is_open", True) is False:
                    return True
                return False
            if b is item and bp == port_index:
                if isinstance(b, ValveItem) and getattr(b, "is_open", True) is False:
                    return True
                if isinstance(a, ValveItem) and getattr(a, "is_open", True) is False:
                    return True
                return False
        return False

    def build_linear_path(self, start_item: StartBlockItem):
        """
        Baut einen linearen Pfad von start_item aus.
        Pfadwahl an T‑Stücken berücksichtigt preferred_out_port.
        Geschlossene Ventile sind bereits in build_adjacency() gefiltert.
        """
        from .tee_item import TeeItem
        adj = self.build_adjacency()
        path = []
        visited = set([start_item])
        cur = start_item
        prev = None
        while True:
            neigh_all = list(adj.get(cur, []))
            neigh = [n for n in neigh_all if n not in visited]
            if prev is not None:
                neigh = [n for n in neigh if n is not prev]

            if not neigh:
                break

            nxt = None
            if isinstance(cur, TeeItem):
                inlet_port = None
                if prev is not None:
                    inlet_port, _ = self._get_connection_ports(cur, prev)
                pref = getattr(cur, "preferred_out_port", None)
                if pref is not None:
                    for candidate in neigh:
                        cp, _ = self._get_connection_ports(cur, candidate)
                        if cp == pref:
                            nxt = candidate
                            break
                if nxt is None:
                    nxt = neigh[0]
            else:
                nxt = neigh[0]

            path.append(nxt)
            visited.add(nxt)
            prev, cur = cur, nxt
        return path

    def update_flow_numbering(self):
        for it in self.items():
            if hasattr(it, "flow_index"):
                it.flow_index = None
                it.update()
        start = self.start_block
        if start is None:
            return
        ordered = self.build_linear_path(start)
        for idx, node in enumerate(ordered, start=1):
            if hasattr(node, "flow_index"):
                node.flow_index = idx
                node.update()

    def _set_port_role(self, item, port_index, role):
        d = self.port_roles.setdefault(item, {})
        d[port_index] = role

    def update_flow_roles(self):
        self.port_roles = {}
        start = self.start_block
        if start is None:
            return

        visited = set([start])
        queue = [start]

        port_graph = {}
        for (a, ap, b, bp) in self.connections:
            port_graph.setdefault(a, []).append((ap, b, bp))
            port_graph.setdefault(b, []).append((bp, a, ap))

        while queue:
            u = queue.pop(0)
            for (up, v, vp) in port_graph.get(u, []):
                if v not in visited:
                    visited.add(v)
                    queue.append(v)
                    self._set_port_role(u, up, 'outlet')
                    self._set_port_role(v, vp, 'inlet')

        for item, plist in port_graph.items():
            roles = self.port_roles.setdefault(item, {})
            for (p_idx, other, other_p) in plist:
                if roles.get(p_idx) is None:
                    roles[p_idx] = 'outlet'

    def realign_connections(self, max_shift_px: float = 24.0):
        prev = self.suspend_snap
        self.suspend_snap = True
        try:
            for (a, ap, b, bp) in list(self.connections):
                try:
                    pa = a.port_scene_position(ap)
                    pb = b.port_scene_position(bp)
                except Exception:
                    continue
                dx = pa.x() - pb.x()
                dy = pa.y() - pb.y()
                delta_len = abs(dx) + abs(dy)
                if delta_len > 0.0 and delta_len <= max_shift_px:
                    b.setPos(b.pos() + (pa - pb))
        finally:
            self.suspend_snap = prev

    def calculate_pressure_series(self, start_item: StartBlockItem):
        # Initialzustand
        p_local = start_item.properties.get("pressure", 101325.0)
        T_K = start_item.properties.get("temperature", 293.15)
        rho = start_item.properties.get("rho", default_air_properties()[0])
        mu = default_air_properties(T_K, p_local)[1]
        m_dot = start_item.properties.get("mass_flow", 0.1)

        ordered = self.build_linear_path(start_item)
        results = []
        dp_cum = 0.0
        current_d = None

        for i, it in enumerate(ordered, 1):
            if isinstance(it, PipeItem):
                current_d = it.pipe_segment.diameter
                v = velocity_from_mass_flow(m_dot, rho, current_d)
                dp, Re, f = darcy_pipe_loss(
                    length=it.pipe_segment.length,
                    diameter=current_d,
                    rho=rho,
                    v=v,
                    mu=mu,
                    roughness=it.pipe_segment.roughness,
                    ff_method="swamee-jain"
                )
                label = f"Rohr L={it.pipe_segment.length} m, d={current_d} m (Re={Re:.0f}, f={f:.4f})"

            elif isinstance(it, ElbowItem):
                d = current_d if current_d else it.diameter
                v = velocity_from_mass_flow(m_dot, rho, d)
                rough = getattr(it, "roughness", 1e-4)
                loss_mode = "K" if getattr(it, "loss_method", "K") == "K" else "Leq"
                K_const = it.K if loss_mode == "K" else None
                r_over_D = (getattr(it, "radius", 0.15) / d) if d > 0 else 1.5
                theta_deg = getattr(it, "theta_deg", 90.0)
                dp, Re_b, f_b, zeta = elbow_pressure_loss(
                    rho=rho, v=v, mu=mu, d=d, roughness=rough,
                    mode=loss_mode, K_const=K_const,
                    r_over_D=r_over_D, theta_deg=theta_deg,
                    ff_method="swamee-jain"
                )
                label = f"Bogen D={d} m, R={getattr(it,'radius',0.15)} m, w={theta_deg:.0f}° (ζ={zeta:.3f}, Re={Re_b:.0f}, f={f_b:.4f}, {loss_mode})"

            elif isinstance(it, ValveItem):
                d = current_d if current_d else it.diameter
                v = velocity_from_mass_flow(m_dot, rho, d)
                if getattr(it, "loss_mode", "K") == "opening":
                    dp, zeta = valve_pressure_loss(rho=rho, v=v, K=None, opening_deg=getattr(it, "opening_deg", 90.0))
                else:
                    dp, zeta = valve_pressure_loss(rho=rho, v=v, K=getattr(it, "K", None), opening_deg=getattr(it, "opening_deg", 90.0))
                label = f"Klappe D={d} m (ζ={zeta:.3f}, {'offen' if getattr(it,'is_open',True) else 'geschlossen'})"

            elif isinstance(it, ReducerItem):
                roles = self.port_roles.get(it, {})
                inlet_ports = [pi for pi, r in roles.items() if r == 'inlet']
                inlet_port = inlet_ports[0] if inlet_ports else None

                upstream_d = current_d if current_d else (it.d_in if inlet_port in (None, 0) else it.d_out)
                v = velocity_from_mass_flow(m_dot, rho, upstream_d)

                mode = getattr(it, "mode", "conical")
                half_ang = getattr(it, "half_angle_deg", 15.0)

                if inlet_port is None:
                    d_in = it.d_in
                    d_out = it.d_out
                else:
                    d_in = it.d_in if inlet_port == 0 else it.d_out
                    d_out = it.d_out if inlet_port == 0 else it.d_in

                dp, zeta = reducer_pressure_loss(
                    rho=rho, v=v, d_in=d_in, d_out=d_out,
                    mode=mode, half_angle_deg=half_ang,
                    K_const=(getattr(it, "K", None) if mode == "K" else None)
                )
                current_d = d_out
                label = f"Reduzierung d_in={d_in}→d_out={d_out} m (ζ={zeta:.3f}, {mode})"

            elif isinstance(it, TeeItem):
                d = current_d if current_d else it.d_main
                v = velocity_from_mass_flow(m_dot, rho, d)
                mode_used = getattr(it, "mode", "through")

                next_item = ordered[i] if i < len(ordered) else None
                if next_item is not None and hasattr(it, "connections"):
                    path_out_port = None
                    for p_idx, (other, other_port) in getattr(it, "connections", {}).items():
                        if other is next_item:
                            path_out_port = p_idx
                            break
                    if path_out_port == 2:
                        mode_used = "branch"
                    elif path_out_port in (0, 1):
                        mode_used = "through"

                dp, zeta = tee_pressure_loss(
                    rho=rho, v=v, mode=mode_used,
                    K_through=getattr(it, "K_through", 0.6),
                    K_branch=getattr(it, "K_branch", 1.8)
                )
                label = f"T‑Stück d_main={it.d_main} m (ζ={zeta:.3f}, Modus={mode_used})"

            elif isinstance(it, HeaterItem) or isinstance(it, StorageItem):
                d = current_d if current_d else getattr(it, "diameter", 0.1)
                v = velocity_from_mass_flow(m_dot, rho, d)
                q = dynamic_pressure(rho, v)
                mode = getattr(it, "dp_mode", "fixed")
                if mode == "K":
                    dp = (getattr(it, "K", 2.0) or 0.0) * q
                else:
                    dp = float(getattr(it, "dp_fixed_Pa", 0.0) or 0.0)
                dp_cum += dp
                p_local = max(0.0, p_local - dp)

                T_K = float(getattr(it, "T_out_K", 293.15) or 293.15)
                rho, mu = default_air_properties(T_K, p_local)
                label = f"{'Heizer' if isinstance(it, HeaterItem) else 'Speicher'} D={d:.3f} m | T_out={T_K-273.15:.1f} °C | Δp={dp:.2f} Pa | ρ={rho:.3f} kg/m³ | V̇={m_dot/rho:.6f} m³/s"
                results.append((it, dp, dp_cum, label, i))
                continue

            else:
                continue

            dp_cum += dp if 'dp' in locals() else 0.0
            results.append((it, dp if 'dp' in locals() else 0.0, dp_cum, label, i))

        return results


class PipelineView(QGraphicsView):
    def __init__(self, scene, canvas_widget):
        super().__init__(scene)
        self._canvas = canvas_widget
        self.setAcceptDrops(True)
        self.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setResizeAnchor(QGraphicsView.ViewportAnchor.AnchorViewCenter)
        self._zoom_steps = 0
        self._zoom_min = -20
        self._zoom_max = 50

        self._pan_active = False
        self._pan_mode = None
        self._pan_last = None

        self._copy_buffer = None

        self.setDragMode(QGraphicsView.DragMode.NoDrag)

    def wheelEvent(self, event: QWheelEvent):
        angle = event.angleDelta().y()
        if angle == 0:
            return
        factor = 1.15 if angle > 0 else 1 / 1.15
        new_steps = self._zoom_steps + (1 if angle > 0 else -1)
        if new_steps < self._zoom_min or new_steps > self._zoom_max:
            return
        self._zoom_steps = new_steps
        self.scale(factor, factor)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.MiddleButton:
            self._pan_active = True
            self._pan_mode = 'middle'
            self._pan_last = event.pos()
            self.setCursor(QCursor(Qt.CursorShape.ClosedHandCursor))
            event.accept()
            return

        if event.button() == Qt.MouseButton.LeftButton and (event.modifiers() & Qt.KeyboardModifier.ShiftModifier):
            self._pan_active = True
            self._pan_mode = 'shift'
            self._pan_last = event.pos()
            self.setCursor(QCursor(Qt.CursorShape.ClosedHandCursor))
            event.accept()
            return

        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._pan_active and self._pan_last is not None:
            delta = event.pos() - self._pan_last
            self._pan_last = event.pos()
            self.horizontalScrollBar().setValue(self.horizontalScrollBar().value() - delta.x())
            self.verticalScrollBar().setValue(self.verticalScrollBar().value() - delta.y())
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        if self._pan_active:
            if (self._pan_mode == 'middle' and event.button() == Qt.MouseButton.MiddleButton) or \
               (self._pan_mode == 'shift' and event.button() == Qt.MouseButton.LeftButton):
                self._pan_active = False
                self._pan_mode = None
                self._pan_last = None
                self.unsetCursor()
                event.accept()
                return
        super().mouseReleaseEvent(event)

    def dragEnterEvent(self, event):
        allowed = ("pipe", "start", "elbow", "tee", "valve", "reducer", "heater", "storage")
        if event.mimeData().hasText() and event.mimeData().text() in allowed:
            if event.mimeData().text() == "start" and self.scene().start_block is not None:
                event.ignore()
                return
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragMoveEvent(self, event):
        allowed = ("pipe", "start", "elbow", "tee", "valve", "reducer", "heater", "storage")
        if event.mimeData().hasText() and event.mimeData().text() in allowed:
            if event.mimeData().text() == "start" and self.scene().start_block is not None:
                event.ignore()
                return
            event.acceptProposedAction()
        else:
            event.ignore()

    def dropEvent(self, event):
        kind = event.mimeData().text()
        pos = self.mapToScene(event.position().toPoint())
        if kind == "pipe":
            self._canvas.add_pipe(pos)
        elif kind == "start":
            if self.scene().start_block is None:
                self._canvas.add_start_block(pos)
        elif kind == "elbow":
            self._canvas.add_elbow(pos)
        elif kind == "tee":
            self._canvas.add_tee(pos)
        elif kind == "valve":
            self._canvas.add_valve(pos)
        elif kind == "reducer":
            self._canvas.add_reducer(pos)
        elif kind == "heater":
            self._canvas.add_heater(pos)
        elif kind == "storage":
            self._canvas.add_storage(pos)
        event.acceptProposedAction()
        self.scene().update_flow_numbering()
        self.scene().update_flow_roles()

    def keyPressEvent(self, event):
        if event.matches(QKeySequence.StandardKey.Copy):
            sels = self.scene().selectedItems()
            if sels:
                self._copy_buffer = self._canvas.serialize_item(sels[0])
            event.accept()
            return
        if event.matches(QKeySequence.StandardKey.Paste):
            if self._copy_buffer:
                self._canvas.paste_item(self._copy_buffer)
            event.accept()
            return
        if event.key() == Qt.Key.Key_Delete:
            sels = list(self.scene().selectedItems())
            for it in sels:
                from .startblock_item import StartBlockItem
                if isinstance(it, StartBlockItem):
                    continue
                if hasattr(self.scene(), "remove_item_and_connections"):
                    self.scene().remove_item_and_connections(it)
                else:
                    self.scene().removeItem(it)
            event.accept()
            return
        super().keyPressEvent(event)


class CanvasWidget(QWidget):
    def __init__(self):
        super().__init__()
        layout = QVBoxLayout()

        self.scene = PipelineScene(parent_canvas=self)
        self.view = PipelineView(self.scene, self)
        layout.addWidget(self.view)

        self.current_project_name = None
        self._pipe_defaults = {"dn": 50, "d1_mm": 60.3, "s_mm": 2.9, "insul_mm": 0.0, "Di_m": (60.3 - 2*2.9)/1000.0}

        start_item = StartBlockItem()
        start_item.setPos(QPointF(0, 0))
        self.scene.addItem(start_item)
        self.scene.start_block = start_item
        log("CanvasWidget initialized; scene created, start block added")

        btn_bar = QHBoxLayout()
        btn_compute = QPushButton("Compute Pressure Loss")
        btn_compute.clicked.connect(self.compute_pressure_loss)
        btn_save = QPushButton("Save Project")
        btn_save.clicked.connect(self.save_project_dialog)
        btn_bar.addStretch(1)
        btn_bar.addWidget(btn_compute)
        btn_bar.addSpacing(12)
        btn_bar.addWidget(btn_save)
        btn_bar.addStretch(1)
        layout.addLayout(btn_bar)

        self.setLayout(layout)
        self.scene.setSceneRect(-2000, -2000, 4000, 4000)
        self.scene.update_flow_numbering()
        self.scene.update_flow_roles()

    def set_pipe_defaults(self, d: dict):
        self._pipe_defaults = d

    def _compute_di_m(self, d1_mm: float | None, s_mm: float | None, insul_mm: float | None) -> float:
        if d1_mm is None:
            return 0.0
        s = float(s_mm) if s_mm is not None else 0.0
        ins = float(insul_mm) if insul_mm is not None else 0.0
        Di_mm = d1_mm - 2.0 * (s + ins)
        return max(0.0, Di_mm) / 1000.0

    def add_pipe(self, pos: QPointF = None):
        item = PipeItem()
        d = self._pipe_defaults
        try:
            item.pipe_segment.dn = int(d.get("dn"))
            item.pipe_segment.d1_mm = float(d.get("d1_mm"))
            item.pipe_segment.s_mm = float(d.get("s_mm") if d.get("s_mm") is not None else 0.0)
            item.pipe_segment.insul_mm = float(d.get("insul_mm") or 0.0)
            Di = self._compute_di_m(item.pipe_segment.d1_mm, item.pipe_segment.s_mm, item.pipe_segment.insul_mm)
            if Di > 0:
                item.pipe_segment.diameter = Di
        except Exception:
            pass
        if pos is None:
            pos = self.view.mapToScene(self.view.viewport().rect().center())
        item.setPos(pos)
        self.scene.addItem(item)
        self.scene.update_flow_numbering()
        self.scene.update_flow_roles()

    def add_start_block(self, pos: QPointF = None):
        if self.scene.start_block is not None:
            return
        item = StartBlockItem()
        item.setPos(pos if pos is not None else self.view.mapToScene(self.view.viewport().rect().center()))
        self.scene.addItem(item)
        self.scene.start_block = item
        self.scene.update_flow_numbering()
        self.scene.update_flow_roles()

    def add_elbow(self, pos: QPointF = None):
        item = ElbowItem()
        d = self._pipe_defaults
        try:
            d1_mm = float(d.get("d1_mm"))
            s_mm = float(d.get("s_mm") if d.get("s_mm") is not None else 0.0)
            ins_mm = float(d.get("insul_mm") or 0.0)
            item.diameter = self._compute_di_m(d1_mm, s_mm, ins_mm)
            item.dn = int(d.get("dn"))
            item.d1_mm = d1_mm
            item.s_mm = s_mm
            item.insul_mm = ins_mm
        except Exception:
            pass
        item.setPos(pos if pos is not None else self.view.mapToScene(self.view.viewport().rect().center()))
        self.scene.addItem(item)
        self.scene.update_flow_numbering()
        self.scene.update_flow_roles()

    def add_tee(self, pos: QPointF = None):
        item = TeeItem()
        d = self._pipe_defaults
        try:
            d1_mm = float(d.get("d1_mm"))
            s_mm = float(d.get("s_mm") if d.get("s_mm") is not None else 0.0)
            ins_mm = float(d.get("insul_mm") or 0.0)
            di_m = self._compute_di_m(d1_mm, s_mm, ins_mm)
            item.d_main = di_m
            item.d_branch = di_m
            item.dn = int(d.get("dn"))
            item.d1_mm = d1_mm
            item.s_mm = s_mm
            item.insul_mm = ins_mm
        except Exception:
            pass
        item.setPos(pos if pos is not None else self.view.mapToScene(self.view.viewport().rect().center()))
        self.scene.addItem(item)
        self.scene.update_flow_numbering()
        self.scene.update_flow_roles()

    def add_valve(self, pos: QPointF = None):
        item = ValveItem()
        d = self._pipe_defaults
        try:
            d1_mm = float(d.get("d1_mm"))
            s_mm = float(d.get("s_mm") if d.get("s_mm") is not None else 0.0)
            ins_mm = float(d.get("insul_mm") or 0.0)
            item.diameter = self._compute_di_m(d1_mm, s_mm, ins_mm)
            item.dn = int(d.get("dn"))
            item.d1_mm = d1_mm
            item.s_mm = s_mm
            item.insul_mm = ins_mm
        except Exception:
            pass
        item.setPos(pos if pos is not None else self.view.mapToScene(self.view.viewport().rect().center()))
        self.scene.addItem(item)
        self.scene.update_flow_numbering()
        self.scene.update_flow_roles()

    def add_reducer(self, pos: QPointF = None):
        item = ReducerItem()
        item.setPos(pos if pos is not None else self.view.mapToScene(self.view.viewport().rect().center()))
        self.scene.addItem(item)
        self.scene.update_flow_numbering()
        self.scene.update_flow_roles()

    def add_heater(self, pos: QPointF = None):
        item = HeaterItem()
        d = self._pipe_defaults
        try:
            d1_mm = float(d.get("d1_mm"))
            s_mm = float(d.get("s_mm") if d.get("s_mm") is not None else 0.0)
            ins_mm = float(d.get("insul_mm") or 0.0)
            item.diameter = self._compute_di_m(d1_mm, s_mm, ins_mm)
            item.dn = int(d.get("dn"))
            item.d1_mm = d1_mm
            item.s_mm = s_mm
            item.insul_mm = ins_mm
        except Exception:
            pass
        item.setPos(pos if pos is not None else self.view.mapToScene(self.view.viewport().rect().center()))
        self.scene.addItem(item)
        self.scene.update_flow_numbering()
        self.scene.update_flow_roles()

    def add_storage(self, pos: QPointF = None):
        item = StorageItem()
        d = self._pipe_defaults
        try:
            d1_mm = float(d.get("d1_mm"))
            s_mm = float(d.get("s_mm") if d.get("s_mm") is not None else 0.0)
            ins_mm = float(d.get("insul_mm") or 0.0)
            item.diameter = self._compute_di_m(d1_mm, s_mm, ins_mm)
            item.dn = int(d.get("dn"))
            item.d1_mm = d1_mm
            item.s_mm = s_mm
            item.insul_mm = ins_mm
        except Exception:
            pass
        item.setPos(pos if pos is not None else self.view.mapToScene(self.view.viewport().rect().center()))
        self.scene.addItem(item)
        self.scene.update_flow_numbering()
        self.scene.update_flow_roles()

    def apply_defaults_to_all(self, defaults: dict):
        self._pipe_defaults = defaults
        try:
            d1_mm = float(defaults.get("d1_mm")) if defaults.get("d1_mm") is not None else None
        except Exception:
            d1_mm = None
        try:
            s_mm = float(defaults.get("s_mm")) if defaults.get("s_mm") is not None else None
        except Exception:
            s_mm = None
        try:
            ins_mm = float(defaults.get("insul_mm") or 0.0)
        except Exception:
            ins_mm = 0.0
        try:
            dn = int(defaults.get("dn")) if defaults.get("dn") is not None else None
        except Exception:
            dn = None

        di_m = self._compute_di_m(d1_mm, s_mm, ins_mm)
        for it in self.scene.items():
            if isinstance(it, PipeItem):
                if dn is not None: it.pipe_segment.dn = dn
                if d1_mm is not None: it.pipe_segment.d1_mm = d1_mm
                if s_mm is not None: it.pipe_segment.s_mm = s_mm
                it.pipe_segment.insul_mm = ins_mm
                if di_m > 0:
                    it.pipe_segment.diameter = di_m
            elif isinstance(it, ElbowItem):
                if dn is not None: it.dn = dn
                if d1_mm is not None: it.d1_mm = d1_mm
                if s_mm is not None: it.s_mm = s_mm
                it.insul_mm = ins_mm
                if di_m > 0:
                    it.diameter = di_m
            elif isinstance(it, ValveItem):
                if dn is not None: it.dn = dn
                if d1_mm is not None: it.d1_mm = d1_mm
                if s_mm is not None: it.s_mm = s_mm
                it.insul_mm = ins_mm
                if di_m > 0:
                    it.diameter = di_m
            elif isinstance(it, TeeItem):
                if dn is not None: it.dn = dn
                if d1_mm is not None: it.d1_mm = d1_mm
                if s_mm is not None: it.s_mm = s_mm
                it.insul_mm = ins_mm
                if di_m > 0:
                    it.d_main = di_m
                    it.d_branch = di_m
        self.scene.update_flow_numbering()
        self.scene.update_flow_roles()

    def get_section_names(self) -> list[str]:
        ordered = self.scene.build_linear_path(self.scene.start_block) if self.scene.start_block else []
        reducer_indices = [i for i, it in enumerate(ordered) if isinstance(it, ReducerItem)]
        names = []
        if not reducer_indices:
            names.append("Gesamter Strang")
            return names
        names.append("Bis Reduzierung 1")
        for idx in range(len(reducer_indices)-1):
            names.append(f"Nach Reduzierung {idx+1} bis Reduzierung {idx+2}")
        names.append(f"Nach Reduzierung {len(reducer_indices)}")
        return names

    def apply_defaults_to_section(self, defaults: dict, section_index: int):
        self._pipe_defaults = defaults
        try:
            d1_mm = float(defaults.get("d1_mm")) if defaults.get("d1_mm") is not None else None
        except Exception:
            d1_mm = None
        try:
            s_mm = float(defaults.get("s_mm")) if defaults.get("s_mm") is not None else None
        except Exception:
            s_mm = None
        try:
            ins_mm = float(defaults.get("insul_mm") or 0.0)
        except Exception:
            ins_mm = 0.0
        try:
            dn = int(defaults.get("dn")) if defaults.get("dn") is not None else None
        except Exception:
            dn = None

        di_m = self._compute_di_m(d1_mm, s_mm, ins_mm)

        ordered = self.scene.build_linear_path(self.scene.start_block) if self.scene.start_block else []
        reducer_positions = [i for i, it in enumerate(ordered) if isinstance(it, ReducerItem)]

        if not reducer_positions:
            start_idx, end_idx = 0, len(ordered)
        else:
            if section_index == 0:
                start_idx, end_idx = 0, reducer_positions[0]
            elif 0 < section_index < len(reducer_positions):
                start_idx = reducer_positions[section_index-1] + 1
                end_idx = reducer_positions[section_index]
            else:
                start_idx = reducer_positions[-1] + 1
                end_idx = len(ordered)

        for i in range(start_idx, end_idx):
            it = ordered[i]
            if isinstance(it, PipeItem):
                if dn is not None: it.pipe_segment.dn = dn
                if d1_mm is not None: it.pipe_segment.d1_mm = d1_mm
                if s_mm is not None: it.pipe_segment.s_mm = s_mm
                it.pipe_segment.insul_mm = ins_mm
                if di_m > 0:
                    it.pipe_segment.diameter = di_m
            elif isinstance(it, ElbowItem):
                if dn is not None: it.dn = dn
                if d1_mm is not None: it.d1_mm = d1_mm
                if s_mm is not None: it.s_mm = s_mm
                it.insul_mm = ins_mm
                if di_m > 0:
                    it.diameter = di_m
            elif isinstance(it, ValveItem):
                if dn is not None: it.dn = dn
                if d1_mm is not None: it.d1_mm = d1_mm
                if s_mm is not None: it.s_mm = s_mm
                it.insul_mm = ins_mm
                if di_m > 0:
                    it.diameter = di_m
            elif isinstance(it, TeeItem):
                if dn is not None: it.dn = dn
                if d1_mm is not None: it.d1_mm = d1_mm
                if s_mm is not None: it.s_mm = s_mm
                it.insul_mm = ins_mm
                if di_m > 0:
                    it.d_main = di_m
                    it.d_branch = di_m

        if reducer_positions:
            if section_index == 0:
                pass
            elif 0 < section_index <= len(reducer_positions):
                up_red = reducer_positions[section_index-1]
                red_item = ordered[up_red]
                roles = self.scene.port_roles.get(red_item, {})
                inlet_ports = [pi for pi, r in roles.items() if r == 'inlet']
                inlet_port = inlet_ports[0] if inlet_ports else None
                di_in = di_m
                if inlet_port is None or inlet_port == 0:
                    red_item.d_in = di_in
                else:
                    red_item.d_out = di_in
            if section_index < len(reducer_positions):
                down_red = reducer_positions[section_index]
                red_item = ordered[down_red]
                roles = self.scene.port_roles.get(red_item, {})
                inlet_ports = [pi for pi, r in roles.items() if r == 'inlet']
                inlet_port = inlet_ports[0] if inlet_ports else None
                di_out = di_m
                if inlet_port is None or inlet_port == 0:
                    red_item.d_out = di_out
                else:
                    red_item.d_in = di_out

        self.scene.update_flow_numbering()
        self.scene.update_flow_roles()

    def serialize_item(self, it) -> dict | None:
        if isinstance(it, StartBlockItem):
            return None
        if isinstance(it, PipeItem):
            ps = it.pipe_segment
            return {
                "type": "pipe",
                "pos": [it.pos().x(), it.pos().y()],
                "rot": it.rotation(),
                "params": {
                    "length": ps.length,
                    "diameter": ps.diameter,
                    "roughness": ps.roughness,
                    "dn": getattr(ps, "dn", None),
                    "d1_mm": getattr(ps, "d1_mm", None),
                    "s_mm": getattr(ps, "s_mm", None),
                    "insul_mm": getattr(ps, "insul_mm", 0.0),
                },
            }
        if isinstance(it, ElbowItem):
            return {
                "type": "elbow",
                "pos": [it.pos().x(), it.pos().y()],
                "rot": it.rotation(),
                "params": {
                    "diameter": getattr(it, "diameter", None),
                    "loss_method": getattr(it, "loss_method", "K"),
                    "K": getattr(it, "K", None),
                    "roughness": getattr(it, "roughness", 1e-4),
                    "radius": getattr(it, "radius", 0.15),
                    "theta_deg": getattr(it, "theta_deg", 90.0),
                    "dn": getattr(it, "dn", None),
                    "d1_mm": getattr(it, "d1_mm", None),
                    "s_mm": getattr(it, "s_mm", None),
                    "insul_mm": getattr(it, "insul_mm", 0.0),
                    "port_top_x_frac": getattr(it, "port_top_x_frac", 0.25),
                    "port_left_y_frac": getattr(it, "port_left_y_frac", 0.25),
                },
            }
        if isinstance(it, TeeItem):
            return {
                "type": "tee",
                "pos": [it.pos().x(), it.pos().y()],
                "rot": it.rotation(),
                "params": {
                    "d_main": getattr(it, "d_main", None),
                    "d_branch": getattr(it, "d_branch", None),
                    "mode": getattr(it, "mode", "through"),
                    "K_through": getattr(it, "K_through", 0.6),
                    "K_branch": getattr(it, "K_branch", 1.8),
                    "dn": getattr(it, "dn", None),
                    "d1_mm": getattr(it, "d1_mm", None),
                    "s_mm": getattr(it, "s_mm", None),
                    "insul_mm": getattr(it, "insul_mm", 0.0),
                    "main_y_frac": getattr(it, "main_y_frac", 0.185),
                    "branch_x_frac": getattr(it, "branch_x_frac", 0.0),
                    "preferred_out_port": getattr(it, "preferred_out_port", None),
                },
            }
        if isinstance(it, ValveItem):
            return {
                "type": "valve",
                "pos": [it.pos().x(), it.pos().y()],
                "rot": it.rotation(),
                "params": {
                    "diameter": getattr(it, "diameter", None),
                    "K": getattr(it, "K", None),
                    "dn": getattr(it, "dn", None),
                    "d1_mm": getattr(it, "d1_mm", None),
                    "s_mm": getattr(it, "s_mm", None),
                    "insul_mm": getattr(it, "insul_mm", 0.0),
                    "left_y_frac": getattr(it, "left_y_frac", 0.75),
                    "right_y_frac": getattr(it, "right_y_frac", 0.75),
                    "loss_mode": getattr(it, "loss_mode", "K"),
                    "opening_deg": getattr(it, "opening_deg", 90.0),
                    "is_open": getattr(it, "is_open", True),
                },
            }
        if isinstance(it, ReducerItem):
            return {
                "type": "reducer",
                "pos": [it.pos().x(), it.pos().y()],
                "rot": it.rotation(),
                "params": {
                    "d_in": getattr(it, "d_in", None),
                    "d_out": getattr(it, "d_out", None),
                    "K": getattr(it, "K", None),
                    "mode": getattr(it, "mode", "conical"),
                    "half_angle_deg": getattr(it, "half_angle_deg", 15.0),
                },
            }
        if isinstance(it, HeaterItem):
            return {
                "type": "heater",
                "pos": [it.pos().x(), it.pos().y()],
                "rot": it.rotation(),
                "params": {
                    "diameter": getattr(it, "diameter", None),
                    "dp_mode": getattr(it, "dp_mode", "fixed"),
                    "dp_fixed_Pa": getattr(it, "dp_fixed_Pa", 0.0),
                    "K": getattr(it, "K", None),
                    "T_out_K": getattr(it, "T_out_K", 293.15),
                    "left_y_frac": getattr(it, "left_y_frac", 0.75),
                    "right_y_frac": getattr(it, "right_y_frac", 0.75),
                },
            }
        if isinstance(it, StorageItem):
            return {
                "type": "storage",
                "pos": [it.pos().x(), it.pos().y()],
                "rot": it.rotation(),
                "params": {
                    "diameter": getattr(it, "diameter", None),
                    "dp_mode": getattr(it, "dp_mode", "fixed"),
                    "dp_fixed_Pa": getattr(it, "dp_fixed_Pa", 0.0),
                    "K": getattr(it, "K", None),
                    "T_out_K": getattr(it, "T_out_K", 293.15),
                    "left_y_frac": getattr(it, "left_y_frac", 0.75),
                    "right_y_frac": getattr(it, "right_y_frac", 0.75),
                },
            }
        return None

    def paste_item(self, data: dict):
        t = data.get("type")
        pos = data.get("pos", [0, 0])
        rot = data.get("rot", 0)
        p = data.get("params", {})
        x, y = pos
        x += 30
        y += 30

        if t == "pipe":
            it = PipeItem()
            it.pipe_segment.length = p.get("length", 1.0)
            it.pipe_segment.diameter = p.get("diameter", 0.1)
            it.pipe_segment.roughness = p.get("roughness", 1e-4)
            for key in ("dn", "d1_mm", "s_mm", "insul_mm"):
                val = p.get(key, None)
                if val is not None:
                    setattr(it.pipe_segment, key, val)
        elif t == "elbow":
            it = ElbowItem()
            for key in ("diameter", "loss_method", "K", "roughness", "radius", "theta_deg", "dn", "d1_mm", "s_mm", "insul_mm"):
                setattr(it, key, p.get(key, getattr(it, key, None)))
            it.set_port_offsets(
                top_x_frac=p.get("port_top_x_frac", getattr(it, "port_top_x_frac", 0.25)),
                left_y_frac=p.get("port_left_y_frac", getattr(it, "port_left_y_frac", 0.25)),
            )
        elif t == "tee":
            it = TeeItem()
            for key in ("d_main", "d_branch", "mode", "K_through", "K_branch", "dn", "d1_mm", "s_mm", "insul_mm"):
                setattr(it, key, p.get(key, getattr(it, key, None)))
            it.preferred_out_port = p.get("preferred_out_port", getattr(it, "preferred_out_port", None))
            it.set_port_offsets(
                main_y_frac=p.get("main_y_frac", getattr(it, "main_y_frac", 0.185)),
                branch_x_frac=p.get("branch_x_frac", getattr(it, "branch_x_frac", 0.0)),
            )
        elif t == "valve":
            it = ValveItem()
            for key in ("diameter", "K", "dn", "d1_mm", "s_mm", "insul_mm"):
                setattr(it, key, p.get(key, getattr(it, key, None)))
            it.loss_mode = p.get("loss_mode", getattr(it, "loss_mode", "K"))
            it.opening_deg = p.get("opening_deg", getattr(it, "opening_deg", 90.0))
            it.is_open = p.get("is_open", getattr(it, "is_open", True))
            it.set_port_offsets(
                left_y_frac=p.get("left_y_frac", getattr(it, "left_y_frac", 0.75)),
                right_y_frac=p.get("right_y_frac", getattr(it, "right_y_frac", 0.75)),
            )
        elif t == "reducer":
            it = ReducerItem()
            for key in ("d_in", "d_out", "K", "mode", "half_angle_deg"):
                setattr(it, key, p.get(key, getattr(it, key, None)))
            # neue Metadaten bei Paste übernehmen
            for key in ("up_dn", "up_d1_mm", "up_s_mm", "up_insul_mm", "down_dn", "down_d1_mm", "down_s_mm", "down_insul_mm"):
                if key in p:
                    setattr(it, key, p.get(key))
        elif t == "heater":
            it = HeaterItem()
            for key in ("diameter","dp_mode","dp_fixed_Pa","K","T_out_K"):
                setattr(it, key, p.get(key, getattr(it, key, None)))
            it.set_port_offsets(
                left_y_frac=p.get("left_y_frac", getattr(it, "left_y_frac", 0.75)),
                right_y_frac=p.get("right_y_frac", getattr(it, "right_y_frac", 0.75)),
            )
        elif t == "storage":
            it = StorageItem()
            for key in ("diameter","dp_mode","dp_fixed_Pa","K","T_out_K"):
                setattr(it, key, p.get(key, getattr(it, key, None)))
            it.set_port_offsets(
                left_y_frac=p.get("left_y_frac", getattr(it, "left_y_frac", 0.75)),
                right_y_frac=p.get("right_y_frac", getattr(it, "right_y_frac", 0.75)),
            )
        else:
            return

        it.setPos(QPointF(x, y))
        it.setRotation(rot)
        self.scene.addItem(it)
        self.scene.update_flow_numbering()
        self.scene.update_flow_roles()

    def save_project_dialog(self):
        default_name = self.current_project_name or ""
        name, ok = QInputDialog.getText(self, "Projekt speichern", "Projektname:", QLineEdit.EchoMode.Normal, default_name)
        if not ok or not name.strip():
            return
        self.save_project(name.strip())

    def save_project(self, name: str):
        self.current_project_name = name
        slug = _slugify(name)
        json_path = PROJECTS_DIR / f"{slug}.json"
        png_path = PROJECTS_DIR / f"{slug}.png"

        data = self.serialize_scene()
        data["name"] = name
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        shot: QPixmap = self.view.viewport().grab()
        shot.save(str(png_path), "PNG")

    def serialize_scene(self) -> dict:
        def ensure_uid(it):
            if not hasattr(it, "uid") or not it.uid:
                setattr(it, "uid", uuid.uuid4().hex)
            return it.uid

        items_data = []
        for it in self.scene.items():
            if isinstance(it, StartBlockItem):
                uid = ensure_uid(it)
                items_data.append({
                    "type": "start",
                    "id": uid,
                    "pos": [it.pos().x(), it.pos().y()],
                    "rot": it.rotation(),
                    "properties": it.properties,  # enthält jetzt flow_mode und volumetric_flow (falls gesetzt)
                })
            elif isinstance(it, PipeItem):
                uid = ensure_uid(it)
                ps = it.pipe_segment
                items_data.append({
                    "type": "pipe",
                    "id": uid,
                    "pos": [it.pos().x(), it.pos().y()],
                    "rot": it.rotation(),
                    "params": {
                        "length": ps.length,
                        "diameter": ps.diameter,
                        "roughness": ps.roughness,
                        "dn": getattr(ps, "dn", None),
                        "d1_mm": getattr(ps, "d1_mm", None),
                        "s_mm": getattr(ps, "s_mm", None),
                        "insul_mm": getattr(ps, "insul_mm", 0.0),
                    }
                })
            elif isinstance(it, ElbowItem):
                uid = ensure_uid(it)
                items_data.append({
                    "type": "elbow",
                    "id": uid,
                    "pos": [it.pos().x(), it.pos().y()],
                    "rot": it.rotation(),
                    "params": {
                        "diameter": getattr(it, "diameter", None),
                        "loss_method": getattr(it, "loss_method", "K"),
                        "K": getattr(it, "K", None),
                        "roughness": getattr(it, "roughness", 1e-4),
                        "radius": getattr(it, "radius", 0.15),
                        "theta_deg": getattr(it, "theta_deg", 90.0),
                        "dn": getattr(it, "dn", None),
                        "d1_mm": getattr(it, "d1_mm", None),
                        "s_mm": getattr(it, "s_mm", None),
                        "insul_mm": getattr(it, "insul_mm", 0.0),
                        "port_top_x_frac": getattr(it, "port_top_x_frac", 0.25),
                        "port_left_y_frac": getattr(it, "port_left_y_frac", 0.25),
                    }
                })
            elif isinstance(it, TeeItem):
                uid = ensure_uid(it)
                items_data.append({
                    "type": "tee",
                    "id": uid,
                    "pos": [it.pos().x(), it.pos().y()],
                    "rot": it.rotation(),
                    "params": {
                        "d_main": getattr(it, "d_main", None),
                        "d_branch": getattr(it, "d_branch", None),
                        "mode": getattr(it, "mode", "through"),
                        "K_through": getattr(it, "K_through", 0.6),
                        "K_branch": getattr(it, "K_branch", 1.8),
                        "dn": getattr(it, "dn", None),
                        "d1_mm": getattr(it, "d1_mm", None),
                        "s_mm": getattr(it, "s_mm", None),
                        "insul_mm": getattr(it, "insul_mm", 0.0),
                        "main_y_frac": getattr(it, "main_y_frac", 0.185),
                        "branch_x_frac": getattr(it, "branch_x_frac", 0.0),
                        "preferred_out_port": getattr(it, "preferred_out_port", None),
                    }
                })
            elif isinstance(it, ValveItem):
                uid = ensure_uid(it)
                items_data.append({
                    "type": "valve",
                    "id": uid,
                    "pos": [it.pos().x(), it.pos().y()],
                    "rot": it.rotation(),
                    "params": {
                        "diameter": getattr(it, "diameter", None),
                        "K": getattr(it, "K", None),
                        "dn": getattr(it, "dn", None),
                        "d1_mm": getattr(it, "d1_mm", None),
                        "s_mm": getattr(it, "s_mm", None),
                        "insul_mm": getattr(it, "insul_mm", 0.0),
                        "left_y_frac": getattr(it, "left_y_frac", 0.75),
                        "right_y_frac": getattr(it, "right_y_frac", 0.75),
                        "loss_mode": getattr(it, "loss_mode", "K"),
                        "opening_deg": getattr(it, "opening_deg", 90.0),
                        "is_open": getattr(it, "is_open", True),
                    }
                })
            elif isinstance(it, ReducerItem):
                uid = ensure_uid(it)
                items_data.append({
                    "type": "reducer",
                    "id": uid,
                    "pos": [it.pos().x(), it.pos().y()],
                    "rot": it.rotation(),
                    "params": {
                        "d_in": getattr(it, "d_in", None),
                        "d_out": getattr(it, "d_out", None),
                        "K": getattr(it, "K", None),
                        "mode": getattr(it, "mode", "conical"),
                        "half_angle_deg": getattr(it, "half_angle_deg", 15.0),
                        # persistiere DN-Metadaten
                        "up_dn": getattr(it, "up_dn", None),
                        "up_d1_mm": getattr(it, "up_d1_mm", None),
                        "up_s_mm": getattr(it, "up_s_mm", None),
                        "up_insul_mm": getattr(it, "up_insul_mm", 0.0),
                        "down_dn": getattr(it, "down_dn", None),
                        "down_d1_mm": getattr(it, "down_d1_mm", None),
                        "down_s_mm": getattr(it, "down_s_mm", None),
                        "down_insul_mm": getattr(it, "down_insul_mm", 0.0),
                    }
                })
            elif isinstance(it, HeaterItem):
                uid = ensure_uid(it)
                items_data.append({
                    "type": "heater",
                    "id": uid,
                    "pos": [it.pos().x(), it.pos().y()],
                    "rot": it.rotation(),
                    "params": {
                        "diameter": getattr(it, "diameter", None),
                        "dp_mode": getattr(it, "dp_mode", "fixed"),
                        "dp_fixed_Pa": getattr(it, "dp_fixed_Pa", 0.0),
                        "K": getattr(it, "K", None),
                        "T_out_K": getattr(it, "T_out_K", 293.15),
                        "left_y_frac": getattr(it, "left_y_frac", 0.75),
                        "right_y_frac": getattr(it, "right_y_frac", 0.75),
                    }
                })
            elif isinstance(it, StorageItem):
                uid = ensure_uid(it)
                items_data.append({
                    "type": "storage",
                    "id": uid,
                    "pos": [it.pos().x(), it.pos().y()],
                    "rot": it.rotation(),
                    "params": {
                        "diameter": getattr(it, "diameter", None),
                        "dp_mode": getattr(it, "dp_mode", "fixed"),
                        "dp_fixed_Pa": getattr(it, "dp_fixed_Pa", 0.0),
                        "K": getattr(it, "K", None),
                        "T_out_K": getattr(it, "T_out_K", 293.15),
                        "left_y_frac": getattr(it, "left_y_frac", 0.75),
                        "right_y_frac": getattr(it, "right_y_frac", 0.75),
                    }
                })
            else:
                continue

        conns = []
        for (a, ap, b, bp) in self.scene.connections:
            a_id = getattr(a, "uid", None) or ensure_uid(a)
            b_id = getattr(b, "uid", None) or ensure_uid(b)
            conns.append([a_id, ap, b_id, bp])

        start_id = getattr(self.scene.start_block, "uid", None)
        if start_id is None:
            start_id = ensure_uid(self.scene.start_block)

        return {
            "start_id": start_id,
            "items": items_data,
            "connections": conns,
            "name": self.current_project_name or "",
        }

    def clear_scene_keep_sceneobj(self):
        for it in list(self.scene.items()):
            self.scene.removeItem(it)
        self.scene.connections = []
        self.scene.start_block = None
        self.port_roles = {}

    def load_project(self, json_path: Path):
        log(f"Canvas.load_project({json_path})")
        try:
            with open(json_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            self.current_project_name = data.get("name", json_path.stem)
            log(f"Project name set to '{self.current_project_name}'")
            self.load_scene(data)
            log("Canvas.load_project: load_scene finished")
        except Exception:
            log_exc("Canvas.load_project: exception")

    def load_scene(self, data: dict):
        log("Canvas.load_scene: start")
        try:
            self.scene.suspend_snap = True

            self.clear_scene_keep_sceneobj()
            id_map = {}
            items = data.get("items", [])
            log(f"Canvas.load_scene: items={len(items)}")
            for ent in items:
                t = ent.get("type"); uid = ent.get("id"); pos = ent.get("pos"); rot = ent.get("rot")
                log(f" add item type={t} id={uid} pos={pos} rot={rot}")
                if t == "start":
                    it = StartBlockItem()
                    it.properties = ent.get("properties", it.properties)
                    self.scene.addItem(it)
                    it.setPos(QPointF(pos[0], pos[1])); it.setRotation(rot); it.uid = uid
                    self.scene.start_block = it

                elif t == "pipe":
                    it = PipeItem(); p = ent.get("params", {})
                    it.pipe_segment.length = p.get("length", it.pipe_segment.length)
                    it.pipe_segment.diameter = p.get("diameter", it.pipe_segment.diameter)
                    it.pipe_segment.roughness = p.get("roughness", it.pipe_segment.roughness)
                    for key in ("dn","d1_mm","s_mm","insul_mm"):
                        val = p.get(key, None)
                        if val is not None:
                            setattr(it.pipe_segment, key, val)
                    self.scene.addItem(it); it.setPos(QPointF(pos[0], pos[1])); it.setRotation(rot); it.uid = uid

                elif t == "elbow":
                    it = ElbowItem(); p = ent.get("params", {})
                    for key in ("diameter","loss_method","K","roughness","radius","theta_deg","dn","d1_mm","s_mm","insul_mm"):
                        val = p.get(key, getattr(it, key, None))
                        setattr(it, key, val)
                    self.scene.addItem(it); it.setPos(QPointF(pos[0], pos[1])); it.setRotation(rot); it.uid = uid
                    it.set_port_offsets(
                        top_x_frac=p.get("port_top_x_frac", getattr(it, "port_top_x_frac", 0.25)),
                        left_y_frac=p.get("port_left_y_frac", getattr(it, "port_left_y_frac", 0.25)),
                    )

                elif t == "tee":
                    it = TeeItem(); p = ent.get("params", {})
                    for key in ("d_main","d_branch","mode","K_through","K_branch","dn","d1_mm","s_mm","insul_mm"):
                        val = p.get(key, getattr(it, key, None))
                        setattr(it, key, val)
                    it.preferred_out_port = p.get("preferred_out_port", getattr(it, "preferred_out_port", None))

                    self.scene.addItem(it); it.setPos(QPointF(pos[0], pos[1])); it.setRotation(rot); it.uid = uid
                    it.set_port_offsets(
                        main_y_frac=p.get("main_y_frac", getattr(it, "main_y_frac", 0.185)),
                        branch_x_frac=p.get("branch_x_frac", getattr(it, "branch_x_frac", 0.0)),
                    )

                elif t == "valve":
                    it = ValveItem(); p = ent.get("params", {})
                    for key in ("diameter","K","dn","d1_mm","s_mm","insul_mm"):
                        val = p.get(key, getattr(it, key, None))
                        setattr(it, key, val)
                    it.loss_mode = p.get("loss_mode", getattr(it, "loss_mode", "K"))
                    it.opening_deg = p.get("opening_deg", getattr(it, "opening_deg", 90.0))
                    it.is_open = p.get("is_open", getattr(it, "is_open", True))

                    self.scene.addItem(it); it.setPos(QPointF(pos[0], pos[1])); it.setRotation(rot); it.uid = uid
                    it.set_port_offsets(
                        left_y_frac=p.get("left_y_frac", getattr(it, "left_y_frac", 0.75)),
                        right_y_frac=p.get("right_y_frac", getattr(it, "right_y_frac", 0.75)),
                    )

                elif t == "reducer":
                    it = ReducerItem(); p = ent.get("params", {})
                    for key in ("d_in","d_out","K","mode","half_angle_deg"):
                        val = p.get(key, getattr(it, key, None))
                        setattr(it, key, val)
                    # neue DN-Metadaten herstellen
                    for key in ("up_dn", "up_d1_mm", "up_s_mm", "up_insul_mm", "down_dn", "down_d1_mm", "down_s_mm", "down_insul_mm"):
                        if key in p:
                            setattr(it, key, p.get(key))

                    self.scene.addItem(it); it.setPos(QPointF(pos[0], pos[1])); it.setRotation(rot); it.uid = uid

                elif t == "heater":
                    it = HeaterItem(); p = ent.get("params", {})
                    for key in ("diameter","dp_mode","dp_fixed_Pa","K","T_out_K"):
                        val = p.get(key, getattr(it, key, None))
                        setattr(it, key, val)
                    self.scene.addItem(it); it.setPos(QPointF(pos[0], pos[1])); it.setRotation(rot); it.uid = uid
                    it.set_port_offsets(
                        left_y_frac=p.get("left_y_frac", getattr(it, "left_y_frac", 0.75)),
                        right_y_frac=p.get("right_y_frac", getattr(it, "right_y_frac", 0.75)),
                    )

                elif t == "storage":
                    it = StorageItem(); p = ent.get("params", {})
                    for key in ("diameter","dp_mode","dp_fixed_Pa","K","T_out_K"):
                        val = p.get(key, getattr(it, key, None))
                        setattr(it, key, val)
                    self.scene.addItem(it); it.setPos(QPointF(pos[0], pos[1])); it.setRotation(rot); it.uid = uid
                    it.set_port_offsets(
                        left_y_frac=p.get("left_y_frac", getattr(it, "left_y_frac", 0.75)),
                        right_y_frac=p.get("right_y_frac", getattr(it, "right_y_frac", 0.75)),
                    )

                else:
                    log(f"  skip unknown item type={t}")
                    continue
                id_map[uid] = it

            conns = data.get("connections", [])
            log(f"Canvas.load_scene: connections={len(conns)}")
            for a_id, ap, b_id, bp in conns:
                a = id_map.get(a_id); b = id_map.get(b_id)
                if a and b:
                    self.scene._register_connection(a, ap, b, bp)
                    log(f" conn: {a_id}:{ap} <-> {b_id}:{bp}")

            start_id = data.get("start_id")
            if start_id and start_id in id_map:
                self.scene.start_block = id_map[start_id]
                log(f" start_id set to {start_id}")

            self.scene.update_flow_numbering(); log(" update_flow_numbering done")
            self.scene.update_flow_roles(); log(" update_flow_roles done")
            self.scene.realign_connections(); log(" realign_connections done")

            log("Canvas.load_scene: end ok")
        except Exception:
            log_exc("Canvas.load_scene: exception")
            raise
        finally:
            self.scene.suspend_snap = False

    def compute_pressure_loss(self):
        start_item = self.scene.start_block
        if start_item is None:
            self._show_message("Kein Startblock gefunden.")
            return
        self.scene.update_flow_numbering()
        self.scene.update_flow_roles()
        series = self.scene.calculate_pressure_series(start_item)
        if not series:
            self._show_message("Keine verbundenen Elemente gefunden.")
            return

        dlg = QDialog(self)
        dlg.setWindowTitle("Druckverluste entlang des Pfades")
        vl = QVLayout(dlg)
        dp_total = series[-1][2]
        vl.addWidget(QLabel(f"Gesamt Δp = {dp_total:.4f} Pa"))
        for it, dp, dp_cum, label, idx in series:
            vl.addWidget(QLabel(f"{idx:02d}: {label} | Δp={dp:.4f} Pa | ΣΔp={dp_cum:.4f} Pa"))
        dlg.setLayout(vl)
        dlg.exec()

    def _show_message(self, text: str):
        dlg = QDialog(self)
        dlg.setWindowTitle("Hinweis")
        vl = QVLayout(dlg)
        vl.addWidget(QLabel(text))
        dlg.setLayout(vl)
        dlg.exec()