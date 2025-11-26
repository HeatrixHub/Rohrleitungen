# ui/dn_defaults_widget.py

from PyQt6.QtWidgets import QWidget, QFormLayout, QComboBox, QLabel, QCheckBox, QDoubleSpinBox, QPushButton, QVBoxLayout, QGroupBox
from PyQt6.QtCore import pyqtSignal
from functools import partial
from logic.dn_table import dn_list, d1_list_for_dn, s_list_for_dn_d1, inner_diameter_m

class DNDefaultsWidget(QWidget):
    defaultsChanged = pyqtSignal(dict)
    applyAllClicked = pyqtSignal(dict)
    applySectionClicked = pyqtSignal(dict, int)
    refreshRequested = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._section_groups = []

        # Global
        self.dn_cb = QComboBox()
        self.d1_cb = QComboBox()
        self.s_cb = QComboBox()
        self.chk_custom_s = QCheckBox("Benutzerdefinierte s")
        self.s_custom = QDoubleSpinBox(); self.s_custom.setRange(0.0, 50.0); self.s_custom.setDecimals(2); self.s_custom.setSingleStep(0.1); self.s_custom.setEnabled(False)
        self.chk_insul = QCheckBox("Isolierung innen")
        self.insul_spin = QDoubleSpinBox(); self.insul_spin.setRange(0.0, 50.0); self.insul_spin.setDecimals(2); self.insul_spin.setSingleStep(0.1); self.insul_spin.setEnabled(False)
        self.di_lbl = QLabel("-")
        self.btn_apply_all = QPushButton("Auf alle anwenden")

        self.dn_cb.addItems([str(v) for v in dn_list()])
        self.dn_cb.currentTextChanged.connect(self._on_dn_changed)
        self.d1_cb.currentTextChanged.connect(self._on_d1_changed)
        self.s_cb.currentTextChanged.connect(self._update_di_and_emit)
        self.chk_custom_s.toggled.connect(self._on_custom_s_toggled)
        self.s_custom.valueChanged.connect(self._update_di_and_emit)
        self.chk_insul.toggled.connect(self._on_insul_toggled)
        self.insul_spin.valueChanged.connect(self._update_di_and_emit)
        self.btn_apply_all.clicked.connect(self._on_apply_all)

        global_box = QGroupBox("Globaler Rohr-Standard")
        gl = QFormLayout(global_box)
        gl.addRow("DN", self.dn_cb)
        gl.addRow("Außendurchmesser d1 [mm]", self.d1_cb)
        gl.addRow("Wandstärke s [mm]", self.s_cb)
        gl.addRow(self.chk_custom_s, self.s_custom)
        gl.addRow(self.chk_insul, self.insul_spin)
        gl.addRow("Innen-Ø Di [m]", self.di_lbl)
        gl.addRow(self.btn_apply_all)

        self.sections_container = QVBoxLayout()
        self.btn_refresh = QPushButton("Sektionen aktualisieren"); self.btn_refresh.clicked.connect(self._on_refresh)
        self.sections_container.addWidget(self.btn_refresh)

        root = QVBoxLayout(self)
        root.addWidget(global_box)
        root.addLayout(self.sections_container)

        self._on_dn_changed(self.dn_cb.currentText())

    def set_sections(self, names: list[str]):
        while self.sections_container.count() > 1:
            item = self.sections_container.takeAt(1)
            w = item.widget()
            if w: w.deleteLater()
        self._section_groups = []

        init_defaults = self._current_defaults()
        use_custom_s_global = self.chk_custom_s.isChecked()
        use_insul_global = self.chk_insul.isChecked()

        for idx, name in enumerate(names):
            box = QGroupBox(f"Abschnitt {idx+1}: {name}")
            dn_cb = QComboBox(); dn_cb.addItems([str(v) for v in dn_list()])
            d1_cb = QComboBox()
            s_cb = QComboBox()
            chk_custom_s = QCheckBox("Benutzerdefinierte s")
            s_custom = QDoubleSpinBox(); s_custom.setRange(0.0, 50.0); s_custom.setDecimals(2); s_custom.setSingleStep(0.1); s_custom.setEnabled(False)
            chk_insul = QCheckBox("Isolierung innen")
            insul_spin = QDoubleSpinBox(); insul_spin.setRange(0.0, 50.0); insul_spin.setDecimals(2); insul_spin.setSingleStep(0.1); insul_spin.setEnabled(False)
            di_lbl = QLabel("-")
            btn_apply = QPushButton("Auf diesen Abschnitt anwenden")

            # Abschnitts-lokale Slots via partial sauber binden (kein Übersprechen)
            dn_cb.currentTextChanged.connect(partial(self._sec_on_dn_change, dn_cb, d1_cb, s_cb))
            d1_cb.currentTextChanged.connect(partial(self._sec_on_d1_change, dn_cb, d1_cb, s_cb, di_lbl, chk_custom_s, s_custom, chk_insul, insul_spin))
            s_cb.currentTextChanged.connect(partial(self._sec_update_di, dn_cb, d1_cb, s_cb, di_lbl, chk_custom_s, s_custom, chk_insul, insul_spin))
            chk_custom_s.toggled.connect(partial(self._sec_on_custom_s_toggled, dn_cb, d1_cb, s_cb, di_lbl, chk_custom_s, s_custom, chk_insul, insul_spin))
            s_custom.valueChanged.connect(partial(self._sec_update_di, dn_cb, d1_cb, s_cb, di_lbl, chk_custom_s, s_custom, chk_insul, insul_spin))
            chk_insul.toggled.connect(partial(self._sec_on_insul_toggled, dn_cb, d1_cb, s_cb, di_lbl, chk_custom_s, s_custom, chk_insul, insul_spin))
            insul_spin.valueChanged.connect(partial(self._sec_update_di, dn_cb, d1_cb, s_cb, di_lbl, chk_custom_s, s_custom, chk_insul, insul_spin))
            btn_apply.clicked.connect(partial(self._apply_section_clicked, idx, dn_cb, d1_cb, s_cb, chk_custom_s, s_custom, chk_insul, insul_spin))

            fl = QFormLayout(box)
            fl.addRow("DN", dn_cb)
            fl.addRow("Außendurchmesser d1 [mm]", d1_cb)
            fl.addRow("Wandstärke s [mm]", s_cb)
            fl.addRow(chk_custom_s, s_custom)
            fl.addRow(chk_insul, insul_spin)
            fl.addRow("Innen-Ø Di [m]", di_lbl)
            fl.addRow(btn_apply)

            self._section_groups.append({
                "box": box, "dn_cb": dn_cb, "d1_cb": d1_cb, "s_cb": s_cb,
                "chk_custom_s": chk_custom_s, "s_custom": s_custom,
                "chk_insul": chk_insul, "insul_spin": insul_spin, "di_lbl": di_lbl,
            })
            self.sections_container.addWidget(box)

        # Abschnitte initial wie Global spiegeln
        self._apply_defaults_to_sections_ui(init_defaults, use_custom_s=use_custom_s_global, use_insul=use_insul_global)
        self.sections_container.addStretch(1)

    # Abschnitts-Helper (lokal gebunden)
    def _sec_on_dn_change(self, dn_cb, d1_cb, s_cb, txt):
        try: dn = int(txt)
        except: dn = None
        d1_cb.blockSignals(True); d1_cb.clear()
        if dn is not None:
            d1_cb.addItems([f"{x:.1f}" for x in d1_list_for_dn(dn)])
        d1_cb.blockSignals(False)
        # Trigger d1-change für Füllen von s
        self._sec_on_d1_change(dn_cb, d1_cb, s_cb, None, None, None, None, None, d1_cb.currentText())

    def _sec_on_d1_change(self, dn_cb, d1_cb, s_cb, di_lbl, chk_custom_s, s_custom, chk_insul, insul_spin, txt):
        try: dn = int(dn_cb.currentText()); d1 = float(txt) if txt else None
        except: dn, d1 = None, None
        s_cb.blockSignals(True); s_cb.clear()
        if dn is not None and d1 is not None:
            s_cb.addItems([f"{s:.1f}" for s in s_list_for_dn_d1(dn, d1)] or [])
        s_cb.blockSignals(False)
        if di_lbl is not None:
            self._sec_update_di(dn_cb, d1_cb, s_cb, di_lbl, chk_custom_s, s_custom, chk_insul, insul_spin)

    def _sec_on_custom_s_toggled(self, dn_cb, d1_cb, s_cb, di_lbl, chk_custom_s, s_custom, chk_insul, insul_spin, checked):
        s_custom.setEnabled(checked); s_cb.setEnabled(not checked)
        self._sec_update_di(dn_cb, d1_cb, s_cb, di_lbl, chk_custom_s, s_custom, chk_insul, insul_spin)

    def _sec_on_insul_toggled(self, dn_cb, d1_cb, s_cb, di_lbl, chk_custom_s, s_custom, chk_insul, insul_spin, checked):
        insul_spin.setEnabled(checked)
        self._sec_update_di(dn_cb, d1_cb, s_cb, di_lbl, chk_custom_s, s_custom, chk_insul, insul_spin)

    def _sec_update_di(self, dn_cb, d1_cb, s_cb, di_lbl, chk_custom_s, s_custom, chk_insul, insul_spin, *_):
        try: dn = int(dn_cb.currentText())
        except: dn = None
        try: d1 = float(d1_cb.currentText())
        except: d1 = None
        if chk_custom_s.isChecked():
            s = float(s_custom.value())
        else:
            try: s = float(s_cb.currentText())
            except: s = None
        insul = float(insul_spin.value()) if chk_insul.isChecked() else 0.0
        Di = inner_diameter_m(dn, d1, (s if s is not None else 0.0) + insul)
        di_lbl.setText(f"{Di:.6f}" if Di and Di > 0 else "-")

    def _apply_section_clicked(self, idx, dn_cb, d1_cb, s_cb, chk_custom_s, s_custom, chk_insul, insul_spin):
        try: dn = int(dn_cb.currentText())
        except: dn = None
        try: d1 = float(d1_cb.currentText())
        except: d1 = None
        if chk_custom_s.isChecked():
            s = float(s_custom.value())
        else:
            try: s = float(s_cb.currentText())
            except: s = None
        insul = float(insul_spin.value()) if chk_insul.isChecked() else 0.0
        Di = inner_diameter_m(dn, d1, (s if s is not None else 0.0) + insul)
        d = {"dn": dn, "d1_mm": d1, "s_mm": s, "insul_mm": insul, "Di_m": Di or 0.0}
        self.applySectionClicked.emit(d, idx)
        # Sichtbar im selben Abschnitt spiegeln (ohne andere zu berühren)
        self._apply_defaults_to_one_section_ui(idx, d, use_custom_s=chk_custom_s.isChecked(), use_insul=chk_insul.isChecked())

    # Globale Events
    def _on_apply_all(self):
        d = self._current_defaults()
        self.applyAllClicked.emit(d)
        self._apply_defaults_to_sections_ui(d, use_custom_s=self.chk_custom_s.isChecked(), use_insul=self.chk_insul.isChecked())

    def _on_refresh(self):
        self.refreshRequested.emit()

    def _on_dn_changed(self, txt: str):
        try: dn = int(txt)
        except Exception: dn = None
        self.d1_cb.blockSignals(True); self.d1_cb.clear()
        if dn is not None:
            self.d1_cb.addItems([f"{x:.1f}" for x in d1_list_for_dn(dn)])
        self.d1_cb.blockSignals(False)
        self._on_d1_changed(self.d1_cb.currentText())

    def _on_d1_changed(self, txt: str):
        try:
            dn = int(self.dn_cb.currentText()); d1 = float(txt) if txt else None
        except Exception:
            dn, d1 = None, None
        self.s_cb.blockSignals(True); self.s_cb.clear()
        if dn is not None and d1 is not None:
            self.s_cb.addItems([f"{s:.1f}" for s in s_list_for_dn_d1(dn, d1)] or [])
        self.s_cb.blockSignals(False)
        self._update_di_and_emit()

    def _on_custom_s_toggled(self, checked: bool):
        self.s_custom.setEnabled(checked)
        self.s_cb.setEnabled(not checked)
        self._update_di_and_emit()

    def _on_insul_toggled(self, checked: bool):
        self.insul_spin.setEnabled(checked)
        self._update_di_and_emit()

    def _current_defaults(self) -> dict:
        try: dn = int(self.dn_cb.currentText())
        except Exception: dn = None
        try: d1 = float(self.d1_cb.currentText())
        except Exception: d1 = None
        if self.chk_custom_s.isChecked():
            s = float(self.s_custom.value())
        else:
            try: s = float(self.s_cb.currentText())
            except Exception: s = None
        insul = float(self.insul_spin.value()) if self.chk_insul.isChecked() else 0.0
        Di = inner_diameter_m(dn, d1, (s if s is not None else 0.0) + insul) if (dn is not None and d1 is not None and s is not None) else None
        return {"dn": dn, "d1_mm": d1, "s_mm": s, "insul_mm": insul, "Di_m": Di or 0.0}

    def _update_di_and_emit(self):
        d = self._current_defaults()
        Di = d.get("Di_m", 0.0)
        self.di_lbl.setText(f"{Di:.6f}" if Di > 0 else "-")
        self.defaultsChanged.emit(d)

    def _apply_defaults_to_sections_ui(self, d: dict, use_custom_s: bool, use_insul: bool):
        for idx in range(len(self._section_groups)):
            self._apply_defaults_to_one_section_ui(idx, d, use_custom_s, use_insul)

    def _apply_defaults_to_one_section_ui(self, idx: int, d: dict, use_custom_s: bool, use_insul: bool):
        if idx < 0 or idx >= len(self._section_groups): return
        g = self._section_groups[idx]
        dn = d.get("dn"); d1 = d.get("d1_mm"); s = d.get("s_mm"); insul = d.get("insul_mm", 0.0)

        dn_cb = g["dn_cb"]; d1_cb = g["d1_cb"]; s_cb = g["s_cb"]
        chk_custom_s = g["chk_custom_s"]; s_custom = g["s_custom"]
        chk_insul = g["chk_insul"]; insul_spin = g["insul_spin"]; di_lbl = g["di_lbl"]

        dn_cb.blockSignals(True); d1_cb.blockSignals(True); s_cb.blockSignals(True)
        chk_custom_s.blockSignals(True); s_custom.blockSignals(True)
        chk_insul.blockSignals(True); insul_spin.blockSignals(True)

        if dn is not None: dn_cb.setCurrentText(str(dn))
        d1_cb.clear()
        if dn is not None:
            d1_cb.addItems([f"{x:.1f}" for x in d1_list_for_dn(dn)])
        if d1 is not None:
            try: d1_cb.setCurrentText(f"{float(d1):.1f}")
            except Exception: pass

        s_cb.clear()
        if dn is not None and d1 is not None:
            s_cb.addItems([f"{x:.1f}" for x in s_list_for_dn_d1(dn, float(d1))] or [])

        chk_custom_s.setChecked(use_custom_s)
        s_custom.setEnabled(use_custom_s)
        s_cb.setEnabled(not use_custom_s)
        if use_custom_s:
            if s is not None: s_custom.setValue(float(s))
        else:
            if s is not None:
                try: s_cb.setCurrentText(f"{float(s):.1f}")
                except Exception: pass

        chk_insul.setChecked(use_insul)
        insul_spin.setEnabled(use_insul)
        try: insul_spin.setValue(float(insul or 0.0))
        except Exception: insul_spin.setValue(0.0)

        try: dn_val = int(dn_cb.currentText())
        except Exception: dn_val = None
        try: d1_val = float(d1_cb.currentText())
        except Exception: d1_val = None
        if chk_custom_s.isChecked():
            s_val = float(s_custom.value())
        else:
            try: s_val = float(s_cb.currentText())
            except Exception: s_val = None
        ins_val = float(insul_spin.value()) if chk_insul.isChecked() else 0.0
        Di = inner_diameter_m(dn_val, d1_val, (s_val if s_val is not None else 0.0) + ins_val)
        di_lbl.setText(f"{Di:.6f}" if Di and Di > 0 else "-")

        dn_cb.blockSignals(False); d1_cb.blockSignals(False); s_cb.blockSignals(False)
        chk_custom_s.blockSignals(False); s_custom.blockSignals(False)
        chk_insul.blockSignals(False); insul_spin.blockSignals(False)