#  ui/dialogs/heater_properties_dialog.py

from PyQt6.QtWidgets import QDialog, QFormLayout, QDoubleSpinBox, QComboBox, QLabel, QPushButton, QHBoxLayout, QCheckBox
from logic.dn_table import dn_list, d1_list_for_dn, s_list_for_dn_d1, inner_diameter_m

class HeaterPropertiesDialog(QDialog):
    def __init__(self, heater_item):
        super().__init__()
        self.setWindowTitle("Heizer Eigenschaften")
        self.it = heater_item

        # Temperatur
        self.T_value = QDoubleSpinBox(); self.T_value.setRange(-273.15, 2000.0); self.T_value.setDecimals(2)
        self.T_unit = QComboBox(); self.T_unit.addItems(["°C","K"])
        # Vorbelegung: T_out_K -> °C
        self.T_value.setValue(self.it.T_out_K - 273.15); self.T_unit.setCurrentText("°C")

        # Druckverlustmodus
        self.dp_mode = QComboBox(); self.dp_mode.addItems(["fixed","K"]); self.dp_mode.setCurrentText(self.it.dp_mode)
        self.dp_fixed = QDoubleSpinBox(); self.dp_fixed.setRange(0.0, 1e7); self.dp_fixed.setDecimals(2); self.dp_fixed.setValue(self.it.dp_fixed_Pa)
        self.K_spin = QDoubleSpinBox(); self.K_spin.setRange(0.0, 1e3); self.K_spin.setDecimals(3); self.K_spin.setValue(self.it.K)

        # DN/d1/s/Isol und Durchmesser
        self.dn_cb = QComboBox(); self.dn_cb.addItems([str(v) for v in dn_list()])
        self.d1_cb = QComboBox(); self.s_cb = QComboBox()
        self.chk_custom_s = QCheckBox("Benutzerdefinierte s")
        self.s_custom = QDoubleSpinBox(); self.s_custom.setRange(0.0, 50.0); self.s_custom.setDecimals(2); self.s_custom.setEnabled(False)
        self.chk_insul = QCheckBox("Isolierung innen")
        self.insul_spin = QDoubleSpinBox(); self.insul_spin.setRange(0.0, 50.0); self.insul_spin.setDecimals(2); self.insul_spin.setEnabled(False)
        self.di_lbl = QLabel("-")
        self.D_spin = QDoubleSpinBox(); self.D_spin.setRange(0.0, 10.0); self.D_spin.setDecimals(6); self.D_spin.setValue(self.it.diameter)

        # Port-Offsets
        self.left_frac = QDoubleSpinBox(); self.left_frac.setRange(-1.0, 1.0); self.left_frac.setDecimals(3); self.left_frac.setValue(self.it.left_y_frac)
        self.right_frac = QDoubleSpinBox(); self.right_frac.setRange(-1.0, 1.0); self.right_frac.setDecimals(3); self.right_frac.setValue(self.it.right_y_frac)

        # Verkabelung DN/d1/s
        self.dn_cb.currentTextChanged.connect(self._on_dn_changed)
        self.d1_cb.currentTextChanged.connect(self._on_d1_changed)
        self.s_cb.currentTextChanged.connect(self._update_di)
        self.chk_custom_s.toggled.connect(self._on_custom_s_toggled)
        self.s_custom.valueChanged.connect(self._update_di)
        self.chk_insul.toggled.connect(self._on_insul_toggled)
        self.insul_spin.valueChanged.connect(self._update_di)

        lay = QFormLayout(self)
        lay.addRow("Austrittstemperatur", self._row(self.T_value, self.T_unit))
        lay.addRow("Druckverlustmodus", self.dp_mode)
        lay.addRow("Δp fest [Pa]", self.dp_fixed)
        lay.addRow("K-Wert (bei Modus 'K')", self.K_spin)
        lay.addRow("DN", self.dn_cb)
        lay.addRow("Außendurchm. d1 [mm]", self.d1_cb)
        lay.addRow("Wandstärke s [mm]", self.s_cb)
        lay.addRow(self.chk_custom_s, self.s_custom)
        lay.addRow(self.chk_insul, self.insul_spin)
        lay.addRow("Innen-Ø Di [m]", self.di_lbl)
        lay.addRow("Durchmesser D [m]", self.D_spin)
        lay.addRow("Port-Offset links (−1..+1)", self.left_frac)
        lay.addRow("Port-Offset rechts (−1..+1)", self.right_frac)

        btn_ok = QPushButton("OK"); btn_cancel = QPushButton("Abbrechen")
        h = QHBoxLayout(); h.addWidget(btn_ok); h.addWidget(btn_cancel)
        lay.addRow(h)
        btn_ok.clicked.connect(self.accept); btn_cancel.clicked.connect(self.reject)

        # initiale Listen
        self._on_dn_changed(self.dn_cb.currentText())
        self._update_di()

        # dp Felder sichtbar
        self._toggle_dp_fields(self.dp_mode.currentText())
        self.dp_mode.currentTextChanged.connect(self._toggle_dp_fields)

    def _row(self, w1, w2):
        from PyQt6.QtWidgets import QWidget, QHBoxLayout
        h = QHBoxLayout(); h.addWidget(w1); h.addWidget(w2); h.addStretch(1)
        wrap = QWidget(); wrap.setLayout(h); return wrap

    def _toggle_dp_fields(self, mode):
        self.dp_fixed.setEnabled(mode == "fixed")
        self.K_spin.setEnabled(mode == "K")

    def _on_dn_changed(self, txt):
        try: dn = int(txt)
        except: dn = None
        self.d1_cb.blockSignals(True); self.d1_cb.clear()
        if dn is not None:
            self.d1_cb.addItems([f"{x:.1f}" for x in d1_list_for_dn(dn)])
        self.d1_cb.blockSignals(False)
        self._on_d1_changed(self.d1_cb.currentText())

    def _on_d1_changed(self, txt):
        try: dn = int(self.dn_cb.currentText()); d1 = float(txt) if txt else None
        except: dn, d1 = None, None
        self.s_cb.blockSignals(True); self.s_cb.clear()
        if dn is not None and d1 is not None:
            self.s_cb.addItems([f"{s:.1f}" for s in s_list_for_dn_d1(dn, d1)] or [])
        self.s_cb.blockSignals(False)
        self._update_di()

    def _on_custom_s_toggled(self, checked): self.s_custom.setEnabled(checked); self.s_cb.setEnabled(not checked); self._update_di()
    def _on_insul_toggled(self, checked): self.insul_spin.setEnabled(checked); self._update_di()

    def _update_di(self):
        Di = self._calc_Di()
        self.di_lbl.setText(f"{Di:.6f}" if Di else "-")
        if Di and Di > 0:
            self.D_spin.setValue(Di)

    def _calc_Di(self):
        try: dn = int(self.dn_cb.currentText())
        except: dn = None
        try: d1 = float(self.d1_cb.currentText())
        except: d1 = None
        if self.chk_custom_s.isChecked():
            s = float(self.s_custom.value())
        else:
            try: s = float(self.s_cb.currentText())
            except: s = None
        insul = float(self.insul_spin.value()) if self.chk_insul.isChecked() else 0.0
        return inner_diameter_m(dn, d1, (s if s is not None else 0.0) + insul)

    def apply_changes(self):
        # Temperatur
        T = float(self.T_value.value())
        self.it.T_out_K = T + 273.15 if self.T_unit.currentText() == "°C" else T
        # Druckverlust
        self.it.dp_mode = self.dp_mode.currentText()
        self.it.dp_fixed_Pa = float(self.dp_fixed.value())
        self.it.K = float(self.K_spin.value())
        # Durchmesser
        self.it.diameter = float(self.D_spin.value())
        # Offsets
        self.it.set_port_offsets(left_y_frac=float(self.left_frac.value()),
                                 right_y_frac=float(self.right_frac.value()))