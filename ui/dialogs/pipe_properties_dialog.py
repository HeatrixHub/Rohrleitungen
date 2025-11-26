# ui/dialogs/pipe_properties_dialog.py
from PyQt6.QtWidgets import QDialog, QFormLayout, QLineEdit, QPushButton, QHBoxLayout, QComboBox, QLabel, QCheckBox, QDoubleSpinBox
from logic.pipe_segment import PipeSegment
from logic.dn_table import dn_list, d1_list_for_dn, s_list_for_dn_d1, inner_diameter_m

class PipePropertiesDialog(QDialog):
    def __init__(self, pipe_segment: PipeSegment):
        super().__init__()
        self.pipe = pipe_segment
        self.setWindowTitle("Pipe Properties")

        # DN/d1/s-Combos
        self.dn_cb = QComboBox()
        self.d1_cb = QComboBox()
        self.s_cb = QComboBox()
        self.di_lbl = QLabel("-")

        # Benutzerdefinierte s und Innen-Isolierung (einheitlich zu anderen Dialogen)
        self.chk_custom_s = QCheckBox("Benutzerdefinierte s")
        self.s_custom = QDoubleSpinBox()
        self.s_custom.setRange(0.0, 50.0)
        self.s_custom.setDecimals(2)
        self.s_custom.setSingleStep(0.1)
        self.s_custom.setEnabled(False)

        self.chk_insul = QCheckBox("Isolierung innen")
        self.insul_spin = QDoubleSpinBox()
        self.insul_spin.setRange(0.0, 50.0)
        self.insul_spin.setDecimals(2)
        self.insul_spin.setSingleStep(0.1)
        self.insul_spin.setEnabled(False)

        # Weitere Felder
        self.length_edit = QLineEdit(str(getattr(self.pipe, "length", 1.0)))
        self.roughness_edit = QLineEdit(str(getattr(self.pipe, "roughness", 1e-4)))

        # Vorbelegung aus Segment-Metadaten falls vorhanden
        dn_meta = getattr(self.pipe, "dn", None)
        d1_meta = getattr(self.pipe, "d1_mm", None)
        s_meta = getattr(self.pipe, "s_mm", None)
        ins_meta = getattr(self.pipe, "insul_mm", 0.0)

        self.dn_cb.addItems([str(v) for v in dn_list()])
        if dn_meta in dn_list():
            self.dn_cb.setCurrentText(str(dn_meta))

        # Signale
        self.dn_cb.currentTextChanged.connect(self._on_dn_changed)
        self.d1_cb.currentTextChanged.connect(self._on_d1_changed)
        self.s_cb.currentTextChanged.connect(self._update_di)
        self.chk_custom_s.toggled.connect(self._on_custom_s_toggled)
        self.s_custom.valueChanged.connect(self._update_di)
        self.chk_insul.toggled.connect(self._on_insul_toggled)
        self.insul_spin.valueChanged.connect(self._update_di)

        # Layout
        lay = QFormLayout(self)
        lay.addRow("DN", self.dn_cb)
        lay.addRow("Außendurchm. d1 [mm]", self.d1_cb)
        lay.addRow("Wandstärke s [mm]", self.s_cb)
        lay.addRow(self.chk_custom_s, self.s_custom)
        lay.addRow(self.chk_insul, self.insul_spin)
        lay.addRow("Innen-Ø Di [m]", self.di_lbl)
        lay.addRow("Length [m]", self.length_edit)
        lay.addRow("Roughness ε [m]", self.roughness_edit)

        btn_ok = QPushButton("OK")
        btn_cancel = QPushButton("Cancel")
        btn_ok.clicked.connect(self.accept)
        btn_cancel.clicked.connect(self.reject)
        h = QHBoxLayout()
        h.addWidget(btn_ok)
        h.addWidget(btn_cancel)
        lay.addRow(h)

        # Initiale Listen und Anzeige füllen
        self._on_dn_changed(self.dn_cb.currentText())
        if dn_meta and d1_meta is not None:
            try:
                self.d1_cb.setCurrentText(f"{float(d1_meta):.1f}")
                self._on_d1_changed(self.d1_cb.currentText())
            except Exception:
                pass
        if dn_meta and d1_meta is not None and s_meta is not None:
            try:
                self.s_cb.setCurrentText(f"{float(s_meta):.1f}")
            except Exception:
                pass
        if ins_meta and float(ins_meta) > 0:
            self.chk_insul.setChecked(True)
            try:
                self.insul_spin.setValue(float(ins_meta))
            except Exception:
                pass
        self._update_di()

    def _on_dn_changed(self, txt: str):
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

    def _on_d1_changed(self, txt: str):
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
        self._update_di()

    def _on_custom_s_toggled(self, checked: bool):
        self.s_custom.setEnabled(checked)
        self.s_cb.setEnabled(not checked)
        self._update_di()

    def _on_insul_toggled(self, checked: bool):
        self.insul_spin.setEnabled(checked)
        self._update_di()

    def _current_dn_d1_s_insul(self):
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
        return dn, d1, s, insul

    def _update_di(self):
        dn, d1, s, insul = self._current_dn_d1_s_insul()
        Di = inner_diameter_m(dn, d1, (s if s is not None else 0.0) + insul) if (dn is not None and d1 is not None) else None
        self.di_lbl.setText(f"{Di:.6f}" if Di is not None else "-")

    def apply_changes(self):
        # DN-Metadaten und Innendurchmesser setzen
        dn, d1, s, insul = self._current_dn_d1_s_insul()
        if dn is not None:
            self.pipe.dn = dn
        if d1 is not None:
            self.pipe.d1_mm = d1
        if s is not None:
            self.pipe.s_mm = s
        # Isolierung innen
        self.pipe.insul_mm = insul

        # Durchmesser aus DN/S/Isol berechnen und übernehmen
        Di = inner_diameter_m(dn, d1, (s if s is not None else 0.0) + insul) if (dn is not None and d1 is not None) else None
        if Di is not None:
            self.pipe.diameter = Di

        # Weitere Parameter
        try:
            self.pipe.length = float(self.length_edit.text())
        except Exception:
            pass
        try:
            self.pipe.roughness = float(self.roughness_edit.text())
        except Exception:
            pass