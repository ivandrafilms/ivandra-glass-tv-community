"""Preflight del intercambio de fotos: solo lectura y conclusiones prudentes."""

import json

import pytest

from ivandra_optimizer import demo
from ivandra_optimizer.adb import AdbError, FakeRunner
from ivandra_optimizer.analysis import analyze
from ivandra_optimizer.collectors import Mount, Package, parse_df
from ivandra_optimizer.device import detect
from ivandra_optimizer.photo_preflight import REQUIRED_FREE_KB, evaluate, find_shared_mount
from ivandra_optimizer.readonly_guard import ReadOnlyViolation, is_allowed, validate
from ivandra_optimizer.report import to_dict

S = demo.AFTMM_SERIAL
PROPS = {"ro.build.version.sdk": "25"}


def _pkg(name, disabled=False):
    return Package(name=name, path="", system=True, disabled=disabled)


def _shared(avail_kb):
    return [Mount("/data/media", "/storage/emulated", 5_000_000, 1_000_000, avail_kb)]


def test_df_sdcard_allowed_but_not_other_paths():
    validate(["-s", S, "shell", "df", "/sdcard"])
    for bad in ("/sdcard/IVANDRA", "/data/data", "/sdcard;rm", "/storage/emulated/0"):
        assert not is_allowed(["-s", S, "shell", "df", bad])


@pytest.mark.parametrize(
    "cmd",
    [
        ["-s", S, "push", "a.jpg", "/sdcard/IVANDRA/"],
        ["-s", S, "pull", "/sdcard/x", "."],
        ["-s", S, "shell", "mkdir", "/sdcard/IVANDRA"],
        ["-s", S, "shell", "mv", "/sdcard/a", "/sdcard/b"],
        ["-s", S, "shell", "rm", "-r", "/sdcard/IVANDRA"],
        ["-s", S, "shell", "sha256sum", "/sdcard/x"],
        ["-s", S, "shell", "run-as", "tv.ivandra", "ls"],
    ],
)
def test_transfer_commands_remain_blocked(cmd):
    with pytest.raises(ReadOnlyViolation):
        validate(cmd)


def test_saf_present_and_space_ok():
    pf = evaluate(PROPS, [_pkg("com.android.documentsui")], _shared(REQUIRED_FREE_KB + 1))
    assert pf.api_level == 25
    assert pf.saf_picker == "presente"
    assert pf.shared_space_ok is True


def test_saf_absent():
    pf = evaluate(PROPS, [_pkg("com.amazon.tv.launcher")], _shared(10**7))
    assert pf.saf_picker == "ausente"
    assert any("alternativa" in n for n in pf.notes)


def test_saf_disabled_counts_as_absent():
    pf = evaluate(PROPS, [_pkg("com.android.documentsui", disabled=True)], _shared(10**7))
    assert pf.saf_picker == "ausente"
    assert pf.saf_packages_disabled == ["com.android.documentsui"]


def test_no_inventory_and_no_storage():
    pf = evaluate({}, [], [])
    assert pf.saf_picker == "sin_inventario"
    assert pf.api_level is None
    assert pf.shared_space_ok is None


def test_low_shared_space():
    pf = evaluate(PROPS, [_pkg("com.android.documentsui")], _shared(1024))
    assert pf.shared_space_ok is False


def test_find_shared_mount_ignores_data():
    ms = parse_df(demo.DF_TOYBOX)
    assert find_shared_mount(ms) is None
    assert find_shared_mount(parse_df(demo.DF_SDCARD)).mountpoint == "/storage/emulated"


def test_full_analysis_includes_preflight_and_stays_readonly():
    runner = demo.demo_runner()
    devs = detect(runner)
    target = next(d for d in devs if d.serial == S)
    res = analyze(runner, target)
    assert res.photo_preflight.saf_picker == "presente"
    assert res.photo_preflight.shared_space_ok is True
    assert any(f.area == "Intercambio de fotos" for f in res.findings)
    d = to_dict(res)
    assert d["preflight_fotos"]["api_level"] == 25
    json.dumps(d, ensure_ascii=False)
    assert res.commands_blocked == 0
    for entry in runner.log:
        assert is_allowed(entry.args)


def test_missing_sdcard_df_is_reported_not_fatal():
    resp = demo.aftmm_responses()
    resp[" ".join(["-s", S, "shell", "df", "/sdcard"])] = AdbError("df: /sdcard: No such file")
    resp["devices -l"] = f"{S} device product:mantis model:AFTMM device:mantis\n"
    runner = FakeRunner(resp)
    target = detect(runner)[0]
    res = analyze(runner, target)
    assert res.photo_preflight.shared_free_kb is None
    assert any("compartido" in e.lower() for e in res.errors)
