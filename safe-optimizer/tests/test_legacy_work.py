"""Pruebas que sustentan lo reutilizado del legado de Work (Ivandra.Core.psm1) y lo descartado.

Todo con ADB simulado. El módulo PowerShell NO se ejecuta ni se incorpora.
"""

import pytest

from ivandra_optimizer import demo
from ivandra_optimizer.adb import FakeRunner
from ivandra_optimizer.analysis import analyze
from ivandra_optimizer.device import Verdict, classify, detect, parse_getprop
from ivandra_optimizer.identity import fingerprint, firmware_profile, verify_stable
from ivandra_optimizer.readonly_guard import ReadOnlyViolation, validate
from ivandra_optimizer.report import to_dict

S = ["-s", demo.AFTMM_SERIAL]

# Cada operación ADB que aparece en Ivandra.Core.psm1, tal como la construye el módulo.
LEGACY_WRITES = {
    "Set-IvandraAnimation": S + ["shell", "settings", "put", "global", "window_animation_scale", "0.5"],
    "Restore-IvandraAnimation(null)": S + ["shell", "settings", "delete", "global", "window_animation_scale"],
    "Install-IvandraApk": S + ["install", "-r", "ivandra.apk"],
    "Remove-IvandraLauncher": S + ["uninstall", "com.ivandra.glasstv"],
    "Open-IvandraLauncher": S + ["shell", "am", "start", "-W", "-n", "com.ivandra.glasstv/.MainActivity"],
    "Send-IvandraPhotos(stage)": S + ["shell", "mkdir", "-p", "/sdcard/Android/data/com.ivandra.glasstv/files/inbox/abc"],
    "Send-IvandraPhotos(push)": S + ["push", "1.jpg", "/sdcard/Android/data/com.ivandra.glasstv/files/inbox/abc/1.jpg"],
    "Send-IvandraPhotos(commit)": S + ["shell", "if [ ! -e /sdcard/i/ready ]; then mv /sdcard/i/abc /sdcard/i/ready; else exit 1; fi"],
    "Send-IvandraPhotos(pending)": S + ["shell", "if [ -e /sdcard/i/ready ]; then echo pending; fi"],
    "Send-IvandraPhotos(receipt)": S + ["shell", "cat", "/sdcard/Android/data/com.ivandra.glasstv/files/receipt.json"],
    "Get-IvandraPerformance(dumpsys)": S + ["shell", "dumpsys", "meminfo", "com.ivandra.glasstv"],
    "Invoke-AdbRaw(sh -c)": S + ["shell", "sh", "-c", "mv a b"],
}

# Lecturas del legado que Safe Optimizer ya hace (equivalentes) y siguen permitidas.
LEGACY_READS = {
    "Get-IvandraDevices": ["devices", "-l"],
    "Read-IvandraIdentity": S + ["shell", "getprop", "ro.serialno"],
    "Get-IvandraSnapshot(scales)": S + ["shell", "settings", "get", "global", "window_animation_scale"],
    "Get-IvandraSnapshot(pm -f)": S + ["shell", "pm", "list", "packages", "-f"],
    "Get-IvandraSnapshot(pm -d)": S + ["shell", "pm", "list", "packages", "-d"],
    "Get-IvandraSnapshot(meminfo)": S + ["shell", "cat", "/proc/meminfo"],
    "Get-IvandraSnapshot(df)": S + ["shell", "df", "/data"],
}


@pytest.mark.parametrize("name", sorted(LEGACY_WRITES))
def test_every_legacy_write_is_blocked(name):
    with pytest.raises(ReadOnlyViolation):
        validate(LEGACY_WRITES[name])


@pytest.mark.parametrize("name", sorted(LEGACY_READS))
def test_legacy_reads_still_allowed(name):
    validate(LEGACY_READS[name])


def test_fake_runner_records_blocked_legacy_write():
    r = demo.demo_runner()
    with pytest.raises(ReadOnlyViolation):
        r.run(LEGACY_WRITES["Install-IvandraApk"])
    assert r.log[-1].blocked


# --- identidad (idea de Read-IvandraIdentity / Assert-IvandraTarget) -------------------------

def test_empty_physical_serial_is_not_target():
    props = parse_getprop(demo.AFTMM_GETPROP)
    props["ro.serialno"] = ""
    verdict, reason = classify(props)
    assert verdict == Verdict.SUSPICIOUS and "ro.serialno" in reason


def test_identity_stable_on_demo():
    r = demo.demo_runner()
    d = next(x for x in detect(r) if x.verdict == Verdict.TARGET)
    res = analyze(r, d)
    assert res.identity_check.stable and res.identity_check.changed == []
    assert to_dict(res)["identidad_estable"]["stable"] is True


class SwappingRunner(FakeRunner):
    """El mismo serial responde con otro equipo a partir de la segunda lectura de getprop."""

    def __init__(self, responses, swapped_getprop):
        super().__init__(responses)
        self._swapped = swapped_getprop
        self._calls = 0

    def run(self, args):
        out = super().run(args)
        if list(args)[-1:] == ["getprop"] and list(args)[:2] == S:
            self._calls += 1
            if self._calls > 1:
                return self._swapped
        return out


def test_identity_change_mid_report_is_flagged():
    base = demo.demo_runner().responses
    swapped = demo.AFTMM_GETPROP.replace("[G070VM1234567890]", "[G070VM0000009999]")
    r = SwappingRunner(base, swapped)
    d = next(x for x in detect(r) if x.verdict == Verdict.TARGET)
    res = analyze(r, d)
    assert not res.identity_check.stable
    assert res.identity_check.changed == ["ro.serialno"]
    assert any(f.area == "Identidad" and f.level == "importante" for f in res.findings)


def test_identity_reread_failure_counts_as_unstable():
    from ivandra_optimizer.adb import AdbError
    r = demo.demo_runner()
    props = parse_getprop(demo.AFTMM_GETPROP)
    r.responses[" ".join(S + ["shell", "getprop"])] = AdbError("desconectado")
    chk = verify_stable(r, demo.AFTMM_SERIAL, props)
    assert not chk.stable and "desconectado" in chk.error


def test_fingerprint_ignores_ip_and_uses_physical_serial():
    fp = fingerprint(parse_getprop(demo.AFTMM_GETPROP))
    assert fp["ro.serialno"] == demo.AFTMM_SERIAL
    assert all(":" not in v or "." not in v for v in fp.values())


# --- perfil de firmware registrado por Work (informativo) -----------------------------------

def test_firmware_profile_matches_work_record():
    props = {"ro.build.version.release": "7.1.2", "ro.build.version.sdk": "25",
             "ro.build.display.id": "NS6711/5908", "ro.build.version.incremental": "5908"}
    fw = firmware_profile(props)
    assert fw.matches_work_record and fw.mismatches == []


def test_firmware_profile_mismatch_is_warning_not_block():
    r = demo.demo_runner()  # el demo usa PS7311/5117, valores inventados
    d = next(x for x in detect(r) if x.verdict == Verdict.TARGET)
    res = analyze(r, d)
    assert not res.firmware.matches_work_record
    fw_f = [f for f in res.findings if f.area == "Firmware"]
    assert fw_f and fw_f[0].level == "aviso"
    assert res.packages  # el análisis de lectura continúa


def test_firmware_incremental_can_come_from_separate_prop():
    props = {"ro.build.version.release": "7.1.2", "ro.build.version.sdk": "25",
             "ro.build.display.id": "NS6711", "ro.build.version.incremental": "5908"}
    assert firmware_profile(props).matches_work_record
