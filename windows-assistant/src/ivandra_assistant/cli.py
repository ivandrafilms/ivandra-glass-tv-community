"""CLI mínima (pruebas y soporte). Sin ADB ni red.

python -m ivandra_assistant.cli prepare FOTO [--cx 0.5 --cy 0.5 --zoom 1] [--out CARPETA]
python -m ivandra_assistant.cli receipt TRANSFER_ID RECIBO.json
python -m ivandra_assistant.cli manual TRANSFER_ID
python -m ivandra_assistant.cli list
python -m ivandra_assistant.cli selftest --out informe.json [--no-gui]
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .ledger import Ledger, default_base_dir
from .package import build_package
from .prepare import Framing, load_source, prepare


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="ivandra-asistente")
    ap.add_argument("--home", type=Path, default=None, help="carpeta base (por defecto Documentos\\IVANDRA)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("prepare")
    p.add_argument("foto", type=Path)
    p.add_argument("--cx", type=float, default=0.5)
    p.add_argument("--cy", type=float, default=0.5)
    p.add_argument("--zoom", type=float, default=1.0)
    r = sub.add_parser("receipt")
    r.add_argument("transfer_id")
    r.add_argument("recibo", type=Path)
    m = sub.add_parser("manual")
    m.add_argument("transfer_id")
    sub.add_parser("list")
    st = sub.add_parser("selftest", help="autocomprobación del empaquetado (datos sintéticos)")
    st.add_argument("--out", type=Path, required=True)
    st.add_argument("--no-gui", action="store_true")
    a = ap.parse_args(argv)
    if a.cmd == "selftest":
        from .selftest import run
        return run(a.out, gui=not a.no_gui)
    home = a.home or default_base_dir()
    ledger = Ledger(home / "envios.json")
    if a.cmd == "prepare":
        sp = load_source(a.foto)
        for w in sp.warnings:
            print(f"AVISO [{w.level}] {w.text}")
        jpeg, q = prepare(sp, Framing(a.cx, a.cy, a.zoom))
        res = build_package(jpeg, home / "paquetes")
        e = ledger.add_package(res)
        print(f"Paquete: {res.path}\nCódigo de correlación (no confirma nada): {res.correlation_code}\n"
              f"Estado: {Ledger.label(e)}  [{e['status']}]  · calidad JPEG {q}")
    elif a.cmd == "receipt":
        e = ledger.load_receipt(a.transfer_id, a.recibo)
        print(f"{Ledger.label(e)}  [{e['status']}]  {e['history'][-1]['detail']}")
    elif a.cmd == "manual":
        e = ledger.mark_manual(a.transfer_id)
        print(f"{Ledger.label(e)}  [{e['status']}]")
    else:
        for e in ledger.entries:
            print(f"{e['createdAt']}  {e['transferId']}  {e['correlationCode']}  {Ledger.label(e)}")
    return 0


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
