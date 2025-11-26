# ui/dialogs/storage_properties_dialog.py

from PyQt6.QtWidgets import (
    QDialog, QFormLayout, QDoubleSpinBox, QComboBox, QLabel,
    QPushButton, QHBoxLayout, QCheckBox, QWidget, QHBoxLayout as QHLayout
)
from logic.dn_table import dn_list, d1_list_for_dn, s_list_for_dn_d1, inner_diameter_m

class StoragePropertiesDialog(QDialog):
    def __init__(self, storage_item):
        super().__init__()
        self.setWindowTitle("Speicher Eigenschaften")
        self.it = storage_item

        # Austrittstemperatur
        self.T_value = QDoubleSpinBox()
        self.T_value.setRange(-273.15, 2000.0)
        self.T_value.setDecimals(2)
        self.T_unit = QComboBox()
        self.T_unit.addItems(["°C", "K"])
        # Vorbelegung aus Item (intern K)
        try:
            self.T_value.setValue(float(self.it.T_out_K) - 273.15)
        except Exception:
            self.T_value.setValue(20.0)
        self.T_unit.setCurrentText("°C")

        # Druckverlustmodus
        self.dp_mode = QComboBox()
        self.dp_mode.addItems(["fixed", "K"])
        self.dp_mode.setCurrentText(getattr(self.it, "dp_mode", "fixed"))

        self.dp_fixed = QDoubleSpinBox()
        self.dp_fixed.setRange(0.0, 1e7)
        self.dp_fixed.setDecimals(2)
        self.dp_fixed.setSingleStep(1.0)
        self.dp_fixed.setValue(float(getattr(self.it, "dp_fixed_Pa", 0.0)))

        self.K_spin = QDoubleSpinBox()
        self.K_spin.setRange(0.0, 1000.0)
        self.K_spin.setDecimals(3)
        self.K_spin.setSingleStep(0.1)
        self.K_spin.setValue(float(getattr(self.it, "K", 1.0)))

        # DN/d1/s/Isolierung und Durchmesser
        self.dn_cb = QComboBox()
        self.dn_cb.addItems([str(v) for v in dn_list()])
        self.d1_cb = QComboBox()
        self.s_cb = QComboBox()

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

        self.di_lbl = QLabel("-")

        self.D_spin = QDoubleSpinBox()
        self.D_spin.setRange(0.0, 10.0)
        self.D_spin.setDecimals(6)
        self.D_spin.setSingleStep(0.0001)
        self.D_spin.setValue(float(getattr(self.it, "diameter", 0.1)))

        # Port-Offsets entlang der vertikalen Kanten
        self.left_frac = QDoubleSpinBox()
        self.left_frac.setRange(-1.0, 1.0)
        self.left_frac.setDecimals(3)
        self.left_frac.setSingleStep(0.05)
        self.left_frac.setValue(float(getattr(self.it, "left_y_frac", 0.75)))

        self.right_frac = QDoubleSpinBox()
        self.right_frac.setRange(-1.0, 1.0)
        self.right_frac.setDecimals(3)
        self.right_frac.setSingleStep(0.05)
        self.right_frac.setValue(float(getattr(self.it, "right_y_frac", 0.75)))

        # Signale DN/d1/s
        self.dn_cb.currentTextChanged.connect(self._on_dn_changed)
        self.d1_cb.currentTextChanged.connect(self._on_d1_changed)
        self.s_cb.currentTextChanged.connect(self._update_di)
        self.chk_custom_s.toggled.connect(self._on_custom_s_toggled)
        self.s_custom.valueChanged.connect(self._update_di)
        self.chk_insul.toggled.connect(self._on_insul_toggled)
        self.insul_spin.valueChanged.connect(self._update_di)

        # Layout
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

        btn_ok = QPushButton("OK")
        btn_cancel = QPushButton("Abbrechen")
        h = QHLayout()
        h.addWidget(btn_ok)
        h.addWidget(btn_cancel)
        row = QWidget()
        row.setLayout(h)
        lay.addRow(row)

        btn_ok.clicked.connect(self.accept)
        btn_cancel.clicked.connect(self.reject)

        # Initiale Listen füllen (aus evtl. vorhandenen Metadaten dn/d1/s)
        try:
            dn_meta = getattr(self.it, "dn", None)
            if dn_meta is not None:
                self.dn_cb.setCurrentText(str(dn_meta))
        except Exception:
            pass
        self._on_dn_changed(self.dn_cb.currentText())

        try:
            d1_meta = getattr(self.it, "d1_mm", None)
            if d1_meta is not None:
                self.d1_cb.setCurrentText(f"{float(d1_meta):.1f}")
        except Exception:
            pass

        try:
            s_meta = getattr(self.it, "s_mm", None)
            if s_meta is not None:
                self.s_cb.setCurrentText(f"{float(s_meta):.1f}")
        except Exception:
            pass

        try:
            ins_meta = getattr(self.it, "insul_mm", 0.0)
            if ins_meta and float(ins_meta) > 0.0:
                self.chk_insul.setChecked(True)
                self.insul_spin.setEnabled(True)
                self.insul_spin.setValue(float(ins_meta))
        except Exception:
            pass

        self._update_di()

        # dp-Felder Sichtbarkeit
        self._toggle_dp_fields(self.dp_mode.currentText())
        self.dp_mode.currentTextChanged.connect(self._toggle_dp_fields)

    def _row(self, w1, w2):
        h = QHLayout()
        h.addWidget(w1)
        h.addWidget(w2)
        h.addStretch(1)
        wrap = QWidget()
        wrap.setLayout(h)
        return wrap

    def _toggle_dp_fields(self, mode: str):
        self.dp_fixed.setEnabled(mode == "fixed")
        self.K_spin.setEnabled(mode == "K")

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

    def _calc_Di(self):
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
        if dn is None or d1 is None:
            return None
        return inner_diameter_m(dn, d1, (s if s is not None else 0.0) + insul)

    def _update_di(self):
        Di = self._calc_Di()
        self.di_lbl.setText(f"{Di:.6f}" if Di is not None and Di > 0 else "-")
        # Falls gültig, die Durchmesser-Spinbox auf Di spiegeln
        if Di is not None and Di > 0:
            self.D_spin.setValue(Di)

    def apply_changes(self):
        # Temperatur übernehmen
        T_val = float(self.T_value.value())
        if self.T_unit.currentText() == "°C":
            self.it.T_out_K = T_val + 273.15
        else:
            self.it.T_out_K = T_val

        # Druckverlust
        self.it.dp_mode = self.dp_mode.currentText()
        self.it.dp_fixed_Pa = float(self.dp_fixed.value())
        self.it.K = float(self.K_spin.value())

        # Durchmesser
        self.it.diameter = float(self.D_spin.value())

        # DN/d1/s/Isol-Metadaten optional ins Item spiegeln
        try:
            self.it.dn = int(self.dn_cb.currentText())
        except Exception:
            pass
        try:
            self.it.d1_mm = float(self.d1_cb.currentText())
        except Exception:
            pass
        if self.chk_custom_s.isChecked():
            try:
                self.it.s_mm = float(self.s_custom.value())
            except Exception:
                pass
        else:
            try:
                self.it.s_mm = float(self.s_cb.currentText())
            except Exception:
                pass
        try:
            self.it.insul_mm = float(self.insul_spin.value()) if self.chk_insul.isChecked() else 0.0
        except Exception:
            pass

        # Port-Offsets anwenden
        try:
            self.it.set_port_offsets(left_y_frac=float(self.left_frac.value()),
                                     right_y_frac=float(self.right_frac.value()))
        except Exception:
            pass