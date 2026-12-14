"""Datos simulados de un AFTMM y de la tele Xiaomi para pruebas y modo demostración."""

from __future__ import annotations

from .adb import FakeRunner

AFTMM_SERIAL = "G070VM1234567890"
XIAOMI_SERIAL = "192.168.1.50:5555"

AFTMM_GETPROP = """[ro.product.model]: [AFTMM]
[ro.product.device]: [mantis]
[ro.product.manufacturer]: [Amazon]
[ro.product.name]: [mantis]
[ro.build.version.release]: [7.1.2]
[ro.build.version.sdk]: [25]
[ro.build.version.name]: [Fire OS 6.7.1.1 (PS7311/5117)]
[ro.build.display.id]: [PS7311/5117]
[ro.build.version.incremental]: [5117]
[ro.product.cpu.abi]: [armeabi-v7a]
[ro.serialno]: [G070VM1234567890]
"""

XIAOMI_GETPROP = """[ro.product.model]: [AFTMA475B1]
[ro.product.device]: [kara]
[ro.product.manufacturer]: [Xiaomi]
[ro.build.version.release]: [11]
[ro.build.version.sdk]: [30]
[ro.build.version.name]: [Fire OS 8.1.1.1]
"""

PM_ALL = """package:/system/priv-app/com.amazon.tv.launcher/com.amazon.tv.launcher.apk=com.amazon.tv.launcher
package:/system/priv-app/com.amazon.tv.settings.v2/com.amazon.tv.settings.v2.apk=com.amazon.tv.settings.v2
package:/system/app/com.amazon.firebat/com.amazon.firebat.apk=com.amazon.firebat
package:/system/app/com.amazon.bueller.photos/com.amazon.bueller.photos.apk=com.amazon.bueller.photos
package:/system/priv-app/com.amazon.device.software.ota/com.amazon.device.software.ota.apk=com.amazon.device.software.ota
package:/system/app/Bluetooth/Bluetooth.apk=com.android.bluetooth
package:/system/app/com.amazon.tv.csapp/com.amazon.tv.csapp.apk=com.amazon.tv.csapp
package:/system/app/com.amazon.tv.ffs/com.amazon.tv.ffs.apk=com.amazon.tv.ffs
package:/system/priv-app/DocumentsUI/DocumentsUI.apk=com.android.documentsui
package:/data/app/com.netflix.ninja-1/base.apk=com.netflix.ninja
package:/data/app/com.amazon.firetv.youtube-1/base.apk=com.amazon.firetv.youtube
package:/data/app/com.spotify.tv.android-1/base.apk=com.spotify.tv.android
"""

PM_SYSTEM = "\n".join(
    "package:" + p
    for p in [
        "com.amazon.tv.launcher",
        "com.amazon.tv.settings.v2",
        "com.amazon.firebat",
        "com.amazon.bueller.photos",
        "com.amazon.device.software.ota",
        "com.android.bluetooth",
        "com.amazon.tv.csapp",
        "com.amazon.tv.ffs",
        "com.android.documentsui",
    ]
)

PM_DISABLED = "package:com.amazon.tv.csapp\n"

MEMINFO = """MemTotal:        1771356 kB
MemFree:          102344 kB
MemAvailable:     498212 kB
Buffers:           12345 kB
Cached:           401234 kB
SwapCached:         1024 kB
SwapTotal:        524284 kB
SwapFree:         301212 kB
"""

DF_TOYBOX = """Filesystem            1K-blocks    Used Available Use% Mounted on
/dev/block/dm-1         5160576 2312344   2848232  45% /data
/dev/block/mmcblk0p15   1290112 1254012     36100  98% /system
/dev/block/mmcblk0p16    253920    1024    252896   1% /cache
"""

DF_SDCARD = """Filesystem            1K-blocks    Used Available Use% Mounted on
/data/media             5160576 2312344   2848232  45% /storage/emulated
"""

DF_TOOLBOX = """Filesystem               Size     Used     Free   Blksize
/data                    4.9G     2.2G     2.7G   4096
/system                  1.2G     1.2G    35.2M   4096
/cache                 247.9M     1.0M   246.9M   4096
"""


def _shell(serial: str, *cmd: str) -> str:
    return " ".join(["-s", serial, "shell", *cmd])


def aftmm_responses(serial: str = AFTMM_SERIAL) -> dict:
    return {
        _shell(serial, "getprop"): AFTMM_GETPROP,
        _shell(serial, "pm", "list", "packages", "-f"): PM_ALL,
        _shell(serial, "pm", "list", "packages", "-s"): PM_SYSTEM,
        _shell(serial, "pm", "list", "packages", "-d"): PM_DISABLED,
        _shell(serial, "cat", "/proc/meminfo"): MEMINFO,
        _shell(serial, "df", "/data", "/system", "/cache"): DF_TOYBOX,
        _shell(serial, "settings", "get", "global", "window_animation_scale"): "1.0\n",
        _shell(serial, "settings", "get", "global", "transition_animation_scale"): "1.0\n",
        _shell(serial, "settings", "get", "global", "animator_duration_scale"): "null\n",
        _shell(serial, "df", "/sdcard"): DF_SDCARD,
        _shell(serial, "wm", "size"): "Physical size: 1920x1080\n",
        _shell(serial, "wm", "density"): "Physical density: 320\n",
    }


def demo_runner(include_xiaomi: bool = True) -> FakeRunner:
    devices = "List of devices attached\n"
    devices += f"{AFTMM_SERIAL}       device product:mantis model:AFTMM device:mantis transport_id:1\n"
    resp = aftmm_responses()
    if include_xiaomi:
        devices += f"{XIAOMI_SERIAL}      device product:kara model:AFTMA475B1 device:kara transport_id:2\n"
        resp[_shell(XIAOMI_SERIAL, "getprop")] = XIAOMI_GETPROP
    resp["devices -l"] = devices
    resp["version"] = "Android Debug Bridge version 1.0.41 (simulado)\n"
    return FakeRunner(resp)
