import json

import pytest

from ivandra_optimizer import demo
from ivandra_optimizer.adb import AdbError
from ivandra_optimizer.analysis import NotTargetError, analyze
from ivandra_optimizer.device import detect
from ivandra_optimizer.report import export, to_html, to_json, to_text


def _target_and_runner():
    r = demo.demo_runner()
    devs = detect(r)
    return r, next(d for d in devs if d.serial == demo.AFTMM_SERIAL), devs


def test_analysis_full():
    r, d, _ = _target_and_runner()
    res = analyze(r, d)
    assert res.errors == []
    assert len(res.packages) == 12
    assert res.memory.total_kb > 0
    assert {m.mountpoint for m in res.storage} == {"/data", "/system", "/cache"}
    assert res.display["size"] == "1920x1080"
    assert res.commands_blocked == 0
    assert res.commands_run == 12  # +1 relectura de identidad
    areas = {f.area for f in res.findings}
    assert {"RAM", "Almacenamiento", "Animaciones", "Aplicaciones"} <= areas


def test_analysis_refuses_non_target():
    r, _, devs = _target_and_runner()
    xiaomi = next(d for d in devs if d.serial == demo.XIAOMI_SERIAL)
    n = len(r.log)
    with pytest.raises(NotTargetError):
        analyze(r, xiaomi)
    assert len(r.log) == n  # ni un solo comando enviado a la Xiaomi


def test_analysis_continues_after_partial_error():
    r, d, _ = _target_and_runner()
    r.responses["-s %s shell cat /proc/meminfo" % demo.AFTMM_SERIAL] = AdbError("fallo simulado")
    res = analyze(r, d)
    assert res.memory is None
    assert any("Memoria RAM" in e for e in res.errors)
    assert res.packages


def test_only_readonly_commands_were_sent():
    from ivandra_optimizer.readonly_guard import is_allowed

    r, d, _ = _target_and_runner()
    analyze(r, d)
    assert r.log and all(is_allowed(c.args) and not c.blocked for c in r.log)


def test_report_formats(tmp_path):
    r, d, _ = _target_and_runner()
    res = analyze(r, d)
    data = json.loads(to_json(res))
    assert data["modo"] == "solo_lectura"
    assert data["dispositivo"]["serie"].endswith("7890")
    assert demo.AFTMM_SERIAL not in to_json(res)  # serie completa nunca en el informe
    assert demo.AFTMM_SERIAL not in to_text(res)
    assert demo.AFTMM_SERIAL not in to_html(res)
    assert "ro.serialno" not in data["dispositivo"]["propiedades"]
    for ext in ("json", "html", "txt"):
        p = export(res, tmp_path / f"informe.{ext}")
        assert p.stat().st_size > 200
    assert "MODO SOLO LECTURA" in (tmp_path / "informe.html").read_text(encoding="utf-8")
    with pytest.raises(ValueError):
        export(res, tmp_path / "informe.pdf")


def test_html_escapes_package_names():
    r, d, _ = _target_and_runner()
    res = analyze(r, d)
    res.packages[0].name = "<script>x</script>"
    assert "<script>x" not in to_html(res)


def test_ram_figure_consistent_between_finding_and_report():
    r, d, _ = _target_and_runner()
    res = analyze(r, d)
    txt = to_text(res)
    assert "Disponible 487 MB" in txt and "Memoria disponible: 487 MB" in txt
