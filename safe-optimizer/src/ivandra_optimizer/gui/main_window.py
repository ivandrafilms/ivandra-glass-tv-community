"""Interfaz PySide6 en castellano. Solo lectura: no hay ningún botón que modifique el dispositivo."""

from __future__ import annotations

import sys
from typing import Callable, List, Optional

from PySide6.QtCore import QObject, QThread, Qt, Signal
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QProgressBar,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from .. import APP_NAME, __version__
from ..adb import AdbError, AdbRunner, CommandRecord
from ..analysis import AnalysisResult, analyze
from ..device import DeviceInfo, Verdict, detect
from ..readonly_guard import ReadOnlyViolation
from ..report import export, to_text


class _Worker(QObject):
    finished = Signal(object)
    failed = Signal(str)
    progress = Signal(int, int, str)

    def __init__(self, fn: Callable):
        super().__init__()
        self._fn = fn

    def run(self) -> None:
        try:
            self.finished.emit(self._fn(lambda i, n, s: self.progress.emit(i, n, s)))
        except (AdbError, ReadOnlyViolation, PermissionError) as exc:
            self.failed.emit(str(exc))
        except Exception as exc:  # noqa: BLE001 - se muestra al usuario, no se oculta
            self.failed.emit(f"Error inesperado: {exc!r}")


class MainWindow(QMainWindow):
    log_signal = Signal(str)

    def __init__(self, runner=None, synchronous: bool = False):
        super().__init__()
        self.setWindowTitle(f"{APP_NAME} v{__version__} — modo solo lectura")
        self.resize(1000, 680)
        self.synchronous = synchronous
        self.runner = runner if runner is not None else AdbRunner()
        self.runner.on_log = self._on_cmd
        self.devices: List[DeviceInfo] = []
        self.result: Optional[AnalysisResult] = None
        self._thread: Optional[QThread] = None
        self._worker: Optional[_Worker] = None
        self.log_signal.connect(self._append_log)
        self._build()

    # ------------------------------------------------------------------ UI
    def _build(self) -> None:
        root = QWidget()
        lay = QVBoxLayout(root)

        banner = QLabel(
            "MODO SOLO LECTURA · Este programa no modifica el dispositivo. "
            "Solo se permiten consultas ADB de una lista blanca."
        )
        banner.setObjectName("banner")
        banner.setWordWrap(True)
        banner.setStyleSheet("background:#0a7d3b;color:white;padding:8px;border-radius:4px;font-weight:600")
        lay.addWidget(banner)

        row = QHBoxLayout()
        self.ip_edit = QLineEdit()
        self.ip_edit.setPlaceholderText("IP del Fire TV Stick (opcional), p. ej. 192.168.1.40")
        self.btn_connect = QPushButton("Conectar por Wi-Fi")
        self.btn_detect = QPushButton("Buscar dispositivos")
        row.addWidget(self.ip_edit, 2)
        row.addWidget(self.btn_connect)
        row.addWidget(self.btn_detect)
        lay.addLayout(row)

        row2 = QHBoxLayout()
        self.device_combo = QComboBox()
        self.btn_analyze = QPushButton("Analizar (solo lectura)")
        self.btn_analyze.setEnabled(False)
        self.btn_export = QPushButton("Exportar informe…")
        self.btn_export.setEnabled(False)
        row2.addWidget(QLabel("Dispositivo:"))
        row2.addWidget(self.device_combo, 3)
        row2.addWidget(self.btn_analyze)
        row2.addWidget(self.btn_export)
        lay.addLayout(row2)

        self.status = QLabel("Conecta el Fire TV Stick y pulsa «Buscar dispositivos».")
        self.status.setWordWrap(True)
        lay.addWidget(self.status)
        self.progress = QProgressBar()
        self.progress.setVisible(False)
        lay.addWidget(self.progress)

        self.tabs = QTabWidget()
        self.summary = QPlainTextEdit(readOnly=True)
        self.apps_filter = QLineEdit(placeholderText="Filtrar aplicaciones…")
        self.apps_table = QTableWidget(0, 4)
        self.apps_table.setHorizontalHeaderLabels(["Paquete", "Sistema", "Deshabilitada", "Protegida"])
        self.apps_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.Stretch)
        self.apps_table.setEditTriggers(QTableWidget.NoEditTriggers)
        apps_w = QWidget()
        al = QVBoxLayout(apps_w)
        al.addWidget(self.apps_filter)
        al.addWidget(self.apps_table)
        self.resources = QPlainTextEdit(readOnly=True)
        self.log_view = QPlainTextEdit(readOnly=True)
        self.tabs.addTab(self.summary, "Resumen")
        self.tabs.addTab(apps_w, "Aplicaciones")
        self.tabs.addTab(self.resources, "RAM, almacenamiento y animaciones")
        self.tabs.addTab(self.log_view, "Registro ADB")
        lay.addWidget(self.tabs, 1)
        self.setCentralWidget(root)

        self.btn_connect.clicked.connect(self.on_connect)
        self.btn_detect.clicked.connect(self.on_detect)
        self.btn_analyze.clicked.connect(self.on_analyze)
        self.btn_export.clicked.connect(self.on_export)
        self.device_combo.currentIndexChanged.connect(self._update_buttons)
        self.apps_filter.textChanged.connect(self._fill_apps)

    # ------------------------------------------------------------------ log
    def _on_cmd(self, rec: CommandRecord) -> None:
        mark = "BLOQUEADO" if rec.blocked else f"rc={rec.returncode} {rec.duration_ms} ms"
        self.log_signal.emit(f"adb {' '.join(rec.args)}  [{mark}]" + (f"  {rec.error}" if rec.blocked else ""))

    def _append_log(self, line: str) -> None:
        self.log_view.appendPlainText(line)

    # ------------------------------------------------------------------ tareas
    def _run(self, fn: Callable, on_done: Callable, busy_text: str) -> None:
        self.status.setText(busy_text)
        self._set_busy(True)
        if self.synchronous:
            try:
                on_done(fn(lambda i, n, s: self._on_progress(i, n, s)))
            except (AdbError, ReadOnlyViolation, PermissionError) as exc:
                self._on_fail(str(exc))
            finally:
                self._set_busy(False)
            return
        self._thread = QThread(self)
        self._worker = _Worker(fn)
        self._worker.moveToThread(self._thread)
        self._thread.started.connect(self._worker.run)
        self._worker.progress.connect(self._on_progress)
        self._worker.finished.connect(on_done)
        self._worker.failed.connect(self._on_fail)
        for sig in (self._worker.finished, self._worker.failed):
            sig.connect(self._thread.quit)
        self._thread.finished.connect(lambda: self._set_busy(False))
        self._thread.start()

    def _set_busy(self, busy: bool) -> None:
        for b in (self.btn_connect, self.btn_detect):
            b.setEnabled(not busy)
        self.progress.setVisible(busy)
        if busy:
            self.btn_analyze.setEnabled(False)
            self.btn_export.setEnabled(False)
        else:
            self._update_buttons()

    def _on_progress(self, i: int, n: int, text: str) -> None:
        self.progress.setMaximum(n)
        self.progress.setValue(i)
        self.status.setText(f"Analizando: {text} ({i}/{n})…")

    def _on_fail(self, msg: str) -> None:
        self.status.setText(f"⚠ {msg}")

    # ------------------------------------------------------------------ acciones
    def on_connect(self) -> None:
        ip = self.ip_edit.text().strip()
        if not ip:
            self.status.setText("Escribe la IP que aparece en Ajustes › Mi Fire TV › Acerca de › Red.")
            return
        target = ip if ":" in ip else f"{ip}:5555"
        self._run(
            lambda _p: self.runner.run(["connect", target]),
            lambda out: (self.status.setText(f"{out.strip()} · Acepta la depuración en la tele y busca dispositivos.")),
            f"Conectando con {target}…",
        )

    def on_detect(self) -> None:
        self._run(lambda _p: detect(self.runner), self._on_detected, "Buscando dispositivos…")

    def _on_detected(self, devices: List[DeviceInfo]) -> None:
        self.devices = devices
        self.device_combo.blockSignals(True)
        self.device_combo.clear()
        for d in devices:
            self.device_combo.addItem(d.label)
        # Selecciona automáticamente el primer objetivo AFTMM, nunca otro equipo.
        idx = next((i for i, d in enumerate(devices) if d.verdict == Verdict.TARGET), 0)
        self.device_combo.setCurrentIndex(idx if devices else -1)
        self.device_combo.blockSignals(False)
        n_target = sum(d.verdict == Verdict.TARGET for d in devices)
        if not devices:
            self.status.setText("No se ha encontrado ningún dispositivo ADB.")
        elif n_target == 0:
            self.status.setText("Hay dispositivos conectados, pero ninguno es el Fire TV Stick 4K (AFTMM).")
        else:
            self.status.setText(f"{len(devices)} dispositivo(s); {n_target} identificado(s) como AFTMM.")
        self._update_buttons()

    def selected_device(self) -> Optional[DeviceInfo]:
        i = self.device_combo.currentIndex()
        return self.devices[i] if 0 <= i < len(self.devices) else None

    def _update_buttons(self) -> None:
        d = self.selected_device()
        self.btn_analyze.setEnabled(bool(d and d.verdict == Verdict.TARGET))
        self.btn_export.setEnabled(self.result is not None)
        if d and d.verdict != Verdict.TARGET:
            self.status.setText(d.reason)

    def on_analyze(self) -> None:
        d = self.selected_device()
        if not d or d.verdict != Verdict.TARGET:
            self.status.setText("Solo se puede analizar un Fire TV Stick 4K identificado (AFTMM).")
            return
        self._run(lambda p: analyze(self.runner, d, progress=p), self._on_analyzed, "Analizando…")

    def _on_analyzed(self, r: AnalysisResult) -> None:
        self.result = r
        self.summary.setPlainText(to_text(r).split("\nAPLICACIONES")[0])
        self._fill_apps()
        res = []
        if r.memory:
            m = r.memory
            res.append(
                f"RAM total {m.total_kb // 1024} MB · disponible {m.available_kb // 1024} MB · uso {m.used_pct}%"
            )
            if m.swap_total_kb:
                res.append(f"Swap/zram {m.swap_total_kb // 1024} MB · libre {m.swap_free_kb // 1024} MB")
        for mt in r.storage:
            res.append(f"{mt.mountpoint}: {mt.used_kb // 1024} MB de {mt.size_kb // 1024} MB ({mt.used_pct}%)")
        for k, v in r.animations.items():
            res.append(f"{k}: {'1.0 (por defecto)' if v is None else v}")
        if r.display:
            res.append(f"Pantalla: {r.display.get('size', '')} · densidad {r.display.get('density', '')}")
        self.resources.setPlainText("\n".join(res))
        extra = f" · {len(r.errors)} error(es), ver Resumen" if r.errors else ""
        self.status.setText(f"Análisis completado sin modificar nada{extra}.")
        self._update_buttons()

    def _fill_apps(self) -> None:
        if not self.result:
            return
        flt = self.apps_filter.text().strip().lower()
        pkgs = [p for p in self.result.packages if flt in p.name.lower()]
        self.apps_table.setRowCount(len(pkgs))
        for row, p in enumerate(pkgs):
            vals = [p.name, "sí" if p.system else "no", "sí" if p.disabled else "no", p.protection_reason]
            for col, v in enumerate(vals):
                self.apps_table.setItem(row, col, QTableWidgetItem(v))

    def on_export(self, path: Optional[str] = None) -> Optional[str]:
        if not self.result:
            return None
        if not path:
            path, _ = QFileDialog.getSaveFileName(
                self,
                "Exportar informe",
                "informe_ivandra.html",
                "HTML (*.html);;JSON (*.json);;Texto (*.txt)",
            )
        if not path:
            return None
        try:
            out = export(self.result, path)
        except (OSError, ValueError) as exc:
            QMessageBox.warning(self, APP_NAME, f"No se pudo exportar: {exc}")
            return None
        self.status.setText(f"Informe guardado en {out}")
        return str(out)

    def closeEvent(self, event) -> None:  # noqa: N802
        if self._thread and self._thread.isRunning():
            self._thread.quit()
            self._thread.wait(3000)
        super().closeEvent(event)


def run_gui(demo: bool = False) -> int:
    app = QApplication.instance() or QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    runner = None
    if demo:
        from ..demo import demo_runner

        runner = demo_runner()
    w = MainWindow(runner=runner)
    if demo:
        w.setWindowTitle(w.windowTitle() + " — DEMOSTRACIÓN (datos simulados)")
    w.show()
    return app.exec()
