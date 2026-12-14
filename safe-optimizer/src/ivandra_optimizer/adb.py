"""Ejecución de ADB, siempre a través de la lista blanca de solo lectura."""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, List, Optional, Protocol, Sequence

from .readonly_guard import ReadOnlyViolation, validate


class AdbError(RuntimeError):
    pass


@dataclass
class CommandRecord:
    args: List[str]
    returncode: int
    duration_ms: int
    blocked: bool = False
    error: str = ""


class Runner(Protocol):
    log: List[CommandRecord]

    def run(self, args: Sequence[str]) -> str: ...


def find_adb() -> Optional[str]:
    """Busca adb: variable IVANDRA_ADB, carpeta platform-tools junto al programa, PATH."""
    env = os.environ.get("IVANDRA_ADB")
    if env and Path(env).is_file():
        return env
    exe = "adb.exe" if sys.platform.startswith("win") else "adb"
    base = Path(getattr(sys, "_MEIPASS", Path(sys.argv[0]).resolve().parent))
    for cand in (
        Path(sys.executable).resolve().parent / "platform-tools" / exe,
        base / "platform-tools" / exe,
        Path.cwd() / "platform-tools" / exe,
    ):
        if cand.is_file():
            return str(cand)
    return shutil.which("adb")


@dataclass
class AdbRunner:
    """Ejecuta adb con argumentos en lista (sin shell del PC) tras validar cada llamada."""

    adb_path: Optional[str] = None
    timeout_s: float = 15.0
    log: List[CommandRecord] = field(default_factory=list)
    on_log: Optional[Callable[[CommandRecord], None]] = None

    def __post_init__(self) -> None:
        if self.adb_path is None:
            self.adb_path = find_adb()

    def _record(self, rec: CommandRecord) -> None:
        self.log.append(rec)
        if self.on_log:
            self.on_log(rec)

    def run(self, args: Sequence[str]) -> str:
        args = list(args)
        try:
            validate(args)
        except ReadOnlyViolation as exc:
            self._record(CommandRecord(args, -1, 0, blocked=True, error=str(exc)))
            raise
        if not self.adb_path:
            raise AdbError(
                "No se encuentra adb. Descarga 'SDK Platform-Tools' de Google y coloca la "
                "carpeta platform-tools junto al programa, o define IVANDRA_ADB."
            )
        start = time.monotonic()
        kwargs = {}
        if sys.platform.startswith("win"):
            kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        try:
            proc = subprocess.run(
                [self.adb_path, *args],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=self.timeout_s,
                shell=False,
                **kwargs,
            )
        except subprocess.TimeoutExpired as exc:
            self._record(CommandRecord(args, -2, int((time.monotonic() - start) * 1000), error="timeout"))
            raise AdbError(f"Tiempo agotado: adb {' '.join(args)}") from exc
        except OSError as exc:
            raise AdbError(f"No se pudo ejecutar adb: {exc}") from exc
        dur = int((time.monotonic() - start) * 1000)
        self._record(CommandRecord(args, proc.returncode, dur, error=proc.stderr.strip()[:300]))
        if proc.returncode != 0:
            raise AdbError(f"adb {' '.join(args)} devolvió {proc.returncode}: {proc.stderr.strip()}")
        return proc.stdout


@dataclass
class FakeRunner:
    """Simulador para pruebas y modo demostración. También aplica la lista blanca."""

    responses: dict
    log: List[CommandRecord] = field(default_factory=list)
    on_log: Optional[Callable[[CommandRecord], None]] = None

    def run(self, args: Sequence[str]) -> str:
        args = list(args)
        try:
            validate(args)
        except ReadOnlyViolation as exc:
            rec = CommandRecord(args, -1, 0, blocked=True, error=str(exc))
            self.log.append(rec)
            if self.on_log:
                self.on_log(rec)
            raise
        key = " ".join(args)
        rec = CommandRecord(args, 0, 0)
        self.log.append(rec)
        if self.on_log:
            self.on_log(rec)
        if key in self.responses:
            val = self.responses[key]
            if isinstance(val, Exception):
                raise val
            return val
        # respuesta genérica por comando shell sin serie (útil para varios dispositivos)
        if len(args) >= 4 and args[0] == "-s":
            generic = self.responses.get("*shell " + " ".join(args[3:]))
            if generic is not None:
                if isinstance(generic, dict):
                    return generic.get(args[1], "")
                return generic
        return ""
