import pytest

from ivandra_optimizer.readonly_guard import ReadOnlyViolation, is_allowed, validate

S = "G070VM1234567890"

ALLOWED = [
    ["version"],
    ["devices", "-l"],
    ["connect", "192.168.1.40:5555"],
    ["connect", "192.168.1.40"],
    ["-s", S, "shell", "getprop"],
    ["-s", S, "shell", "getprop", "ro.product.model"],
    ["-s", S, "shell", "cat", "/proc/meminfo"],
    ["-s", S, "shell", "df", "/data", "/system", "/cache"],
    ["-s", S, "shell", "pm", "list", "packages"],
    ["-s", S, "shell", "pm", "list", "packages", "-f"],
    ["-s", S, "shell", "pm", "list", "packages", "-s"],
    ["-s", S, "shell", "pm", "list", "packages", "-d"],
    ["-s", S, "shell", "settings", "get", "global", "window_animation_scale"],
    ["-s", S, "shell", "wm", "size"],
    ["-s", "192.168.1.40:5555", "shell", "wm", "density"],
]

BLOCKED = [
    # escritura sobre paquetes
    ["-s", S, "shell", "pm", "disable-user", "--user", "0", "com.amazon.tv.launcher"],
    ["-s", S, "shell", "pm", "uninstall", "-k", "--user", "0", "com.amazon.x"],
    ["-s", S, "shell", "pm", "hide", "com.amazon.x"],
    ["-s", S, "shell", "pm", "clear", "com.amazon.x"],
    ["-s", S, "shell", "pm", "grant", "a", "b"],
    ["-s", S, "shell", "cmd", "package", "install-existing", "x"],
    # ajustes
    ["-s", S, "shell", "settings", "put", "global", "window_animation_scale", "0.5"],
    ["-s", S, "shell", "settings", "delete", "global", "window_animation_scale"],
    ["-s", S, "shell", "settings", "get", "secure", "enabled_accessibility_services"],
    ["-s", S, "shell", "settings", "get", "global", "private_dns_mode"],
    ["-s", S, "shell", "wm", "size", "1280x720"],
    ["-s", S, "shell", "wm", "density", "240"],
    ["-s", S, "shell", "setprop", "persist.x", "1"],
    ["-s", S, "shell", "appops", "set", "x", "RUN_IN_BACKGROUND", "ignore"],
    ["-s", S, "shell", "cmd", "appops", "set", "x", "y", "z"],
    ["-s", S, "shell", "am", "force-stop", "x"],
    ["-s", S, "shell", "am", "start", "-n", "x/.y"],
    ["-s", S, "shell", "content", "insert", "--uri", "x"],
    ["-s", S, "shell", "rm", "-rf", "/sdcard"],
    ["-s", S, "shell", "reboot"],
    ["-s", S, "shell", "svc", "wifi", "disable"],
    ["-s", S, "shell", "iptables", "-A", "OUTPUT"],
    ["-s", S, "shell", "cat", "/data/system/packages.xml"],
    ["-s", S, "shell", "getprop", "net.dns1"],
    # inyección
    ["-s", S, "shell", "getprop", "ro.product.model;reboot"],
    ["-s", S, "shell", "pm", "list", "packages", "|", "sh"],
    ["-s", S, "shell", "cat", "/proc/meminfo", "&&", "reboot"],
    ["-s", S, "shell", "df", "/data", ">", "/sdcard/x"],
    ["-s", S, "shell", "cat", "/proc/meminfo`reboot`"],
    ["-s", S, "shell", "cat", "$(reboot)"],
    ["-s", S, "shell", "pm list packages"],  # un solo token con espacios
    ["-s", "bad;serial", "shell", "getprop"],
    # adb de alto nivel
    ["install", "app.apk"],
    ["uninstall", "com.x"],
    ["push", "a", "/sdcard/a"],
    ["pull", "/data/x", "x"],
    ["reboot"],
    ["root"],
    ["remount"],
    ["disable-verity"],
    ["tcpip", "5555"],
    ["shell", "getprop"],  # sin -s: dispositivo ambiguo
    ["-s", S, "install", "x.apk"],
    ["-s", S, "shell"],
    ["connect", "evil.example.com:5555"],
    [],
]


@pytest.mark.parametrize("args", ALLOWED)
def test_allowed(args):
    validate(args)
    assert is_allowed(args)


@pytest.mark.parametrize("args", BLOCKED)
def test_blocked(args):
    with pytest.raises(ReadOnlyViolation):
        validate(args)
    assert not is_allowed(args)


def test_no_write_shapes_whitelisted_by_accident():
    """Ninguna palabra de escritura conocida aparece en una forma permitida."""
    write_words = {"put", "disable", "disable-user", "uninstall", "install", "hide", "clear",
                   "reboot", "rm", "setprop", "force-stop", "start", "push", "insert", "delete"}
    for args in ALLOWED:
        assert not write_words.intersection(args), args
