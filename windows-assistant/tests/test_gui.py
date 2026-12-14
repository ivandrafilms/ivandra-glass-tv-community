import hashlib
import json

import pytest

pytest.importorskip("PySide6")
from PySide6.QtCore import QPoint, QPointF, Qt  # noqa: E402

from ivandra_assistant.gui.app import AssistantWindow  # noqa: E402
from ivandra_assistant.gui.style import QSS  # noqa: E402
from ivandra_photo_contract.validator import receipt_for, validate_dir  # noqa: E402

from synthetic import save, scene  # noqa: E402


@pytest.fixture
def win(qtbot, qapp, tmp_path):
    qapp.setStyleSheet(QSS)
    w = AssistantWindow(home=tmp_path / "home")
    qtbot.addWidget(w)
    w.show()
    return w


def _sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def test_full_flow_landscape(win, qtbot, tmp_path):
    src = save(scene(3200, 2000), tmp_path / "h.jpg")
    before = _sha(src)
    assert win.stack.currentIndex() == 0
    assert win.load_photo(src) and win.stack.currentIndex() == 1
    assert not win.portrait_ok.isVisible() and win.confirm_btn.isEnabled()
    qtbot.waitUntil(lambda: win.tv.pixmap() is not None and not win.tv.pixmap().isNull())
    win.confirm_framing()
    assert win.stack.currentIndex() == 2
    qtbot.mouseClick(win.create_btn, Qt.MouseButton.LeftButton)
    assert win.stack.currentIndex() == 2 and "✓ Validador oficial" in win.checks_list.text()
    assert not win.back_to_frame.isEnabled() and win.create_btn.text() == "Ver estado"
    qtbot.mouseClick(win.create_btn, Qt.MouseButton.LeftButton)
    assert win.stack.currentIndex() == 3
    e = win.current_entry()
    assert e["status"] == "IMPORT_PENDING_ACK"
    assert "confirmada" not in win.pill.text().lower() and "NO está importada" in win.status_explain.text()
    assert win.code_label.text() == e["correlationCode"]
    assert _sha(src) == before
    assert validate_dir(win.home / "paquetes" / e["transferId"]).status == "ACCEPTED"


def test_portrait_requires_ack_and_back_cancel(win, qtbot, tmp_path):
    src = save(scene(2000, 3000), tmp_path / "v.jpg")
    win.load_photo(src)
    assert win.portrait_ok.isVisible() and not win.confirm_btn.isEnabled()
    assert "personas" in win.warn_text.text()
    win.confirm_framing()
    assert win.stack.currentIndex() == 1
    win.portrait_ok.setChecked(True)
    assert win.confirm_btn.isEnabled()
    win.confirm_framing()
    assert win.stack.currentIndex() == 2
    win.back_to_frame.click()
    assert win.stack.currentIndex() == 1
    win.cancel()
    assert win.stack.currentIndex() == 0 and win.source is None
    assert not (win.home / "paquetes").exists()
    win.load_photo(src)
    assert not win.portrait_ok.isChecked()


def test_keyboard_mouse_and_wheel_framing(win, qtbot, tmp_path):
    win.load_photo(save(scene(2000, 3000), tmp_path / "v.png", fmt="PNG"))
    f0 = win.framer.framing
    qtbot.keyClick(win.framer, Qt.Key.Key_Down)
    assert win.framer.framing.cy > f0.cy
    qtbot.keyClick(win.framer, Qt.Key.Key_Up, Qt.KeyboardModifier.ShiftModifier)
    qtbot.keyClick(win.framer, Qt.Key.Key_Plus)
    assert win.framer.framing.zoom > 1
    qtbot.keyClick(win.framer, Qt.Key.Key_C)
    assert win.framer.framing.zoom == 1
    cr = win.framer.crop_rect().center().toPoint()
    qtbot.mousePress(win.framer, Qt.MouseButton.LeftButton, pos=cr)
    qtbot.mouseMove(win.framer, cr + QPoint(0, 60))
    qtbot.mouseRelease(win.framer, Qt.MouseButton.LeftButton, pos=cr + QPoint(0, 60))
    assert win.framer.framing.cy > 0.5
    assert "Se ve el" in win.kept_label.text()


def test_framing_used_for_final_package(win, qtbot, tmp_path):
    win.load_photo(save(scene(2000, 3000), tmp_path / "v.png", fmt="PNG"))
    win.framer.set_framing(win.framer.framing.moved(0, -1))  # arriba del todo
    win.portrait_ok.setChecked(True)
    win.confirm_framing()
    win.create_package()
    from PIL import Image
    tid = win.current_entry()["transferId"]
    with Image.open(win.home / "paquetes" / tid / "photo-1.jpg") as im:
        assert min(im.resize((192, 108)).getpixel((96, 25))) > 190  # círculo blanco superior visible


def test_receipt_and_manual_in_gui(win, qtbot, tmp_path):
    win.load_photo(save(scene(1920, 1080), tmp_path / "a.jpg"))
    win.confirm_framing()
    win.create_package()
    win.create_package()
    tid = win.current_entry()["transferId"]
    win.manual_report()
    assert win.current_entry()["status"] == "MANUAL_REPORTED_NO_MACHINE_ACK"
    assert "sin recibo" in win.pill.text().lower()
    bad = tmp_path / "bad.json"
    bad.write_text("{}")
    win.load_receipt(bad)
    assert win.current_entry()["status"] == "ACK_INVALID"
    good = tmp_path / "receipt.json"
    good.write_text(json.dumps(receipt_for(validate_dir(win.home / "paquetes" / tid))))
    win.load_receipt(good)
    assert win.current_entry()["status"] == "VERIFIED_ACCEPTED"
    assert "confirmada" in win.pill.text().lower() and not win.manual_btn.isEnabled()


def test_bad_file_shows_error_and_stays(win, tmp_path):
    p = tmp_path / "x.jpg"
    p.write_bytes(b"no")
    assert not win.load_photo(p)
    assert win.stack.currentIndex() == 0 and "No puedo abrir" in win.choose_error.text()


def test_history_lists_previous_entries(win, tmp_path):
    for i in range(2):
        win.load_photo(save(scene(1920, 1080, seed=i), tmp_path / f"{i}.jpg"))
        win.confirm_framing()
        win.create_package()
        win.create_package()
    assert win.history.count() == 2


def test_corrupt_ledger_blocks_without_overwriting(qtbot, tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    (home / "envios.json").write_text("{roto")
    w = AssistantWindow(home=home)
    qtbot.addWidget(w)
    assert not w.load_photo(save(scene(1920, 1080), tmp_path / "a.jpg"))
    assert (home / "envios.json").read_text() == "{roto"


def test_no_adb_process_or_network_imports():
    import ast
    from pathlib import Path

    import ivandra_assistant
    banned = {"subprocess", "socket", "urllib", "requests", "http", "ftplib", "ssl", "asyncio"}
    for py in Path(ivandra_assistant.__file__).parent.rglob("*.py"):
        tree = ast.parse(py.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom):
                names = [node.module or ""]
            else:
                continue
            for n in names:
                assert n.split(".")[0] not in banned and "adb" not in n.lower(), (py.name, n)
            if isinstance(node, ast.ImportFrom):
                assert "QtNetwork" not in (node.module or ""), py.name
        assert "os.system" not in py.read_text(encoding="utf-8") and "Popen" not in py.read_text(encoding="utf-8")


def test_selftest_passes(tmp_path, qapp):
    from ivandra_assistant.cli import main
    out = tmp_path / "selftest.json"
    assert main(["selftest", "--out", str(out)]) == 0
    rep = json.loads(out.read_text(encoding="utf-8"))
    assert rep["ok"] and len(rep["resultados"]) == 5


def test_selftest_subprocess_exits_cleanly(tmp_path):
    """Regresión: la destrucción de la ventana no debe abortar el proceso (lambdas + PySide6)."""
    import os
    import subprocess
    import sys
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    env = dict(os.environ, QT_QPA_PLATFORM="offscreen",
               PYTHONPATH=os.pathsep.join([str(root / "src"), str(root.parent / "photo-contract" / "src")]))
    out = tmp_path / "st.json"
    r = subprocess.run([sys.executable, "-m", "ivandra_assistant.cli", "selftest", "--out", str(out)],
                       env=env, capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr[-2000:]
    assert "shared QObject was deleted" not in r.stderr


def test_gui_has_no_lambda_slots():
    import ast
    from pathlib import Path
    import ivandra_assistant.gui as g
    for py in Path(g.__file__).parent.glob("*.py"):
        assert not any(isinstance(n, ast.Lambda) for n in ast.walk(ast.parse(py.read_text(encoding="utf-8")))), py.name
