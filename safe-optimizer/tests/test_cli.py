import json

from ivandra_optimizer.__main__ import main


def test_cli_demo_text(capsys):
    assert main(["--cli", "--demo"]) == 0
    out = capsys.readouterr().out
    assert "no_objetivo" in out and "objetivo" in out
    assert "MODO SOLO LECTURA" in out


def test_cli_demo_json(tmp_path):
    p = tmp_path / "r.json"
    assert main(["--cli", "--demo", "--out", str(p)]) == 0
    assert json.loads(p.read_text(encoding="utf-8"))["dispositivo"]["veredicto"] == "objetivo"


def test_cli_wrong_serial(capsys):
    assert main(["--cli", "--demo", "--serial", "NOEXISTE"]) == 3


def test_cli_survives_missing_stdout(monkeypatch, tmp_path):
    """Simula el .exe --windowed de PyInstaller, donde sys.stdout es None."""
    import sys

    monkeypatch.setattr(sys, "stdout", None)
    monkeypatch.setattr(sys, "stderr", None)
    p = tmp_path / "r.json"
    assert main(["--cli", "--demo", "--out", str(p)]) == 0
    assert p.exists()
