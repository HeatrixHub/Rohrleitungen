# ui/startblock_panel.py

from PyQt6.QtWidgets import QWidget, QFormLayout, QComboBox, QDoubleSpinBox, QLabel, QPushButton, QHBoxLayout, QVBoxLayout
from PyQt6.QtCore import Qt

class StartBlockPanel(QWidget):
    def __init__(self, canvas_provider):
        super().__init__()
        self.canvas_provider = canvas_provider  # callable -> CanvasWidget

        # Druck
        self.p_value = QDoubleSpinBox()
        self.p_value.setDecimals(4)
        self.p_value.setRange(0.0, 1e9)
        self.p_value.setValue(101325.0)
        self.p_unit = QComboBox()
        self.p_unit.addItems(["Pa", "kPa", "mbar", "bar", "MPa"])

        # Temperatur
        self.T_value = QDoubleSpinBox()
        self.T_value.setDecimals(2)
        self.T_value.setRange(-273.15, 3000.0)
        self.T_value.setValue(20.0)
        self.T_unit = QComboBox()
        self.T_unit.addItems(["°C", "K"])

        # Dichte
        self.rho_value = QDoubleSpinBox()
        self.rho_value.setDecimals(6)
        self.rho_value.setRange(0.001, 10000.0)
        self.rho_value.setValue(1.2)
        self.rho_unit = QLabel("kg/m³")

        # Flussmodus: Massenstrom oder Volumenstrom
        self.flow_mode = QComboBox()
        self.flow_mode.addItems(["Massenstrom", "Volumenstrom"])
        self.flow_mode.currentTextChanged.connect(self._on_flow_mode_changed)

        # Massenstrom
        self.mdot_value = QDoubleSpinBox()
        self.mdot_value.setDecimals(6)
        self.mdot_value.setRange(0.0, 1e6)
        self.mdot_value.setValue(0.1)
        self.mdot_unit = QComboBox()
        self.mdot_unit.addItems(["kg/s", "kg/h"])

        # Volumenstrom
        self.vdot_value = QDoubleSpinBox()
        self.vdot_value.setDecimals(6)
        self.vdot_value.setRange(0.0, 1e9)
        self.vdot_value.setValue(0.0)
        self.vdot_unit = QComboBox()
        self.vdot_unit.addItems(["m³/s", "m³/h"])

        btn_apply = QPushButton("Auf Startblock anwenden")
        btn_load = QPushButton("Vom Startblock laden")

        btn_apply.clicked.connect(self.apply_to_start)
        btn_load.clicked.connect(self.load_from_start)

        # Layout
        f = QFormLayout()
        f.addRow("Druck", self._row(self.p_value, self.p_unit))
        f.addRow("Temperatur", self._row(self.T_value, self.T_unit))
        f.addRow("Dichte ρ", self._row(self.rho_value, self.rho_unit))
        f.addRow("Fluss-Modus", self.flow_mode)
        f.addRow("Massenstrom ṁ", self._row(self.mdot_value, self.mdot_unit))
        f.addRow("Volumenstrom Ṽ", self._row(self.vdot_value, self.vdot_unit))
        h = QHBoxLayout()
        h.addWidget(btn_apply)
        h.addWidget(btn_load)
        f.addRow(h)
        self.setLayout(f)

        # Start: Massenstrom aktiv
        self._on_flow_mode_changed(self.flow_mode.currentText())

    def _row(self, w1, w2):
        h = QHBoxLayout()
        h.addWidget(w1)
        if isinstance(w2, QWidget):
            h.addWidget(w2)
        else:
            lab = QLabel(str(w2))
            h.addWidget(lab)
        h.addStretch(1)
        wrap = QWidget()
        wrap.setLayout(h)
        return wrap

    # Konvertierungen
    def _p_to_Pa(self, val, unit):
        if unit == "Pa": return val
        if unit == "kPa": return val * 1e3
        if unit == "mbar": return val * 100.0
        if unit == "bar": return val * 1e5
        if unit == "MPa": return val * 1e6
        return val

    def _p_from_Pa(self, Pa, unit):
        if unit == "Pa": return Pa
        if unit == "kPa": return Pa / 1e3
        if unit == "mbar": return Pa / 100.0
        if unit == "bar": return Pa / 1e5
        if unit == "MPa": return Pa / 1e6
        return Pa

    def _T_to_K(self, val, unit):
        return val + 273.15 if unit == "°C" else val

    def _T_from_K(self, K, unit):
        return K - 273.15 if unit == "°C" else K

    def _mdot_to_kgs(self, val, unit):
        return val / 3600.0 if unit == "kg/h" else val

    def _mdot_from_kgs(self, kgs, unit):
        return kgs * 3600.0 if unit == "kg/h" else kgs

    def _vdot_to_m3s(self, val, unit):
        return val / 3600.0 if unit == "m³/h" else val

    def _vdot_from_m3s(self, m3s, unit):
        return m3s * 3600.0 if unit == "m³/h" else m3s

    def _on_flow_mode_changed(self, mode_text: str):
        # Nur das ausgewählte Feld aktivieren, das andere passiv (wird aus ρ umgerechnet)
        mass_mode = (mode_text == "Massenstrom")
        self.mdot_value.setEnabled(mass_mode)
        self.mdot_unit.setEnabled(mass_mode)
        self.vdot_value.setEnabled(not mass_mode)
        self.vdot_unit.setEnabled(not mass_mode)
        # Wenn von Modus gewechselt wird, die jeweils andere Größe neu berechnen (falls möglich)
        rho = self.rho_value.value()
        if mass_mode:
            # aus vdot -> mdot
            vdot_m3s = self._vdot_to_m3s(self.vdot_value.value(), self.vdot_unit.currentText())
            if rho > 0 and vdot_m3s > 0:
                mdot_kgs = rho * vdot_m3s
                self.mdot_value.setValue(self._mdot_from_kgs(mdot_kgs, self.mdot_unit.currentText()))
        else:
            # aus mdot -> vdot
            mdot_kgs = self._mdot_to_kgs(self.mdot_value.value(), self.mdot_unit.currentText())
            if rho > 0 and mdot_kgs > 0:
                vdot_m3s = mdot_kgs / rho
                self.vdot_value.setValue(self._vdot_from_m3s(vdot_m3s, self.vdot_unit.currentText()))

    def apply_to_start(self):
        canvas = self.canvas_provider()
        sb = canvas.scene.start_block
        if sb is None:
            return
        P_Pa = self._p_to_Pa(self.p_value.value(), self.p_unit.currentText())
        T_K = self._T_to_K(self.T_value.value(), self.T_unit.currentText())
        rho = self.rho_value.value()

        # Modus beachten
        if self.flow_mode.currentText() == "Massenstrom":
            mdot = self._mdot_to_kgs(self.mdot_value.value(), self.mdot_unit.currentText())
            vdot_m3s = (mdot / rho) if rho > 0 else 0.0
        else:
            vdot_m3s = self._vdot_to_m3s(self.vdot_value.value(), self.vdot_unit.currentText())
            mdot = rho * vdot_m3s

        sb.properties["pressure"] = P_Pa
        sb.properties["temperature"] = T_K
        sb.properties["rho"] = rho
        sb.properties["mass_flow"] = mdot
        # Zusätzliche Felder für Konsistenz der UI
        sb.properties["flow_mode"] = "mass" if self.flow_mode.currentText() == "Massenstrom" else "volume"
        sb.properties["volumetric_flow"] = vdot_m3s

    def load_from_start(self):
        canvas = self.canvas_provider()
        sb = canvas.scene.start_block
        if sb is None:
            return
        P_Pa = sb.properties.get("pressure", 101325.0)
        T_K = sb.properties.get("temperature", 293.15)
        rho = sb.properties.get("rho", 1.2)
        mdot = sb.properties.get("mass_flow", 0.1)
        vdot = sb.properties.get("volumetric_flow", mdot / rho if rho > 0 else 0.0)
        flow_mode = sb.properties.get("flow_mode", "mass")

        # aktuelle Units beibehalten
        self.p_value.setValue(self._p_from_Pa(P_Pa, self.p_unit.currentText()))
        self.T_value.setValue(self._T_from_K(T_K, self.T_unit.currentText()))
        self.rho_value.setValue(float(rho))

        # Modus setzen
        if flow_mode == "mass":
            self.flow_mode.setCurrentText("Massenstrom")
            self.mdot_value.setValue(self._mdot_from_kgs(mdot, self.mdot_unit.currentText()))
            self.vdot_value.setValue(self._vdot_from_m3s(vdot, self.vdot_unit.currentText()))
        else:
            self.flow_mode.setCurrentText("Volumenstrom")
            self.vdot_value.setValue(self._vdot_from_m3s(vdot, self.vdot_unit.currentText()))
            self.mdot_value.setValue(self._mdot_from_kgs(mdot, self.mdot_unit.currentText()))