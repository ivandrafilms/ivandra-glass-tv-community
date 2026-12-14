from ivandra_optimizer.demo import AFTMM_SERIAL, XIAOMI_SERIAL, demo_runner
from ivandra_optimizer.device import (
    Verdict,
    classify,
    detect,
    mask_serial,
    parse_devices,
    parse_getprop,
    targets,
)


def test_parse_devices_states():
    out = """List of devices attached
* daemon started successfully
ABC123\tdevice product:mantis model:AFTMM device:mantis transport_id:3
192.168.1.9:5555\tunauthorized transport_id:4
DEF\toffline
"""
    d = parse_devices(out)
    assert [x.serial for x in d] == ["ABC123", "192.168.1.9:5555", "DEF"]
    assert d[0].attrs["model"] == "AFTMM"
    assert d[1].state == "unauthorized"


def test_classify():
    assert classify({"ro.product.model": "AFTMM", "ro.product.device": "mantis", "ro.serialno": "G070VM1"})[0] == Verdict.TARGET
    assert classify({"ro.product.model": "AFTMM", "ro.product.device": "otro"})[0] == Verdict.SUSPICIOUS
    assert classify({"ro.product.model": "AFTKM", "ro.product.device": "mantis"})[0] == Verdict.SUSPICIOUS
    assert classify({"ro.product.model": "AFTMA475B1", "ro.product.device": "kara"})[0] == Verdict.OTHER
    assert classify({})[0] == Verdict.OTHER


def test_detect_distinguishes_stick_from_xiaomi():
    devs = detect(demo_runner())
    by = {d.serial: d for d in devs}
    assert by[AFTMM_SERIAL].verdict == Verdict.TARGET
    assert by[XIAOMI_SERIAL].verdict == Verdict.OTHER
    assert [d.serial for d in targets(devs)] == [AFTMM_SERIAL]


def test_detect_unauthorized_not_queried():
    from ivandra_optimizer.adb import FakeRunner

    r = FakeRunner({"devices -l": "List of devices attached\nXYZ unauthorized\n"})
    devs = detect(r)
    assert devs[0].verdict == Verdict.UNAVAILABLE
    assert len(r.log) == 1  # no se envió getprop


def test_getprop_parse_and_mask():
    p = parse_getprop("[ro.a]: [1]\n[ro.b]: []\nbasura\n")
    assert p == {"ro.a": "1", "ro.b": ""}
    assert mask_serial("G070VM1234567890") == "************7890"
    assert mask_serial("192.168.1.9:5555") == "192.168.1.9:5555"
