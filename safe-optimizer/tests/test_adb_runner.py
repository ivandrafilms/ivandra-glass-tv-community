import subprocess

import pytest

from ivandra_optimizer.adb import AdbRunner, FakeRunner
from ivandra_optimizer.readonly_guard import ReadOnlyViolation


def test_blocked_command_never_reaches_subprocess(monkeypatch):
    called = []
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: called.append(a))
    r = AdbRunner(adb_path="/fake/adb")
    with pytest.raises(ReadOnlyViolation):
        r.run(["-s", "X123", "shell", "pm", "disable-user", "com.amazon.tv.launcher"])
    assert called == []
    assert r.log[-1].blocked


def test_allowed_command_uses_list_and_no_shell(monkeypatch):
    seen = {}

    class P:
        returncode = 0
        stdout = "List of devices attached\n"
        stderr = ""

    def fake_run(cmd, **kw):
        seen["cmd"] = cmd
        seen["kw"] = kw
        return P()

    monkeypatch.setattr(subprocess, "run", fake_run)
    r = AdbRunner(adb_path="/fake/adb")
    assert r.run(["devices", "-l"]).startswith("List of devices")
    assert seen["cmd"] == ["/fake/adb", "devices", "-l"]
    assert seen["kw"]["shell"] is False
    assert r.log[-1].returncode == 0


def test_fake_runner_also_enforces_guard():
    f = FakeRunner({})
    with pytest.raises(ReadOnlyViolation):
        f.run(["-s", "X", "shell", "settings", "put", "global", "window_animation_scale", "0.5"])
