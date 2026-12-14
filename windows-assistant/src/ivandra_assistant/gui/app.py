"""M3 · Asistente PySide6 de cuatro pantallas: Elegir → Encuadrar → Comprobar → Estado.

Offline: ninguna pantalla contacta con la TV ni con el Stick. La transferencia queda
deshabilitada hasta la validación en dispositivo.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Optional

from PIL import Image
from PySide6.QtCore import Qt, QTimer, QUrl
from PySide6.QtGui import QDesktopServices, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from .. import __version__
from ..ledger import Ledger, LedgerError, default_base_dir
from ..package import build_package
from ..prepare import Framing, PrepareError, SourcePhoto, kept_fraction, load_source, prepare, render
from .framing import FramingWidget, pil_to_qimage
from .style import QSS

STEPS = ("Elegir", "Encuadrar", "Comprobar", "Estado")
PREVIEW = (640, 360)
DISPLAY_MAX = 1600


def _btn(text, name=None, slot=None):
    b = QPushButton(text)
    if name:
        b.setObjectName(name)
    if slot:
        b.clicked.connect(slot)
    b.setCursor(Qt.CursorShape.PointingHandCursor)
    return b


def _label(text="", name=None, wrap=True):
    lab = QLabel(text)
    if name:
        lab.setObjectName(name)
    lab.setWordWrap(wrap)
    return lab


def _repolish(w):
    """Reaplica la hoja de estilo global tras cambiar objectName o propiedades.

    Todo el estilo vive en la hoja global (style.QSS): ningún widget lleva setStyleSheet
    propio, porque con PySide6 6.12 eso deja estilos compartidos que Qt destruye mal al
    cerrar la ventana («shared QObject was deleted directly» y cierre inesperado).
    """
    st = QApplication.style()
    st.unpolish(w)
    st.polish(w)
    w.update()


def _set_prop(w, name, value):
    w.setProperty(name, value)
    _repolish(w)


def _card():
    f = QFrame()
    f.setObjectName("card")
    return f


class TvPreview(QLabel):
    """Previsualización 16:9 con marco de televisor."""

    def __init__(self):
        super().__init__()
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setMinimumSize(360, 203)
        sp = QSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        sp.setHeightForWidth(True)
        self.setSizePolicy(sp)
        self.setObjectName("tv")
        self.setAccessibleName("Así se verá en la TV")
        self._pix: Optional[QPixmap] = None

    def hasHeightForWidth(self):
        return True

    def heightForWidth(self, w):
        return int((w - 20) * 9 / 16) + 20

    def set_image(self, im: Image.Image):
        self._pix = QPixmap.fromImage(pil_to_qimage(im))
        self._rescale()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._rescale()

    def _rescale(self):
        if self._pix is not None:
            w = max(10, self.width() - 24)
            self.setPixmap(self._pix.scaled(w, int(w * 9 / 16), Qt.AspectRatioMode.KeepAspectRatio,
                                            Qt.TransformationMode.SmoothTransformation))


class AssistantWindow(QMainWindow):
    def __init__(self, home: Optional[Path] = None):
        super().__init__()
        self.home = Path(home) if home else default_base_dir()
        self.setWindowTitle(f"IVANDRA GLASS TV · Asistente de fotos v{__version__}")
        self.resize(1180, 780)
        self.source: Optional[SourcePhoto] = None
        self._package_done = False
        self.preview_source: Optional[SourcePhoto] = None
        self.current_tid: Optional[str] = None
        self.ledger_error: Optional[str] = None
        try:
            self.ledger: Optional[Ledger] = Ledger(self.home / "envios.json")
        except LedgerError as exc:
            self.ledger, self.ledger_error = None, str(exc)

        root = QWidget()
        root.setObjectName("root")
        self.setCentralWidget(root)
        lay = QVBoxLayout(root)
        lay.setContentsMargins(28, 22, 28, 18)
        lay.setSpacing(16)

        head = QHBoxLayout()
        tbox = QVBoxLayout()
        tbox.addWidget(_label("IVANDRA GLASS TV", "title"))
        tbox.addWidget(_label("Prepara una foto para el fondo de la tele. Tu foto original nunca se modifica.", "subtitle"))
        head.addLayout(tbox, 1)
        self.step_labels = []
        for i, s in enumerate(STEPS, 1):
            lab = _label(f"{i}  {s}", "step", wrap=False)
            self.step_labels.append(lab)
            head.addWidget(lab)
        lay.addLayout(head)

        self.stack = QStackedWidget()
        lay.addWidget(self.stack, 1)
        self.stack.addWidget(self._page_choose())
        self.stack.addWidget(self._page_frame())
        self.stack.addWidget(self._page_check())
        self.stack.addWidget(self._page_status())

        foot = QFrame()
        foot.setObjectName("banner")
        fl = QHBoxLayout(foot)
        fl.setContentsMargins(16, 10, 16, 10)
        self.offline_label = _label("Sin conexión con la TV. Enviar la foto al Stick aún no está disponible: "
                                    "falta validarlo en el dispositivo.", "muted")
        fl.addWidget(self.offline_label)
        lay.addWidget(foot)

        self._preview_timer = QTimer(self, singleShot=True, interval=40)
        self._preview_timer.timeout.connect(self._update_preview)
        self.setAcceptDrops(True)
        self.go(0)

    # ================================================================== páginas
    def _page_choose(self):
        w = QWidget()
        v = QVBoxLayout(w)
        v.setSpacing(18)
        v.addStretch(1)
        self.drop_btn = _btn("Elegir foto…\n\nJPEG o PNG · también puedes arrastrarla aquí", "drop", self.choose_file)
        v.addWidget(self.drop_btn)
        self.choose_error = _label("", "error")
        v.addWidget(self.choose_error)
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(_btn("Ver envíos preparados", "ghost", self.go_status))
        v.addLayout(row)
        v.addStretch(1)
        if self.ledger_error:
            self.choose_error.setText(self.ledger_error)
        return w

    def _page_frame(self):
        w = QWidget()
        h = QHBoxLayout(w)
        h.setSpacing(18)
        left = _card()
        lv = QVBoxLayout(left)
        lv.addWidget(_label("Encuadra la foto", "h2"))
        lv.addWidget(_label("Arrastra o usa las flechas para mover el recuadro. Rueda o + / − para acercar. "
                            "C vuelve al centro.", "muted"))
        self.framer = FramingWidget()
        self.framer.framingChanged.connect(self._framing_changed)
        lv.addWidget(self.framer, 1)
        tools = QHBoxLayout()
        tools.addWidget(_btn("−", None, self.zoom_out))
        tools.addWidget(_btn("+", None, self.zoom_in))
        tools.addWidget(_btn("Centrar", None, self.center_framing))
        tools.addStretch(1)
        self.kept_label = _label("", "muted", wrap=False)
        tools.addWidget(self.kept_label)
        lv.addLayout(tools)
        h.addWidget(left, 3)

        right = QVBoxLayout()
        right.setSpacing(14)
        pc = _card()
        pv = QVBoxLayout(pc)
        pv.addWidget(_label("Así se verá en la TV", "h2"))
        self.tv = TvPreview()
        pv.addWidget(self.tv)
        right.addWidget(pc)
        self.warn_box = QFrame()
        wl = QVBoxLayout(self.warn_box)
        self.warn_text = _label("")
        wl.addWidget(self.warn_text)
        self.portrait_ok = QCheckBox("He revisado el encuadre y no queda nadie cortado")
        self.portrait_ok.toggled.connect(self._update_confirm)
        wl.addWidget(self.portrait_ok)
        right.addWidget(self.warn_box)
        right.addStretch(1)
        nav = QHBoxLayout()
        nav.addWidget(_btn("Cancelar", "ghost", self.cancel))
        nav.addWidget(_btn("Atrás", None, self.go_choose))
        nav.addStretch(1)
        self.confirm_btn = _btn("Confirmar encuadre", "primary", self.confirm_framing)
        nav.addWidget(self.confirm_btn)
        right.addLayout(nav)
        h.addLayout(right, 2)
        return w

    def _page_check(self):
        w = QWidget()
        h = QHBoxLayout(w)
        h.setSpacing(18)
        c = _card()
        cv = QVBoxLayout(c)
        cv.addWidget(_label("Comprueba y prepara", "h2"))
        cv.addWidget(_label("Se creará una copia 1920×1080 sin datos personales (EXIF, GPS) en tu carpeta "
                            "IVANDRA. El original no se toca.", "muted"))
        self.final_tv = TvPreview()
        cv.addWidget(self.final_tv)
        cv.addStretch(1)
        h.addWidget(c, 3)
        r = QVBoxLayout()
        r.setSpacing(12)
        self.checks_card = _card()
        self.checks_layout = QVBoxLayout(self.checks_card)
        self.checks_layout.addWidget(_label("Comprobaciones", "h2"))
        self.checks_list = _label("Pulsa «Crear paquete» para preparar y verificar la foto.", "muted")
        self.checks_layout.addWidget(self.checks_list)
        r.addWidget(self.checks_card)
        r.addStretch(1)
        nav = QHBoxLayout()
        self.check_cancel = _btn("Cancelar", "ghost", self.cancel)
        nav.addWidget(self.check_cancel)
        self.back_to_frame = _btn("Atrás", None, self.go_frame)
        nav.addWidget(self.back_to_frame)
        nav.addStretch(1)
        self.create_btn = _btn("Crear paquete", "primary", self.create_package)
        nav.addWidget(self.create_btn)
        r.addLayout(nav)
        h.addLayout(r, 2)
        return w

    def _page_status(self):
        w = QWidget()
        h = QHBoxLayout(w)
        h.setSpacing(18)
        c = _card()
        cv = QVBoxLayout(c)
        cv.setSpacing(12)
        cv.addWidget(_label("Estado del envío", "h2"))
        self.pill = _label("", "pill", wrap=False)
        self.pill.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
        cv.addWidget(self.pill)
        self.status_explain = _label("", "muted")
        cv.addWidget(self.status_explain)
        cv.addWidget(_label("Código de correlación", "muted"))
        self.code_label = _label("—", "code", wrap=False)
        self.code_label.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        cv.addWidget(self.code_label)
        cv.addWidget(_label("Sirve para reconocer este envío en la TV. No confirma que se haya importado.", "muted"))
        self.folder_label = _label("", "muted")
        cv.addWidget(self.folder_label)
        acts = QHBoxLayout()
        self.receipt_btn = _btn("Cargar recibo de la TV…", "primary", self.choose_receipt)
        self.manual_btn = _btn("La he visto en la TV", None, self.manual_report)
        self.open_btn = _btn("Abrir carpeta", None, self.open_folder)
        for b in (self.receipt_btn, self.manual_btn, self.open_btn):
            acts.addWidget(b)
        acts.addStretch(1)
        cv.addLayout(acts)
        cv.addStretch(1)
        nav = QHBoxLayout()
        nav.addStretch(1)
        nav.addWidget(_btn("Preparar otra foto", None, self.cancel))
        cv.addLayout(nav)
        h.addWidget(c, 3)
        hc = _card()
        hv = QVBoxLayout(hc)
        hv.addWidget(_label("Envíos preparados", "h2"))
        self.history = QListWidget()
        self.history.setWordWrap(True)
        self.history.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.history.currentItemChanged.connect(self._history_selected)
        hv.addWidget(self.history, 1)
        h.addWidget(hc, 2)
        return w

    # ================================================================== navegación
    def go(self, idx: int):
        self.stack.setCurrentIndex(idx)
        for i, lab in enumerate(self.step_labels):
            lab.setProperty("active", "true" if i == idx else "false")
            lab.setProperty("done", "true" if i < idx else "false")
            _repolish(lab)
        if idx == 1:
            self.framer.setFocus()
        if idx == 2 and not self._package_done:
            self._show_final_preview()
        if idx == 3:
            self._refresh_history()

    # Ranuras como métodos (no lambdas que capturan self: con PySide6 crean ciclos que
    # rompen la destrucción ordenada de la ventana).
    def go_choose(self):
        self.go(0)

    def go_frame(self):
        self.go(1)

    def go_status(self):
        self.go(3)

    def zoom_in(self):
        self.framer.set_framing(self.framer.framing.zoomed(1.1))

    def zoom_out(self):
        self.framer.set_framing(self.framer.framing.zoomed(1 / 1.1))

    def center_framing(self):
        self.framer.set_framing(Framing())

    def cancel(self):
        """Descarta la foto en memoria. No borra nada del disco."""
        self.source = self.preview_source = None
        self.portrait_ok.setChecked(False)
        self.choose_error.setText(self.ledger_error or "")
        self._reset_checks()
        self.go(0)

    # ================================================================== paso 1
    def choose_file(self):
        path, _ = QFileDialog.getOpenFileName(self, "Elegir foto", str(Path.home() / "Pictures"),
                                              "Fotos (*.jpg *.jpeg *.png)")
        if path:
            self.load_photo(Path(path))

    def dragEnterEvent(self, e):
        if self.stack.currentIndex() == 0 and e.mimeData().hasUrls():
            e.acceptProposedAction()

    def dropEvent(self, e):
        urls = e.mimeData().urls()
        if urls:
            self.load_photo(Path(urls[0].toLocalFile()))

    def load_photo(self, path: Path) -> bool:
        if self.ledger is None:
            self.choose_error.setText(self.ledger_error or "Registro no disponible.")
            return False
        try:
            sp = load_source(path)
        except PrepareError as exc:
            self.choose_error.setText(str(exc))
            return False
        self.source = sp
        disp = sp.image.copy()
        disp.thumbnail((DISPLAY_MAX, DISPLAY_MAX), Image.Resampling.LANCZOS)
        self.preview_source = SourcePhoto(disp, sp.name, sp.original_size, sp.original_format,
                                          sp.had_icc, sp.had_exif_rotation, sp.warnings)
        self.portrait_ok.setChecked(False)
        self._reset_checks()
        self._show_warnings()
        self.framer.set_image(disp, Framing())
        self.go(1)
        return True

    # ================================================================== paso 2
    def _show_warnings(self):
        ws = self.source.warnings if self.source else []
        high = [w for w in ws if w.level == "alto"]
        if not ws:
            self.warn_box.setObjectName("banner")
            self.warn_text.setText("La foto encaja bien en 16:9.")
        else:
            self.warn_box.setObjectName("warnHigh" if high else "warnMid")
            self.warn_text.setText("\n\n".join(("⚠ " if w.level == "alto" else "• ") + w.text for w in ws))
        self.portrait_ok.setVisible(bool(high))
        _repolish(self.warn_box)
        self._update_confirm()

    def needs_portrait_ack(self) -> bool:
        return bool(self.source and any(w.level == "alto" for w in self.source.warnings))

    def _update_confirm(self):
        self.confirm_btn.setEnabled(bool(self.source) and (not self.needs_portrait_ack() or self.portrait_ok.isChecked()))

    def _framing_changed(self, f: Framing):
        if self.source:
            self.kept_label.setText(f"Se ve el {kept_fraction(f, *self.source.size):.0%} de la foto")
        self._preview_timer.start()

    def _update_preview(self):
        if self.preview_source:
            self.tv.set_image(render(self.preview_source, self.framer.framing, PREVIEW))

    def confirm_framing(self):
        if self.confirm_btn.isEnabled():
            self.go(2)

    # ================================================================== paso 3
    def _show_final_preview(self):
        if self.source:
            self.final_tv.set_image(render(self.source, self.framer.framing, PREVIEW))

    def _reset_checks(self):
        self.checks_list.setText("Pulsa «Crear paquete» para preparar y verificar la foto.")
        _set_prop(self.checks_list, "error", "false")
        self._package_done = False
        self.create_btn.setText("Crear paquete")
        self.check_cancel.setText("Cancelar")
        self.create_btn.setEnabled(True)
        self.back_to_frame.setEnabled(True)

    def create_package(self):
        if self._package_done:
            self.go(3)
            return
        if not self.source or self.ledger is None:
            return
        self.create_btn.setEnabled(False)
        self.checks_list.setText("Preparando y comprobando…")
        QApplication.processEvents()
        try:
            jpeg, q = prepare(self.source, self.framer.framing)
            res = build_package(jpeg, self.home / "paquetes")
            entry = self.ledger.add_package(res)
        except Exception as exc:  # noqa: BLE001 - se muestra; nunca se entrega un paquete dudoso
            _set_prop(self.checks_list, "error", "true")
            self.checks_list.setText(f"No se ha creado el paquete: {exc}")
            self.create_btn.setEnabled(True)
            return
        _set_prop(self.checks_list, "error", "false")
        self.checks_list.setText("\n".join(f"✓ {c}" for c in res.checks) + f"\n✓ Calidad JPEG {q}, {len(jpeg) // 1024} KB")
        self.current_tid = entry["transferId"]
        self.source = self.preview_source = None  # la foto deja de estar en memoria
        self._package_done = True
        self.create_btn.setText("Ver estado")
        self.check_cancel.setText("Preparar otra foto")
        self.create_btn.setEnabled(True)
        self.back_to_frame.setEnabled(False)

    # ================================================================== paso 4
    def _refresh_history(self):
        self.history.blockSignals(True)
        self.history.clear()
        entries = list(reversed(self.ledger.entries)) if self.ledger else []
        select = None
        for e in entries:
            it = QListWidgetItem(f"{e['correlationCode']}   ·   {Ledger.label(e)}\n{e['createdAt'].replace('T', ' ').rstrip('Z')} UTC")
            it.setData(Qt.ItemDataRole.UserRole, e["transferId"])
            self.history.addItem(it)
            if e["transferId"] == self.current_tid:
                select = it
        self.history.blockSignals(False)
        if select is None and self.history.count():
            select = self.history.item(0)
        if select is not None:
            self.history.setCurrentItem(select)
        self._show_entry()

    def _history_selected(self, item, _prev=None):
        if item is not None:
            self.current_tid = item.data(Qt.ItemDataRole.UserRole)
            self._show_entry()

    def current_entry(self) -> Optional[dict]:
        if not self.ledger or not self.current_tid:
            return None
        try:
            return self.ledger.get(self.current_tid)
        except LedgerError:
            return None

    def _show_entry(self):
        e = self.current_entry()
        for b in (self.receipt_btn, self.manual_btn, self.open_btn):
            b.setEnabled(e is not None)
        if e is None:
            self.pill.setText("Sin envíos todavía")
            _set_prop(self.pill, "state", "IMPORT_PENDING_ACK")
            self.status_explain.setText("Prepara una foto para empezar.")
            self.code_label.setText("—")
            self.folder_label.setText("")
            return
        self.pill.setText(Ledger.label(e))
        _set_prop(self.pill, "state", e["status"])
        self.status_explain.setText(self.explain(e))
        self.code_label.setText(e["correlationCode"])
        self.folder_label.setText(f"Paquete: {e['packageDir']}")
        self.manual_btn.setEnabled(not Ledger.is_confirmed(e) and e["status"] != "VERIFIED_REJECTED")

    @staticmethod
    def explain(e: dict) -> str:
        s = e["status"]
        last = e["history"][-1]["detail"] if e["history"] else ""
        return {
            "IMPORT_PENDING_ACK": "Paquete listo y verificado en este PC. La TV todavía no ha confirmado nada: "
                                  "NO está importada hasta que cargues su recibo.",
            "MANUAL_REPORTED_NO_MACHINE_ACK": "Has indicado que la ves en la TV, pero no hay recibo. "
                                              "Sigue sin confirmación verificable.",
            "ACK_INVALID": f"El recibo cargado no corresponde a este envío o está dañado ({last}). Sin confirmar.",
            "VERIFIED_ACCEPTED": "El recibo de la TV coincide con este envío: importación confirmada.",
            "VERIFIED_ALREADY_ACCEPTED": "El recibo de la TV indica que este envío ya estaba importado.",
            "VERIFIED_REJECTED": f"La TV rechazó este envío (código {e['history'][-1].get('code', '?')}).",
        }[s]

    def choose_receipt(self):
        path, _ = QFileDialog.getOpenFileName(self, "Cargar recibo de la TV", str(self.home), "Recibo (receipt.json *.json)")
        if path:
            self.load_receipt(Path(path))

    def load_receipt(self, path: Path):
        try:
            self.ledger.load_receipt(self.current_tid, path)
        except LedgerError as exc:
            QMessageBox.warning(self, "Recibo", str(exc))
        self._refresh_history()

    def manual_report(self):
        if self.current_tid:
            self.ledger.mark_manual(self.current_tid)
            self._refresh_history()

    def open_folder(self):
        e = self.current_entry()
        if e and Path(e["packageDir"]).exists():
            QDesktopServices.openUrl(QUrl.fromLocalFile(e["packageDir"]))


def main(argv=None) -> int:
    app = QApplication.instance() or QApplication(argv if argv is not None else sys.argv)
    app.setStyleSheet(QSS)
    from PySide6.QtCore import QStandardPaths
    import os
    docs = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DocumentsLocation)
    home = Path(os.environ["IVANDRA_HOME"]) if os.environ.get("IVANDRA_HOME") else (Path(docs) / "IVANDRA" if docs else None)
    win = AssistantWindow(home=home)
    win.show()
    return app.exec()


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
