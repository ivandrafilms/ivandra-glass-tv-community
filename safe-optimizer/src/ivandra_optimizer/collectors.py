"""Recogida de datos (inventario, RAM, almacenamiento, animaciones). Solo lectura."""

from __future__ import annotations

import re
from dataclasses import asdict, dataclass, field
from typing import Dict, List, Optional

from .adb import AdbError, Runner
from .protection import protection_for

# ----------------------------------------------------------------------------- inventario


@dataclass
class Package:
    name: str
    path: str = ""
    system: bool = False
    disabled: bool = False
    protected: bool = False
    protection_reason: str = ""


def parse_pm_list(output: str) -> Dict[str, str]:
    """Devuelve {paquete: ruta} a partir de 'pm list packages [-f]'."""
    pkgs: Dict[str, str] = {}
    for line in output.splitlines():
        line = line.strip()
        if not line.startswith("package:"):
            continue
        body = line[len("package:"):]
        if "=" in body and body.startswith("/"):
            path, name = body.rsplit("=", 1)
        else:
            path, name = "", body
        if name:
            pkgs[name] = path
    return pkgs


def collect_inventory(runner: Runner, serial: str) -> List[Package]:
    base = ["-s", serial, "shell", "pm", "list", "packages"]
    all_pkgs = parse_pm_list(runner.run(base + ["-f"]))
    system = set(parse_pm_list(runner.run(base + ["-s"])))
    disabled = set(parse_pm_list(runner.run(base + ["-d"])))
    out: List[Package] = []
    for name in sorted(all_pkgs):
        prot, why = protection_for(name)
        out.append(
            Package(
                name=name,
                path=all_pkgs[name],
                system=name in system,
                disabled=name in disabled,
                protected=prot,
                protection_reason=why,
            )
        )
    return out


# ----------------------------------------------------------------------------- memoria


@dataclass
class MemoryInfo:
    total_kb: int = 0
    free_kb: int = 0
    available_kb: int = 0
    cached_kb: int = 0
    swap_total_kb: int = 0
    swap_free_kb: int = 0

    @property
    def used_pct(self) -> float:
        if not self.total_kb:
            return 0.0
        return round(100.0 * (self.total_kb - self.available_kb) / self.total_kb, 1)

    def to_dict(self) -> dict:
        d = asdict(self)
        d["used_pct"] = self.used_pct
        return d


def parse_meminfo(output: str) -> MemoryInfo:
    vals: Dict[str, int] = {}
    for line in output.splitlines():
        m = re.match(r"^(\w+):\s+(\d+)\s*kB", line.strip())
        if m:
            vals[m.group(1)] = int(m.group(2))
    mi = MemoryInfo(
        total_kb=vals.get("MemTotal", 0),
        free_kb=vals.get("MemFree", 0),
        cached_kb=vals.get("Cached", 0),
        swap_total_kb=vals.get("SwapTotal", 0),
        swap_free_kb=vals.get("SwapFree", 0),
    )
    # Kernels antiguos pueden no tener MemAvailable: estimación conservadora.
    mi.available_kb = vals.get("MemAvailable", mi.free_kb + vals.get("Buffers", 0) + mi.cached_kb)
    return mi


def collect_memory(runner: Runner, serial: str) -> MemoryInfo:
    return parse_meminfo(runner.run(["-s", serial, "shell", "cat", "/proc/meminfo"]))


# ----------------------------------------------------------------------------- almacenamiento


@dataclass
class Mount:
    filesystem: str
    mountpoint: str
    size_kb: int
    used_kb: int
    avail_kb: int

    @property
    def used_pct(self) -> float:
        return round(100.0 * self.used_kb / self.size_kb, 1) if self.size_kb else 0.0

    def to_dict(self) -> dict:
        d = asdict(self)
        d["used_pct"] = self.used_pct
        return d


_UNITS = {"": 1, "K": 1, "M": 1024, "G": 1024 ** 2, "T": 1024 ** 3}


def _to_kb(token: str, default_unit_kb: float = 1.0) -> int:
    m = re.match(r"^(\d+(?:[.,]\d+)?)([KMGT]?)i?B?$", token.strip(), re.I)
    if not m:
        raise ValueError(token)
    num = float(m.group(1).replace(",", "."))
    unit = m.group(2).upper()
    if unit:
        return int(round(num * _UNITS[unit]))
    return int(round(num * default_unit_kb))


def parse_df(output: str) -> List[Mount]:
    """Admite el formato toybox (1K-blocks … Mounted on) y el toolbox antiguo
    (Filesystem Size Used Free Blksize con sufijos K/M/G)."""
    lines = [l for l in output.splitlines() if l.strip()]
    if not lines:
        return []
    header = lines[0].lower()
    mounts: List[Mount] = []
    toolbox = "blksize" in header
    block_unit = 1.0
    m = re.search(r"(\d+)k-blocks", header)
    if m:
        block_unit = int(m.group(1))
    elif "512-blocks" in header:
        block_unit = 0.5
    for line in lines[1:]:
        parts = line.split()
        try:
            if toolbox:
                # /data  5.4G  1.2G  4.2G  4096
                if len(parts) < 4:
                    continue
                mp, size, used, free = parts[0], parts[1], parts[2], parts[3]
                mounts.append(Mount(mp, mp, _to_kb(size), _to_kb(used), _to_kb(free)))
            else:
                # Filesystem 1K-blocks Used Available Use% Mounted on
                if len(parts) < 6:
                    continue
                fs, size, used, avail, mp = parts[0], parts[1], parts[2], parts[3], parts[-1]
                mounts.append(
                    Mount(fs, mp, _to_kb(size, block_unit), _to_kb(used, block_unit), _to_kb(avail, block_unit))
                )
        except ValueError:
            continue
    return mounts


def collect_storage(runner: Runner, serial: str) -> List[Mount]:
    out = runner.run(["-s", serial, "shell", "df", "/data", "/system", "/cache"])
    wanted = {"/data", "/system", "/cache"}
    mounts = parse_df(out)
    return [m for m in mounts if m.mountpoint in wanted] or mounts


def collect_shared_storage(runner: Runner, serial: str) -> List[Mount]:
    """Almacenamiento compartido (/sdcard), aparte para que un fallo no afecte al resto."""
    out = runner.run(["-s", serial, "shell", "df", "/sdcard"])
    return parse_df(out)


# ----------------------------------------------------------------------------- animaciones

ANIMATION_KEYS = ["window_animation_scale", "transition_animation_scale", "animator_duration_scale"]


def parse_scale(raw: str) -> Optional[float]:
    raw = (raw or "").strip()
    if raw in ("", "null"):
        return None  # sin valor guardado: Android usa 1.0 por defecto
    try:
        return float(raw)
    except ValueError:
        return None


def collect_animations(runner: Runner, serial: str) -> Dict[str, Optional[float]]:
    return {
        k: parse_scale(runner.run(["-s", serial, "shell", "settings", "get", "global", k]))
        for k in ANIMATION_KEYS
    }


# ----------------------------------------------------------------------------- pantalla


def collect_display(runner: Runner, serial: str) -> Dict[str, str]:
    res: Dict[str, str] = {}
    for what in ("size", "density"):
        try:
            txt = runner.run(["-s", serial, "shell", "wm", what]).strip()
        except AdbError:
            txt = ""
        res[what] = txt.splitlines()[-1].split(":", 1)[-1].strip() if txt else ""
    return res
