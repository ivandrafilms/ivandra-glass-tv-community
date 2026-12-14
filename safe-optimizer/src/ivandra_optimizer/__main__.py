"""Punto de entrada. Sin argumentos abre la interfaz; con --cli genera el informe por consola."""

from __future__ import annotations

import argparse
import sys

from . import APP_NAME, __version__


def _ensure_streams() -> None:
    """En el .exe con --windowed, sys.stdout/stderr son None: print() fallaría."""
    import os

    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w", encoding="utf-8")
    if sys.stderr is None:
        sys.stderr = open(os.devnull, "w", encoding="utf-8")


def main(argv=None) -> int:
    _ensure_streams()
    p = argparse.ArgumentParser(prog="ivandra-safe-optimizer", description=f"{APP_NAME} (solo lectura)")
    p.add_argument("--cli", action="store_true", help="modo consola, sin interfaz")
    p.add_argument("--demo", action="store_true", help="usar datos simulados (sin ADB)")
    p.add_argument("--serial", help="número de serie del AFTMM si hay varios")
    p.add_argument("--connect", help="IP[:puerto] para 'adb connect' antes de detectar")
    p.add_argument("--out", help="ruta del informe (.json, .html o .txt)")
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    a = p.parse_args(argv)

    if not a.cli:
        from .gui.main_window import run_gui

        return run_gui(demo=a.demo)

    from .adb import AdbError, AdbRunner
    from .analysis import analyze
    from .demo import demo_runner
    from .device import detect, targets
    from .report import export, to_text

    runner = demo_runner() if a.demo else AdbRunner()
    try:
        if a.connect:
            print(runner.run(["connect", a.connect]).strip())
        devs = detect(runner)
    except AdbError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    for d in devs:
        print(f"- {d.label}: {d.reason}")
    cands = [d for d in targets(devs) if not a.serial or d.serial == a.serial]
    if len(cands) != 1:
        print(
            "No hay exactamente un AFTMM identificado"
            + (" con esa serie." if a.serial else "; usa --serial."),
            file=sys.stderr,
        )
        return 3
    res = analyze(runner, cands[0])
    if a.out:
        print(f"Informe guardado en {export(res, a.out)}")
    else:
        print(to_text(res))
    return 0


if __name__ == "__main__":
    sys.exit(main())
