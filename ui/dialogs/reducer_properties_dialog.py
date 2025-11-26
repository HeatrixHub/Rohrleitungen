# ui/dialogs/reducer_properties_dialog.py

from PyQt6.QtWidgets import QDialog, QFormLayout, QLineEdit, QPushButton, QHBoxLayout, QComboBox, QLabel, QCheckBox, QDoubleSpinBox, QGroupBox, QVBoxLayout
from math import atan, degrees
import math
from logic.dn_table import dn_list, d1_list_for_dn, s_list_for_dn_d1, inner_diameter_m

class ReducerPropertiesDialog(QDialog):
    def __init__(self, reducer_item):
        super().__init__()
        self.setWindowTitle("Reduzierung Eigenschaften")
        self.red = reducer_item

        # Verlust-Modus
        self.mode_combo = QComboBox()
        self.mode_combo.addItems(["conical", "sudden", "K"])
        self.mode_combo.setCurrentText(getattr(self.red, "mode", "conical"))
        self.k_edit = QLineEdit(str(getattr(self.red, "K", 0.5)))

        # Eingabeart: Winkel oder Länge
        self.geom_combo = QComboBox()
        self.geom_combo.addItems(["Winkel", "Länge"])
        self.geom_combo.setCurrentText("Winkel")
        self.half_ang_spin = QDoubleSpinBox()
        self.half_ang_spin.setRange(1.0, 45.0)
        self.half_ang_spin.setDecimals(2)
        self.half_ang_spin.setValue(self._safe_angle(getattr(self.red, "half_angle_deg", 15.0)))
        self.length_spin = QDoubleSpinBox()
        self.length_spin.setRange(0.001, 100.0)
        self.length_spin.setDecimals(3)
        self.length_spin.setValue(0.5)
        self.length_spin.setEnabled(False)
        self.geom_combo.currentTextChanged.connect(self._on_geom_change)

        # Anzeige: aktuell Reduzierung/Aufweitung
        self.use_label = QLabel("-")

        # Upstream (Einlass)
        up_box = QGroupBox("Einlass (Upstream)")
        up_lay = QFormLayout()
        self.up_dn_cb = QComboBox(); self.up_dn_cb.addItems([str(v) for v in dn_list()])
        self.up_d1_cb = QComboBox(); self.up_s_cb = QComboBox()
        self.up_custom_s = QCheckBox("Benutzerdef. s")
        self.up_s_spin = QDoubleSpinBox(); self.up_s_spin.setRange(0.0, 50.0); self.up_s_spin.setDecimals(2); self.up_s_spin.setSingleStep(0.1); self.up_s_spin.setEnabled(False)
        self.up_insul_chk = QCheckBox("Isolierung innen")
        self.up_insul_spin = QDoubleSpinBox(); self.up_insul_spin.setRange(0.0, 50.0); self.up_insul_spin.setDecimals(2); self.up_insul_spin.setSingleStep(0.1); self.up_insul_spin.setEnabled(False)
        self.up_di_lbl = QLabel("-")
        up_lay.addRow("DN", self.up_dn_cb)
        up_lay.addRow("Außendurchmesser d1 [mm]", self.up_d1_cb)
        up_lay.addRow("Wandstärke s [mm]", self.up_s_cb)
        up_lay.addRow(self.up_custom_s, self.up_s_spin)
        up_lay.addRow(self.up_insul_chk, self.up_insul_spin)
        up_lay.addRow("Innen-Ø Di [m]", self.up_di_lbl)
        up_box.setLayout(up_lay)

        # Downstream (Auslass)
        down_box = QGroupBox("Auslass (Downstream)")
        down_lay = QFormLayout()
        self.down_dn_cb = QComboBox(); self.down_dn_cb.addItems([str(v) for v in dn_list()])
        self.down_d1_cb = QComboBox(); self.down_s_cb = QComboBox()
        self.down_custom_s = QCheckBox("Benutzerdef. s")
        self.down_s_spin = QDoubleSpinBox(); self.down_s_spin.setRange(0.0, 50.0); self.down_s_spin.setDecimals(2); self.down_s_spin.setSingleStep(0.1); self.down_s_spin.setEnabled(False)
        self.down_insul_chk = QCheckBox("Isolierung innen")
        self.down_insul_spin = QDoubleSpinBox(); self.down_insul_spin.setRange(0.0, 50.0); self.down_insul_spin.setDecimals(2); self.down_insul_spin.setSingleStep(0.1); self.down_insul_spin.setEnabled(False)
        self.down_di_lbl = QLabel("-")
        down_lay.addRow("DN", self.down_dn_cb)
        down_lay.addRow("Außendurchmesser d1 [mm]", self.down_d1_cb)
        down_lay.addRow("Wandstärke s [mm]", self.down_s_cb)
        down_lay.addRow(self.down_custom_s, self.down_s_spin)
        down_lay.addRow(self.down_insul_chk, self.down_insul_spin)
        down_lay.addRow("Innen-Ø Di [m]", self.down_di_lbl)
        down_box.setLayout(down_lay)

        # Verkabelung
        self.up_dn_cb.currentTextChanged.connect(self._on_up_dn_changed)
        self.up_d1_cb.currentTextChanged.connect(self._on_up_d1_changed)
        self.up_s_cb.currentTextChanged.connect(self._update_up_di)
        self.up_custom_s.toggled.connect(self._on_up_custom_s_toggled)
        self.up_s_spin.valueChanged.connect(self._update_up_di)
        self.up_insul_chk.toggled.connect(self._on_up_insul_toggled)
        self.up_insul_spin.valueChanged.connect(self._update_up_di)

        self.down_dn_cb.currentTextChanged.connect(self._on_down_dn_changed)
        self.down_d1_cb.currentTextChanged.connect(self._on_down_d1_changed)
        self.down_s_cb.currentTextChanged.connect(self._update_down_di)
        self.down_custom_s.toggled.connect(self._on_down_custom_s_toggled)
        self.down_s_spin.valueChanged.connect(self._update_down_di)
        self.down_insul_chk.toggled.connect(self._on_down_insul_toggled)
        self.down_insul_spin.valueChanged.connect(self._update_down_di)

        lay = QFormLayout(self)
        lay.addRow("Verlust‑Modus", self.mode_combo)
        lay.addRow("Eingabe über", self.geom_combo)
        lay.addRow("Halbwinkel [°] (Winkel‑Modus)", self.half_ang_spin)
        lay.addRow("Reduzierlänge L [m] (Längen‑Modus)", self.length_spin)
        lay.addRow("K (nur Modus 'K')", self.k_edit)
        lay.addRow("Aktuelle Verwendung", self.use_label)
        vb = QVBoxLayout()
        vb.addWidget(up_box)
        vb.addWidget(down_box)
        lay.addRow(vb)

        btn_ok = QPushButton("OK")
        btn_cancel = QPushButton("Abbrechen")
        btn_ok.clicked.connect(self.accept)
        btn_cancel.clicked.connect(self.reject)
        h = QHBoxLayout()
        h.addWidget(btn_ok)
        h.addWidget(btn_cancel)
        lay.addRow(h)

        # initiale Defaults und Anzeige
        self._on_up_dn_changed(self.up_dn_cb.currentText())
        self._on_down_dn_changed(self.down_dn_cb.currentText())
        # Vorbelegen der DN-Metadaten falls vorhanden
        self._prefill_from_item()
        self._on_geom_change(self.geom_combo.currentText())
        self._update_use_label()

    def _safe_angle(self, val):
        try:
            f = float(val)
            if not math.isfinite(f): return 15.0
            return max(1.0, min(45.0, f))
        except Exception:
            return 15.0

    def _on_geom_change(self, txt):
        use_length = (txt == "Länge")
        self.length_spin.setEnabled(use_length)
        self.half_ang_spin.setEnabled(not use_length)

    # Upstream helpers
    def _on_up_dn_changed(self, txt):
        try: dn = int(txt)
        except: dn = None
        self.up_d1_cb.blockSignals(True); self.up_d1_cb.clear()
        if dn is not None:
            self.up_d1_cb.addItems([f"{x:.1f}" for x in d1_list_for_dn(dn)])
        self.up_d1_cb.blockSignals(False)
        self._on_up_d1_changed(self.up_d1_cb.currentText())

    def _on_up_d1_changed(self, txt):
        try: dn = int(self.up_dn_cb.currentText()); d1 = float(txt) if txt else None
        except: dn, d1 = None, None
        self.up_s_cb.blockSignals(True); self.up_s_cb.clear()
        if dn is not None and d1 is not None:
            self.up_s_cb.addItems([f"{s:.1f}" for s in s_list_for_dn_d1(dn, d1)] or [])
        self.up_s_cb.blockSignals(False)
        self._update_up_di()

    def _on_up_custom_s_toggled(self, checked):
        self.up_s_spin.setEnabled(checked)
        self.up_s_cb.setEnabled(not checked)
        self._update_up_di()

    def _on_up_insul_toggled(self, checked):
        self.up_insul_spin.setEnabled(checked)
        self._update_up_di()

    def _update_up_di(self):
        Di = self._calc_Di(is_up=True)
        self.up_di_lbl.setText(f"{Di:.6f}" if Di and Di > 0 else "-")
        self._update_use_label()

    # Downstream helpers
    def _on_down_dn_changed(self, txt):
        try: dn = int(txt)
        except: dn = None
        self.down_d1_cb.blockSignals(True); self.down_d1_cb.clear()
        if dn is not None:
            self.down_d1_cb.addItems([f"{x:.1f}" for x in d1_list_for_dn(dn)])
        self.down_d1_cb.blockSignals(False)
        self._on_down_d1_changed(self.down_d1_cb.currentText())

    def _on_down_d1_changed(self, txt):
        try: dn = int(self.down_dn_cb.currentText()); d1 = float(txt) if txt else None
        except: dn, d1 = None, None
        self.down_s_cb.blockSignals(True); self.down_s_cb.clear()
        if dn is not None and d1 is not None:
            self.down_s_cb.addItems([f"{s:.1f}" for s in s_list_for_dn_d1(dn, d1)] or [])
        self.down_s_cb.blockSignals(False)
        self._update_down_di()

    def _on_down_custom_s_toggled(self, checked):
        self.down_s_spin.setEnabled(checked)
        self.down_s_cb.setEnabled(not checked)
        self._update_down_di()

    def _on_down_insul_toggled(self, checked):
        self.down_insul_spin.setEnabled(checked)
        self._update_down_di()

    def _update_down_di(self):
        Di = self._calc_Di(is_up=False)
        self.down_di_lbl.setText(f"{Di:.6f}" if Di and Di > 0 else "-")
        self._update_use_label()

    def _calc_Di(self, is_up: bool) -> float | None:
        if is_up:
            try: dn = int(self.up_dn_cb.currentText())
            except: dn = None
            try: d1 = float(self.up_d1_cb.currentText())
            except: d1 = None
            if self.up_custom_s.isChecked():
                s = float(self.up_s_spin.value())
            else:
                try: s = float(self.up_s_cb.currentText())
                except: s = None
            insul = float(self.up_insul_spin.value()) if self.up_insul_chk.isChecked() else 0.0
        else:
            try: dn = int(self.down_dn_cb.currentText())
            except: dn = None
            try: d1 = float(self.down_d1_cb.currentText())
            except: d1 = None
            if self.down_custom_s.isChecked():
                s = float(self.down_s_spin.value())
            else:
                try: s = float(self.down_s_cb.currentText())
                except: s = None
            insul = float(self.down_insul_spin.value()) if self.down_insul_chk.isChecked() else 0.0
        return inner_diameter_m(dn, d1, (s if s is not None else 0.0) + insul)

    def _prefill_from_item(self):
        # Upstream
        if getattr(self.red, "up_dn", None) is not None:
            self.up_dn_cb.setCurrentText(str(self.red.up_dn))
        self._on_up_dn_changed(self.up_dn_cb.currentText())
        if getattr(self.red, "up_d1_mm", None) is not None:
            try:
                self.up_d1_cb.setCurrentText(f"{float(self.red.up_d1_mm):.1f}")
            except Exception:
                pass
        if getattr(self.red, "up_s_mm", None) is not None:
            try:
                self.up_s_cb.setCurrentText(f"{float(self.red.up_s_mm):.1f}")
            except Exception:
                pass
        if getattr(self.red, "up_insul_mm", 0.0):
            self.up_insul_chk.setChecked(True)
            self.up_insul_spin.setEnabled(True)
            self.up_insul_spin.setValue(float(self.red.up_insul_mm or 0.0))

        # Downstream
        if getattr(self.red, "down_dn", None) is not None:
            self.down_dn_cb.setCurrentText(str(self.red.down_dn))
        self._on_down_dn_changed(self.down_dn_cb.currentText())
        if getattr(self.red, "down_d1_mm", None) is not None:
            try:
                self.down_d1_cb.setCurrentText(f"{float(self.red.down_d1_mm):.1f}")
            except Exception:
                pass
        if getattr(self.red, "down_s_mm", None) is not None:
            try:
                self.down_s_cb.setCurrentText(f"{float(self.red.down_s_mm):.1f}")
            except Exception:
                pass
        if getattr(self.red, "down_insul_mm", 0.0):
            self.down_insul_chk.setChecked(True)
            self.down_insul_spin.setEnabled(True)
            self.down_insul_spin.setValue(float(self.red.down_insul_mm or 0.0))

        # DI-Anzeigen aktualisieren
        self._update_up_di()
        self._update_down_di()

    def _update_use_label(self):
        # Ermittlung über Scene-Portrollen: welcher Port ist Einlass?
        try:
            sc = self.red.scene()
            roles = sc.port_roles.get(self.red, {})
            inlet_ports = [pi for pi, r in roles.items() if r == 'inlet']
            inlet_port = inlet_ports[0] if inlet_ports else None
        except Exception:
            inlet_port = None

        d_in = self.red.d_in
        d_out = self.red.d_out
        # Falls DN-Eingaben im Dialog bereits sinnvoll gesetzt wurden, daraus d_in/d_out temporär ableiten
        up_Di = self._calc_Di(is_up=True)
        down_Di = self._calc_Di(is_up=False)
        if up_Di and up_Di > 0: d_in = up_Di
        if down_Di and down_Di > 0: d_out = down_Di

        # Interpretation: inlet_port=0 bedeutet linker Port = Einlass, 1 rechter Port = Einlass
        # d_in/d_out wie im Item: Port 0 -> d_in, Port 1 -> d_out
        # klein -> groß = Aufweitung, groß -> klein = Reduzierung
        use_txt = "-"
        if inlet_port is None:
            # fallback: vergleiche Itemwerte
            if d_in > d_out:
                use_txt = "Reduzierung"
            elif d_in < d_out:
                use_txt = "Aufweitung"
            else:
                use_txt = "Gleich (keine Änderung)"
        else:
            if inlet_port == 0:
                if d_in > d_out:
                    use_txt = "Reduzierung"
                elif d_in < d_out:
                    use_txt = "Aufweitung"
                else:
                    use_txt = "Gleich (keine Änderung)"
            else:
                # Einlass ist Port 1: d_out ist Einlass-D, d_in ist Auslass-D
                if d_out > d_in:
                    use_txt = "Reduzierung"
                elif d_out < d_in:
                    use_txt = "Aufweitung"
                else:
                    use_txt = "Gleich (keine Änderung)"
        self.use_label.setText(use_txt)

    def apply_changes(self):
        self.red.mode = self.mode_combo.currentText()
        try:
            self.red.K = float(self.k_edit.text())
        except Exception:
            pass

        up_Di = self._calc_Di(is_up=True)
        down_Di = self._calc_Di(is_up=False)
        if up_Di and up_Di > 0:
            self.red.d_in = up_Di
        if down_Di and down_Di > 0:
            self.red.d_out = down_Di

        # Winkel/Länge
        if self.geom_combo.currentText() == "Länge":
            try:
                L = float(self.length_spin.value())
                D_in = self.red.d_in
                D_out = self.red.d_out
                if L > 0 and D_in and D_out:
                    alpha = degrees(atan(abs(D_in - D_out) / (2.0 * L)))
                    self.red.half_angle_deg = self._safe_angle(alpha)
                else:
                    self.red.half_angle_deg = self._safe_angle(getattr(self.red, "half_angle_deg", 15.0))
            except Exception:
                self.red.half_angle_deg = self._safe_angle(getattr(self.red, "half_angle_deg", 15.0))
        else:
            self.red.half_angle_deg = self._safe_angle(self.half_ang_spin.value())

        # Metadaten persistieren (DN/d1/s/Isolierung)
        try:
            self.red.up_dn = int(self.up_dn_cb.currentText())
        except Exception:
            self.red.up_dn = None
        try:
            self.red.up_d1_mm = float(self.up_d1_cb.currentText())
        except Exception:
            self.red.up_d1_mm = None
        if self.up_custom_s.isChecked():
            self.red.up_s_mm = float(self.up_s_spin.value())
        else:
            try:
                self.red.up_s_mm = float(self.up_s_cb.currentText())
            except Exception:
                self.red.up_s_mm = None
        try:
            self.red.up_insul_mm = float(self.up_insul_spin.value()) if self.up_insul_chk.isChecked() else 0.0
        except Exception:
            self.red.up_insul_mm = 0.0

        try:
            self.red.down_dn = int(self.down_dn_cb.currentText())
        except Exception:
            self.red.down_dn = None
        try:
            self.red.down_d1_mm = float(self.down_d1_cb.currentText())
        except Exception:
            self.red.down_d1_mm = None
        if self.down_custom_s.isChecked():
            self.red.down_s_mm = float(self.down_s_spin.value())
        else:
            try:
                self.red.down_s_mm = float(self.down_s_cb.currentText())
            except Exception:
                self.red.down_s_mm = None
        try:
            self.red.down_insul_mm = float(self.down_insul_spin.value()) if self.down_insul_chk.isChecked() else 0.0
        except Exception:
            self.red.down_insul_mm = 0.0