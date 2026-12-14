"""Lista blanca de comandos ADB permitidos.

Toda llamada a ADB pasa por ``validate``. Si el comando no coincide exactamente con
una forma de solo lectura conocida, se rechaza con ``ReadOnlyViolation`` antes de
llegar a ``subprocess``. No hay modo de desactivar esta protección en v0.1.
"""

from __future__ import annotations

import re
from typing import Sequence

# Caracteres que podrían encadenar comandos en el shell remoto del dispositivo.
_FORBIDDEN_CHARS = set(";|&<>`$\\\n\r\t\"'*?(){}[]!#~")

_SERIAL_RE = re.compile(r"^[A-Za-z0-9._:\-]{1,64}$")
_HOSTPORT_RE = re.compile(r"^(\d{1,3}\.){3}\d{1,3}(:\d{1,5})?$")
_PROP_RE = re.compile(r"^[a-z0-9_.\-]{1,96}$")
_SETTING_KEY_RE = re.compile(r"^[a-z0-9_]{1,64}$")

ALLOWED_PROPS_PREFIXES = ("ro.", "persist.sys.locale", "sys.boot_completed")
ALLOWED_SETTINGS_KEYS = {
    "global": {"window_animation_scale", "transition_animation_scale", "animator_duration_scale"},
}
ALLOWED_PM_FLAGS = {"-s", "-3", "-d", "-e", "-f"}
ALLOWED_CAT_FILES = {"/proc/meminfo"}
ALLOWED_DF_TARGETS = {"/data", "/system", "/cache", "/sdcard"}


class ReadOnlyViolation(PermissionError):
    """Se intentó ejecutar un comando que no está en la lista blanca de lectura."""


def _check_tokens(tokens: Sequence[str]) -> None:
    for tok in tokens:
        if not isinstance(tok, str) or tok == "":
            raise ReadOnlyViolation(f"Argumento no válido: {tok!r}")
        bad = _FORBIDDEN_CHARS.intersection(tok)
        if bad:
            raise ReadOnlyViolation(f"Carácter prohibido {sorted(bad)} en {tok!r}")


def _validate_shell(cmd: Sequence[str]) -> None:
    if not cmd:
        raise ReadOnlyViolation("Comando shell vacío")
    head, rest = cmd[0], list(cmd[1:])

    if head == "getprop":
        if not rest:
            return
        if len(rest) == 1 and _PROP_RE.match(rest[0]) and rest[0].startswith(ALLOWED_PROPS_PREFIXES):
            return
        raise ReadOnlyViolation(f"getprop no permitido: {rest}")

    if head == "cat":
        if len(rest) == 1 and rest[0] in ALLOWED_CAT_FILES:
            return
        raise ReadOnlyViolation(f"cat no permitido: {rest}")

    if head == "df":
        if all(r in ALLOWED_DF_TARGETS for r in rest):
            return
        raise ReadOnlyViolation(f"df no permitido: {rest}")

    if head == "pm":
        if len(rest) >= 2 and rest[0] == "list" and rest[1] == "packages":
            flags = rest[2:]
            if all(f in ALLOWED_PM_FLAGS for f in flags) and len(set(flags)) == len(flags):
                return
        raise ReadOnlyViolation(f"pm no permitido (solo 'pm list packages'): {rest}")

    if head == "settings":
        if len(rest) == 3 and rest[0] == "get":
            ns, key = rest[1], rest[2]
            if ns in ALLOWED_SETTINGS_KEYS and _SETTING_KEY_RE.match(key) and key in ALLOWED_SETTINGS_KEYS[ns]:
                return
        raise ReadOnlyViolation(f"settings no permitido (solo 'settings get'): {rest}")

    if head == "wm":
        if len(rest) == 1 and rest[0] in {"size", "density"}:
            return
        raise ReadOnlyViolation(f"wm no permitido (solo lectura sin argumentos): {rest}")

    raise ReadOnlyViolation(f"Comando shell fuera de la lista blanca: {head}")


def validate(args: Sequence[str]) -> None:
    """Valida la lista de argumentos que irá detrás del ejecutable ``adb``.

    Formas permitidas:
      * ``version``
      * ``devices -l``
      * ``connect <ip[:puerto]>`` (operación local del PC, no escribe en el dispositivo)
      * ``-s <serie> shell <comando de lectura>``
    """
    args = list(args)
    _check_tokens(args)
    if args == ["version"] or args == ["devices", "-l"]:
        return
    if len(args) == 2 and args[0] == "connect" and _HOSTPORT_RE.match(args[1]):
        return
    if len(args) >= 4 and args[0] == "-s" and args[2] == "shell":
        if not _SERIAL_RE.match(args[1]):
            raise ReadOnlyViolation(f"Número de serie no válido: {args[1]!r}")
        _validate_shell(args[3:])
        return
    raise ReadOnlyViolation(f"Comando ADB no permitido en modo solo lectura: {' '.join(args)}")


def is_allowed(args: Sequence[str]) -> bool:
    try:
        validate(args)
        return True
    except ReadOnlyViolation:
        return False
