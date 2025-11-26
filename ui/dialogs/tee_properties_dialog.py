# ui/dialogs/tee_properties_dialog.py

from PyQt6.QtWidgets import QDialog, QFormLayout, QLineEdit, QPushButton, QHBoxLayout, QComboBox, QLabel, QCheckBox, QDoubleSpinBox
from logic.dn_table import dn_list, d1_list_for_dn, s_list_for_dn_d1, inner_diameter_m

class TeePropertiesDialog(QDialog):
    def __init__(self, tee_item):
        super().__init__()
        self.setWindowTitle("T‑Stück Eigenschaften")
        self.tee = tee_item

        # DN/d1/s/Isol
        self.dn_cb = QComboBox(); self.dn_cb.addItems([str(v) for v in dn_list()])
        self.d1_cb = QComboBox()
        self.s_cb = QComboBox()
        self.chk_custom_s = QCheckBox("Benutzerdefinierte s")
        self.s_custom = QDoubleSpinBox(); self.s_custom.setRange(0.0, 50.0); self.s_custom.setDecimals(2); self.s_custom.setSingleStep(0.1); self.s_custom.setEnabled(False)
        self.chk_insul = QCheckBox("Isolierung innen")
        self.insul_spin = QDoubleSpinBox(); self.insul_spin.setRange(0.0, 50.0); self.insul_spin.setDecimals(2); self.insul_spin.setSingleStep(0.1); self.insul_spin.setEnabled(False)
        self.di_lbl = QLabel("-")

        # Modus/K
        self.mode_combo = QComboBox(); self.mode_combo.addItems(["through", "branch"]); self.mode_combo.setCurrentText(getattr(self.tee, "mode", "through"))
        self.k_through_edit = QLineEdit(str(getattr(self.tee, "K_through", 0.6)))
        self.k_branch_edit = QLineEdit(str(getattr(self.tee, "K_branch", 1.8)))

        # Haupt-/Abzweig‑D
        self.d_main_edit = QDoubleSpinBox(); self.d_main_edit.setDecimals(6); self.d_main_edit.setRange(0.0, 100.0); self.d_main_edit.setSingleStep(0.0001)
        self.d_main_edit.setValue(float(getattr(self.tee, "d_main", 0.1)))
        self.d_branch_edit = QDoubleSpinBox(); self.d_branch_edit.setDecimals(6); self.d_branch_edit.setRange(0.0, 100.0); self.d_branch_edit.setSingleStep(0.0001)
        self.d_branch_edit.setValue(float(getattr(self.tee, "d_branch", 0.1)))

        # Bevorzugter Ausgang
        self.pref_out_combo = QComboBox()
        self.pref_out_combo.addItems(["Keine Vorgabe", "Port 0 (links)", "Port 1 (rechts)", "Port 2 (branch)"])
        cur_p = getattr(self.tee, "preferred_out_port", None)
        if cur_p is None:
            self.pref_out_combo.setCurrentIndex(0)
        elif cur_p == 0:
            self.pref_out_combo.setCurrentIndex(1)
        elif cur_p == 1:
            self.pref_out_combo.setCurrentIndex(2)
        else:
            self.pref_out_combo.setCurrentIndex(3)

        # Vorbelegung DN/s
        dn_meta = getattr(self.tee, "dn", None)
        d1_meta = getattr(self.tee, "d1_mm", None)
        s_meta = getattr(self.tee, "s_mm", None)
        ins_meta = getattr(self.tee, "insul_mm", 0.0)
        if dn_meta in dn_list():
            self.dn_cb.setCurrentText(str(dn_meta))

        # Signale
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
        lay.addRow("Modus", self.mode_combo)
        lay.addRow("K (through)", self.k_through_edit)
        lay.addRow("K (branch)", self.k_branch_edit)
        lay.addRow("Haupt-D [m]", self.d_main_edit)
        lay.addRow("Abzweig-D [m]", self.d_branch_edit)
        lay.addRow("Bevorzugter Ausgang", self.pref_out_combo)

        btn_ok = QPushButton("OK"); btn_cancel = QPushButton("Abbrechen")
        btn_ok.clicked.connect(self.accept); btn_cancel.clicked.connect(self.reject)
        h = QHBoxLayout(); h.addWidget(btn_ok); h.addWidget(btn_cancel); lay.addRow(h)

        # initiale Listen/Anzeige
        self._on_dn_changed(self.dn_cb.currentText())
        if d1_meta is not None:
            try:
                self.d1_cb.setCurrentText(f"{float(d1_meta):.1f}")
            except Exception:
                pass
        if s_meta is not None:
            try:
                self.s_cb.setCurrentText(f"{float(s_meta):.1f}")
            except Exception:
                pass
        if ins_meta:
            self.chk_insul.setChecked(True)
            try:
                self.insul_spin.setValue(float(ins_meta))
            except Exception:
                pass
        self._update_di_display()

    def _on_dn_changed(self, txt):
        try:
            dn = int(txt)
        except Exception:
            dn = None
        self.d1_cb.blockSignals(True)
        self.d1_cb.clear()
        if dn is not None:
            self.d1_cb.addItems([f"{x:.1f}" for x in d1_list_for_dn(dn)])
        self.d1_cb.blockSignals(False)
        self._on_d1_changed(self.d1_cb.currentText())

    def _on_d1_changed(self, txt):
        try:
            dn = int(self.dn_cb.currentText())
            d1 = float(txt) if txt else None
        except Exception:
            dn, d1 = None, None
        self.s_cb.blockSignals(True)
        self.s_cb.clear()
        if dn is not None and d1 is not None:
            self.s_cb.addItems([f"{s:.1f}" for s in s_list_for_dn_d1(dn, d1)] or [])
        self.s_cb.blockSignals(False)
        self._update_di_display()

    def _on_custom_s_toggled(self, checked):
        self.s_custom.setEnabled(checked)
        self.s_cb.setEnabled(not checked)
        self._update_di_display()

    def _on_insul_toggled(self, checked):
        self.insul_spin.setEnabled(checked)
        self._update_di_display()

    def _current_Di(self):
        try:
            dn = int(self.dn_cb.currentText())
        except Exception:
            dn = None
        try:
            d1 = float(self.d1_cb.currentText())
        except Exception:
            d1 = None
        if self.chk_custom_s.isChecked():
            s = float(self.s_custom.value())
        else:
            try:
                s = float(self.s_cb.currentText())
            except Exception:
                s = None
        insul = float(self.insul_spin.value()) if self.chk_insul.isChecked() else 0.0
        return inner_diameter_m(dn, d1, (s if s is not None else 0.0) + insul)

    def _update_di_display(self):
        Di = self._current_Di()
        self.di_lbl.setText(f"{Di:.6f}" if Di and Di > 0 else "-")
        if Di and Di > 0:
            self.d_main_edit.setValue(Di)
            self.d_branch_edit.setValue(Di)

    def apply_changes(self):
        # DN/D1/S/Isol-Metadaten übernehmen
        try:
            self.tee.dn = int(self.dn_cb.currentText())
        except Exception:
            pass
        try:
            self.tee.d1_mm = float(self.d1_cb.currentText())
        except Exception:
            pass
        if self.chk_custom_s.isChecked():
            self.tee.s_mm = float(self.s_custom.value())
        else:
            try:
                self.tee.s_mm = float(self.s_cb.currentText())
            except Exception:
                pass
        self.tee.insul_mm = float(self.insul_spin.value()) if self.chk_insul.isChecked() else 0.0

        Di = self._current_Di()
        if Di and Di > 0:
            self.tee.d_main = Di
            self.tee.d_branch = Di
        else:
            self.tee.d_main = float(self.d_main_edit.value())
            self.tee.d_branch = float(self.d_branch_edit.value())

        # Modus / K-Werte
        self.tee.mode = self.mode_combo.currentText()
        try:
            self.tee.K_through = float(self.k_through_edit.text())
        except Exception:
            pass
        try:
            self.tee.K_branch = float(self.k_branch_edit.text())
        except Exception:
            pass

        # Bevorzugter Ausgang setzen
        idx = self.pref_out_combo.currentIndex()
        if idx == 0:
            self.tee.preferred_out_port = None
        elif idx == 1:
            self.tee.preferred_out_port = 0
        elif idx == 2:
            self.tee.preferred_out_port = 1
        else:
            self.tee.preferred_out_port = 2