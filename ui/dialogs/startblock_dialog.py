# ui/dialogs/startblock_dialog.py

from PyQt6.QtWidgets import QDialog, QFormLayout, QComboBox, QDoubleSpinBox, QLabel, QPushButton, QHBoxLayout, QWidget, QVBoxLayout
from PyQt6.QtCore import Qt

class StartBlockDialog(QDialog):
    def __init__(self, values: dict):
        super().__init__()
        self.setWindowTitle("Startblock Eigenschaften")
        self._values = dict(values or {})

        # Druck
        self.p_value = QDoubleSpinBox()
        self.p_value.setDecimals(4)
        self.p_value.setRange(0.0, 1e9)
        self.p_unit = QComboBox()
        self.p_unit.addItems(["Pa", "kPa", "mbar", "bar", "MPa"])

        # Temperatur
        self.T_value = QDoubleSpinBox()
        self.T_value.setDecimals(2)
        self.T_value.setRange(-273.15, 3000.0)
        self.T_unit = QComboBox()
        self.T_unit.addItems(["°C", "K"])

        # Dichte
        self.rho_value = QDoubleSpinBox()
        self.rho_value.setDecimals(6)
        self.rho_value.setRange(0.001, 10000.0)
        self.rho_unit = QLabel("kg/m³")

        # Flussmodus
        self.flow_mode = QComboBox()
        self.flow_mode.addItems(["Massenstrom", "Volumenstrom"])
        self.flow_mode.currentTextChanged.connect(self._on_flow_mode_changed)

        # Massenstrom
        self.mdot_value = QDoubleSpinBox()
        self.mdot_value.setDecimals(6)
        self.mdot_value.setRange(0.0, 1e6)
        self.mdot_unit = QComboBox()
        self.mdot_unit.addItems(["kg/s", "kg/h"])

        # Volumenstrom
        self.vdot_value = QDoubleSpinBox()
        self.vdot_value.setDecimals(6)
        self.vdot_value.setRange(0.0, 1e9)
        self.vdot_unit = QComboBox()
        self.vdot_unit.addItems(["m³/s", "m³/h"])

        # Layout
        f = QFormLayout(self)
        f.addRow("Druck", self._row(self.p_value, self.p_unit))
        f.addRow("Temperatur", self._row(self.T_value, self.T_unit))
        f.addRow("Dichte ρ", self._row(self.rho_value, self.rho_unit))
        f.addRow("Fluss-Modus", self.flow_mode)
        f.addRow("Massenstrom ṁ", self._row(self.mdot_value, self.mdot_unit))
        f.addRow("Volumenstrom Ṽ", self._row(self.vdot_value, self.vdot_unit))
        btn_ok = QPushButton("OK")
        btn_cancel = QPushButton("Abbrechen")
        btn_ok.clicked.connect(self.accept)
        btn_cancel.clicked.connect(self.reject)
        h = QHBoxLayout()
        h.addWidget(btn_ok)
        h.addWidget(btn_cancel)
        f.addRow(h)

        # initiale Werte laden
        self._load_from_values()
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

    def _on_flow_mode_changed(self, txt):
        mass_mode = (txt == "Massenstrom")
        self.mdot_value.setEnabled(mass_mode)
        self.mdot_unit.setEnabled(mass_mode)
        self.vdot_value.setEnabled(not mass_mode)
        self.vdot_unit.setEnabled(not mass_mode)

    def _load_from_values(self):
        P_Pa = float(self._values.get("pressure", 101325.0))
        T_K = float(self._values.get("temperature", 293.15))
        rho = float(self._values.get("rho", 1.2))
        mdot = float(self._values.get("mass_flow", 0.1))
        vdot = float(self._values.get("volumetric_flow", mdot / rho if rho > 0 else 0.0))
        flow_mode = self._values.get("flow_mode", "mass")

        # Einheiten-Felder laden (mit bestehenden UI-Einheiten)
        self.p_value.setValue(self._p_from_Pa(P_Pa, self.p_unit.currentText()))
        self.T_value.setValue(self._T_from_K(T_K, self.T_unit.currentText()))
        self.rho_value.setValue(rho)

        if flow_mode == "mass":
            self.flow_mode.setCurrentText("Massenstrom")
            self.mdot_value.setValue(self._mdot_from_kgs(mdot, self.mdot_unit.currentText()))
            self.vdot_value.setValue(self._vdot_from_m3s(vdot, self.vdot_unit.currentText()))
        else:
            self.flow_mode.setCurrentText("Volumenstrom")
            self.vdot_value.setValue(self._vdot_from_m3s(vdot, self.vdot_unit.currentText()))
            self.mdot_value.setValue(self._mdot_from_kgs(mdot, self.mdot_unit.currentText()))

    def get_values(self) -> dict:
        # Zurückgeben in Basis-Einheiten, + UI-Modus-Info
        P_Pa = self._p_to_Pa(self.p_value.value(), self.p_unit.currentText())
        T_K = self._T_to_K(self.T_value.value(), self.T_unit.currentText())
        rho = self.rho_value.value()
        if self.flow_mode.currentText() == "Massenstrom":
            mdot_kgs = self._mdot_to_kgs(self.mdot_value.value(), self.mdot_unit.currentText())
            vdot_m3s = mdot_kgs / rho if rho > 0 else 0.0
            flow_mode = "mass"
        else:
            vdot_m3s = self._vdot_to_m3s(self.vdot_value.value(), self.vdot_unit.currentText())
            mdot_kgs = rho * vdot_m3s
            flow_mode = "volume"
        return {
            "pressure": float(P_Pa),
            "temperature": float(T_K),
            "rho": float(rho),
            "mass_flow": float(mdot_kgs),
            "volumetric_flow": float(vdot_m3s),
            "flow_mode": flow_mode,
        }