# ui/dialogs/elbow_properties_dialog.py

from PyQt6.QtWidgets import QDialog, QFormLayout, QLineEdit, QPushButton, QHBoxLayout, QComboBox, QLabel, QCheckBox, QDoubleSpinBox
from logic.dn_table import dn_list, d1_list_for_dn, s_list_for_dn_d1, inner_diameter_m

class ElbowPropertiesDialog(QDialog):
    def __init__(self, elbow_item):
        super().__init__()
        self.setWindowTitle("90°-Bogen Eigenschaften")
        self.elbow = elbow_item

        # Methode: K oder Leq
        self.method_combo = QComboBox()
        self.method_combo.addItems(["K", "Leq"])
        self.method_combo.setCurrentText(getattr(self.elbow, "loss_method", "K"))
        self.method_combo.currentTextChanged.connect(self._on_method_change)

        # DN/d1/s/Isolierung
        self.dn_cb = QComboBox()
        self.d1_cb = QComboBox()
        self.s_cb = QComboBox()
        self.chk_custom_s = QCheckBox("Benutzerdefinierte s")
        self.s_custom = QDoubleSpinBox(); self.s_custom.setRange(0.0, 50.0); self.s_custom.setDecimals(2); self.s_custom.setSingleStep(0.1); self.s_custom.setEnabled(False)
        self.chk_insul = QCheckBox("Isolierung innen")
        self.insul_spin = QDoubleSpinBox(); self.insul_spin.setRange(0.0, 50.0); self.insul_spin.setDecimals(2); self.insul_spin.setSingleStep(0.1); self.insul_spin.setEnabled(False)
        self.di_lbl = QLabel("-")

        # Geometrie/Parameter
        self.d_edit = QDoubleSpinBox(); self.d_edit.setDecimals(6); self.d_edit.setRange(0.0, 100.0); self.d_edit.setSingleStep(0.0001)
        self.d_edit.setValue(float(getattr(self.elbow, "diameter", 0.1)))
        self.r_edit = QLineEdit(str(getattr(self.elbow, "radius", 0.15)))
        self.theta_edit = QLineEdit(str(getattr(self.elbow, "theta_deg", 90.0)))
        self.rough_edit = QLineEdit(str(getattr(self.elbow, "roughness", 1e-4)))
        self.k_edit = QLineEdit(str(getattr(self.elbow, "K", 0.9)))

        # DN initialisieren
        self.dn_cb.addItems([str(v) for v in dn_list()])
        dn_meta = getattr(self.elbow, "dn", None)
        d1_meta = getattr(self.elbow, "d1_mm", None)
        s_meta = getattr(self.elbow, "s_mm", None)
        ins_meta = getattr(self.elbow, "insul_mm", 0.0)
        if dn_meta in dn_list():
            self.dn_cb.setCurrentText(str(dn_meta))

        # Signale
        self.dn_cb.currentTextChanged.connect(self._on_dn_changed)
        self.d1_cb.currentTextChanged.connect(self._on_d1_changed)
        self.s_cb.currentTextChanged.connect(self._on_s_changed)
        self.chk_custom_s.toggled.connect(self._on_custom_s_toggled)
        self.s_custom.valueChanged.connect(self._update_di_display)
        self.chk_insul.toggled.connect(self._on_insul_toggled)
        self.insul_spin.valueChanged.connect(self._update_di_display)

        # Layout
        lay = QFormLayout(self)
        lay.addRow("Berechnungsmethode", self.method_combo)
        lay.addRow("Innen-Durchmesser D [m]", self.d_edit)
        lay.addRow("DN", self.dn_cb)
        lay.addRow("Außendurchm. d1 [mm]", self.d1_cb)
        lay.addRow("Wandstärke s [mm]", self.s_cb)
        lay.addRow(self.chk_custom_s, self.s_custom)
        lay.addRow(self.chk_insul, self.insul_spin)
        lay.addRow("Innen-Ø Di [m]", self.di_lbl)
        lay.addRow("Krümmungsradius R [m]", self.r_edit)
        lay.addRow("Winkel w [°]", self.theta_edit)
        lay.addRow("Rauheit ε [m]", self.rough_edit)
        lay.addRow("K-Wert (nur Methode 'K')", self.k_edit)

        btn_ok = QPushButton("OK"); btn_cancel = QPushButton("Abbrechen")
        btn_ok.clicked.connect(self.accept); btn_cancel.clicked.connect(self.reject)
        h = QHBoxLayout(); h.addWidget(btn_ok); h.addWidget(btn_cancel); lay.addRow(h)

        # initial füllen
        self._on_dn_changed(self.dn_cb.currentText())
        if d1_meta: self.d1_cb.setCurrentText(f"{float(d1_meta):.1f}")
        if s_meta is not None:
            self.s_cb.setCurrentText(f"{float(s_meta):.1f}")
        if ins_meta:
            self.chk_insul.setChecked(True); self.insul_spin.setValue(float(ins_meta))
        self._update_di_display()
        self._on_method_change(self.method_combo.currentText())

    def _on_method_change(self, method):
        self.k_edit.setEnabled(method == "K")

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
        self._update_di_display()

    def _on_s_changed(self, _): self._update_di_display()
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
        # Methode
        self.elbow.loss_method = self.method_combo.currentText()
        # DN/D1/S/Isolierung
        try: self.elbow.dn = int(self.dn_cb.currentText())
        except: pass
        try: self.elbow.d1_mm = float(self.d1_cb.currentText())
        except: pass
        if self.chk_custom_s.isChecked():
            self.elbow.s_mm = float(self.s_custom.value())
        else:
            try: self.elbow.s_mm = float(self.s_cb.currentText())
            except: pass
        self.elbow.insul_mm = float(self.insul_spin.value()) if self.chk_insul.isChecked() else 0.0
        # Durchmesser aus DN/S/Isolierung
        Di = self._current_Di()
        if Di and Di > 0:
            self.elbow.diameter = Di
        # Geometrie
        self.elbow.radius = float(self.r_edit.text())
        self.elbow.theta_deg = float(self.theta_edit.text())
        self.elbow.roughness = float(self.rough_edit.text())
        if self.method_combo.currentText() == "K":
            self.elbow.K = float(self.k_edit.text())