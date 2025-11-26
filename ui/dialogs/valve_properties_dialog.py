# ui/dialogs/valve_properties_dialog.py

from PyQt6.QtWidgets import QDialog, QFormLayout, QLineEdit, QPushButton, QHBoxLayout, QComboBox, QLabel, QCheckBox, QDoubleSpinBox
from logic.dn_table import dn_list, d1_list_for_dn, s_list_for_dn_d1, inner_diameter_m

class ValvePropertiesDialog(QDialog):
    def __init__(self, valve_item):
        super().__init__()
        self.setWindowTitle("Klappe Eigenschaften")
        self.valve = valve_item

        # DN/d1/s/Isolierung
        self.dn_cb = QComboBox(); self.dn_cb.addItems([str(v) for v in dn_list()])
        self.d1_cb = QComboBox()
        self.s_cb = QComboBox()
        self.chk_custom_s = QCheckBox("Benutzerdefinierte s")
        self.s_custom = QDoubleSpinBox(); self.s_custom.setRange(0.0,50.0); self.s_custom.setDecimals(2); self.s_custom.setSingleStep(0.1); self.s_custom.setEnabled(False)
        self.chk_insul = QCheckBox("Isolierung innen")
        self.insul_spin = QDoubleSpinBox(); self.insul_spin.setRange(0.0,50.0); self.insul_spin.setDecimals(2); self.insul_spin.setSingleStep(0.1); self.insul_spin.setEnabled(False)
        self.di_lbl = QLabel("-")

        # Verlustmodus
        self.loss_mode = QComboBox(); self.loss_mode.addItems(["K", "Öffnungswinkel"])
        self.loss_mode.setCurrentText("K" if getattr(self.valve, "loss_mode", "K") == "K" else "Öffnungswinkel")

        # Öffnungswinkel und geschlossen
        self.closed_chk = QCheckBox("Ventil geschlossen")
        self.closed_chk.setChecked(not getattr(self.valve, "is_open", True))
        self.opening_spin = QDoubleSpinBox(); self.opening_spin.setRange(0.0, 90.0); self.opening_spin.setDecimals(1); self.opening_spin.setSingleStep(1.0)
        self.opening_spin.setValue(float(getattr(self.valve, "opening_deg", 90.0)))

        # K-Wert und Durchmesser
        self.k_edit = QLineEdit("" if self.loss_mode.currentText() == "Öffnungswinkel" else str(getattr(self.valve, "K", 2.0)))
        self.d_edit = QDoubleSpinBox(); self.d_edit.setDecimals(6); self.d_edit.setRange(0.0, 100.0); self.d_edit.setSingleStep(0.0001)
        self.d_edit.setValue(float(getattr(self.valve, "diameter", 0.1)))

        # Signale DN/s
        self.dn_cb.currentTextChanged.connect(self._on_dn_changed)
        self.d1_cb.currentTextChanged.connect(self._on_d1_changed)
        self.s_cb.currentTextChanged.connect(self._update_di_display)
        self.chk_custom_s.toggled.connect(self._on_custom_s_toggled)
        self.s_custom.valueChanged.connect(self._update_di_display)
        self.chk_insul.toggled.connect(self._on_insul_toggled)
        self.insul_spin.valueChanged.connect(self._update_di_display)

        lay = QFormLayout(self)
        lay.addRow("DN", self.dn_cb)
        lay.addRow("Außendurchm. d1 [mm]", self.d1_cb)
        lay.addRow("Wandstärke s [mm]", self.s_cb)
        lay.addRow(self.chk_custom_s, self.s_custom)
        lay.addRow(self.chk_insul, self.insul_spin)
        lay.addRow("Innen-Ø Di [m]", self.di_lbl)
        lay.addRow("Verlustmodus", self.loss_mode)
        lay.addRow("Ventil geschlossen", self.closed_chk)
        lay.addRow("Öffnungswinkel [°]", self.opening_spin)
        lay.addRow("K‑Wert (Modus 'K')", self.k_edit)
        lay.addRow("Durchmesser D [m]", self.d_edit)

        btn_ok = QPushButton("OK"); btn_cancel = QPushButton("Abbrechen")
        btn_ok.clicked.connect(self.accept); btn_cancel.clicked.connect(self.reject)
        h = QHBoxLayout(); h.addWidget(btn_ok); h.addWidget(btn_cancel); lay.addRow(h)

        # Initial DN/s-Listen
        self._on_dn_changed(self.dn_cb.currentText())
        self._update_di_display()

    def _on_dn_changed(self, txt):
        try: dn = int(txt)
        except: dn = None
        self.d1_cb.blockSignals(True); self.d1_cb.clear()
        if dn is not None:
            self.d1_cb.addItems([f"{x:.1f}" for x in d1_list_for_dn(dn)])
        self.d1_cb.blockSignals(False)
        self._on_d1_changed(self.d1_cb.currentText())

    def _on_d1_changed(self, txt):
        self._update_di_display()

    def _on_custom_s_toggled(self, checked): self.s_custom.setEnabled(checked); self.s_cb.setEnabled(not checked); self._update_di_display()
    def _on_insul_toggled(self, checked): self.insul_spin.setEnabled(checked); self._update_di_display()

    def _current_Di(self):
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

    def _update_di_display(self):
        Di = self._current_Di()
        self.di_lbl.setText(f"{Di:.6f}" if Di and Di > 0 else "-")
        if Di and Di > 0:
            self.d_edit.setValue(Di)

    def apply_changes(self):
        # DN/S/Isol + Durchmesser
        try: self.valve.dn = int(self.dn_cb.currentText())
        except: pass
        try: self.valve.d1_mm = float(self.d1_cb.currentText())
        except: pass
        if self.chk_custom_s.isChecked():
            self.valve.s_mm = float(self.s_custom.value())
        else:
            try:
                self.valve.s_mm = float(self.s_cb.currentText())
            except:
                pass
        self.valve.insul_mm = float(self.insul_spin.value()) if self.chk_insul.isChecked() else 0.0
        Di = self._current_Di()
        if Di and Di > 0:
            self.valve.diameter = Di
        else:
            self.valve.diameter = float(self.d_edit.value())

        # Verlustmodus + Öffnungszustand
        self.valve.loss_mode = "K" if self.loss_mode.currentText() == "K" else "opening"
        self.valve.is_open = not self.closed_chk.isChecked()

        if not self.valve.is_open:
            self.valve.opening_deg = 0.0
        else:
            if self.valve.loss_mode == "opening":
                self.valve.opening_deg = float(self.opening_spin.value())
                self.valve.K = None
            else:
                try:
                    self.valve.K = float(self.k_edit.text())
                except:
                    self.valve.K = 2.0
                self.valve.opening_deg = float(self.opening_spin.value())