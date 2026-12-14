"""M2 · Registro local de envíos y comprobación de recibos.

Archivo ``envios.json`` (por defecto en Documentos\\IVANDRA). Guarda, por paquete, los bytes
exactos del manifiesto (≤ 16 KiB) para poder verificar un recibo aunque se borre la carpeta.
No guarda la ruta ni el nombre de la foto original. Escritura atómica (temporal + replace).

Regla: ``IMPORT_PENDING_ACK`` y ``MANUAL_REPORTED_NO_MACHINE_ACK`` NUNCA son importaciones
confirmadas. Solo ``VERIFIED_ACCEPTED`` / ``VERIFIED_ALREADY_ACCEPTED`` lo son, y solo tras
leer un recibo Android real coherente con el manifiesto enviado.
"""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

from ivandra_photo_contract.validator import (
    ACK_INVALID,
    IMPORT_PENDING_ACK,
    MANUAL_REPORTED_NO_MACHINE_ACK,
    RECEIPT_MAX_BYTES,
    VERIFIED_ACCEPTED,
    VERIFIED_ALREADY_ACCEPTED,
    VERIFIED_REJECTED,
    classify_ack,
)

LEDGER_VERSION = 1
CONFIRMED = {VERIFIED_ACCEPTED, VERIFIED_ALREADY_ACCEPTED}

# Texto para la interfaz. Ninguna etiqueta no verificada dice «importada» o «recibida».
STATUS_LABELS: Dict[str, str] = {
    IMPORT_PENDING_ACK: "Preparada · sin confirmación de la TV",
    MANUAL_REPORTED_NO_MACHINE_ACK: "Vista en la TV según tú · sin recibo de la TV",
    ACK_INVALID: "Recibo no válido · sin confirmar",
    VERIFIED_ACCEPTED: "Importación confirmada por recibo de la TV",
    VERIFIED_ALREADY_ACCEPTED: "Ya estaba importada (confirmado por recibo)",
    VERIFIED_REJECTED: "La TV la rechazó (confirmado por recibo)",
}


def default_base_dir() -> Path:
    env = os.environ.get("IVANDRA_HOME")
    if env:
        return Path(env)
    return Path.home() / "Documents" / "IVANDRA"


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


class LedgerError(Exception):
    pass


class Ledger:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.entries: List[dict] = []
        if self.path.exists():
            try:
                data = json.loads(self.path.read_text(encoding="utf-8"))
                if data.get("ledgerVersion") != LEDGER_VERSION or not isinstance(data.get("entries"), list):
                    raise ValueError("versión")
                self.entries = data["entries"]
            except (ValueError, OSError) as exc:
                # Nunca se sobrescribe un registro dañado: el usuario decide.
                raise LedgerError(f"El registro {self.path.name} está dañado y no lo voy a sobrescribir ({exc}).") from None

    # ------------------------------------------------------------------ persistencia
    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps({"ledgerVersion": LEDGER_VERSION, "entries": self.entries},
                             ensure_ascii=False, indent=2) + "\n"
        fd, tmp = tempfile.mkstemp(prefix=".envios-", suffix=".tmp", dir=self.path.parent)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(payload)
                fh.flush()
                os.fsync(fh.fileno())
            os.replace(tmp, self.path)
        except BaseException:
            try:
                os.unlink(tmp)
            except OSError:
                pass
            raise

    # ------------------------------------------------------------------ consultas
    def get(self, transfer_id: str) -> dict:
        for e in self.entries:
            if e["transferId"] == transfer_id:
                return e
        raise LedgerError("Ese envío no está en el registro.")

    @staticmethod
    def label(entry: dict) -> str:
        return STATUS_LABELS[entry["status"]]

    @staticmethod
    def is_confirmed(entry: dict) -> bool:
        return entry["status"] in CONFIRMED

    # ------------------------------------------------------------------ cambios
    def add_package(self, result) -> dict:
        if any(e["transferId"] == result.transfer_id for e in self.entries):
            raise LedgerError("Ese envío ya está registrado.")
        entry = {
            "transferId": result.transfer_id,
            "createdAt": _now(),
            "packageDir": str(result.path),
            "manifest": result.manifest_bytes.decode("ascii"),
            "manifestSha256": result.manifest_sha256,
            "photoSha256": result.photo_sha256,
            "correlationCode": result.correlation_code,
            "status": IMPORT_PENDING_ACK,
            "history": [{"at": _now(), "status": IMPORT_PENDING_ACK, "detail": "paquete preparado y validado en el PC"}],
        }
        self.entries.append(entry)
        self.save()
        return entry

    def _set(self, entry: dict, status: str, detail: str, **extra) -> dict:
        if entry["status"] in CONFIRMED and status not in CONFIRMED:
            entry["history"].append({"at": _now(), "status": entry["status"],
                                     "detail": f"ignorado ({status}): ya estaba confirmado por recibo. {detail}".strip()})
        else:
            entry["status"] = status
            entry["history"].append({"at": _now(), "status": status, "detail": detail, **extra})
        self.save()
        return entry

    def mark_manual(self, transfer_id: str) -> dict:
        e = self.get(transfer_id)
        if e["status"] in CONFIRMED or e["status"] == VERIFIED_REJECTED:
            return self._set(e, e["status"], "aviso manual sin efecto: ya hay recibo")
        return self._set(e, MANUAL_REPORTED_NO_MACHINE_ACK, "el usuario indica que la vio en la TV")

    def load_receipt(self, transfer_id: str, receipt_path: Path) -> dict:
        e = self.get(transfer_id)
        mraw = e["manifest"].encode("ascii")
        if hashlib.sha256(mraw).hexdigest() != e["manifestSha256"]:
            raise LedgerError("El registro de este envío está alterado; no puedo verificar recibos.")
        try:
            with open(receipt_path, "rb") as fh:
                raw = fh.read(RECEIPT_MAX_BYTES + 1)  # nunca más de lo que permite el contrato
        except OSError as exc:
            raise LedgerError(f"No puedo leer el recibo: {exc.strerror}") from None
        ack = classify_ack(mraw, raw)
        return self._set(e, ack.status, ack.detail, receiptSha256=hashlib.sha256(raw).hexdigest(),
                         **({"code": ack.code} if ack.code else {}))
