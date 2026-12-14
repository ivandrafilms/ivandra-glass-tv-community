import pytest

pytest.importorskip("PySide6")

from ivandra_optimizer import demo  # noqa: E402
from ivandra_optimizer.gui.main_window import MainWindow  # noqa: E402


@pytest.fixture
def win(qtbot):
    w = MainWindow(runner=demo.demo_runner(), synchronous=True)
    qtbot.addWidget(w)
    return w


def test_window_spanish_and_readonly_banner(win):
    assert "solo lectura" in win.windowTitle()
    texts = [win.btn_detect.text(), win.btn_analyze.text(), win.btn_export.text()]
    assert texts == ["Buscar dispositivos", "Analizar (solo lectura)", "Exportar informe…"]
    assert not win.btn_analyze.isEnabled()


def test_detect_selects_aftmm_and_blocks_xiaomi(win):
    win.on_detect()
    assert len(win.devices) == 2
    assert win.selected_device().serial == demo.AFTMM_SERIAL
    assert win.btn_analyze.isEnabled()
    xi = next(i for i, d in enumerate(win.devices) if d.serial == demo.XIAOMI_SERIAL)
    win.device_combo.setCurrentIndex(xi)
    assert not win.btn_analyze.isEnabled()


def test_full_flow_and_export(win, tmp_path):
    win.on_detect()
    win.on_analyze()
    assert win.result is not None
    assert win.apps_table.rowCount() == 12
    win.apps_filter.setText("netflix")
    assert win.apps_table.rowCount() == 1
    assert "RAM total" in win.resources.toPlainText()
    assert "adb devices -l" in win.log_view.toPlainText()
    out = win.on_export(str(tmp_path / "informe.html"))
    assert out and (tmp_path / "informe.html").exists()


def test_threaded_detect(qtbot):
    w = MainWindow(runner=demo.demo_runner(), synchronous=False)
    qtbot.addWidget(w)
    w.on_detect()
    qtbot.waitUntil(lambda: len(w.devices) == 2, timeout=5000)
    qtbot.waitUntil(lambda: w.btn_detect.isEnabled(), timeout=5000)


def test_connect_requires_ip(win):
    win.on_connect()
    assert "IP" in win.status.text()
