# PyInstaller · IVANDRA Asistente v0.3 (Windows 10/11 x64, portable onedir, sin instalador ni admin)
# Uso (desde windows-assistant/):  python -m PyInstaller --noconfirm --clean packaging/ivandra-asistente.spec
#
# Qué se empaqueta, para que el PC final NO necesite Python:
#   · intérprete CPython 3.12 (python312.dll + biblioteca estándar) y runtime MSVC que aporta PyInstaller;
#   · PySide6-Essentials/shiboken6 con los plugins Qt (platforms/qwindows, qoffscreen, styles, imageformats);
#   · Pillow (con libjpeg, zlib y littlecms2) y jsonschema (+ referencing/jsonschema_specifications);
#   · el validador oficial ivandra_photo_contract (Photo Exchange 0.2.0, SIN cambios) y los dos
#     esquemas JSON de Dirección (bytes originales) en la carpeta «schemas».
# La CI comprueba después que todo está dentro (verify_dist.ps1) y ejecuta la autocomprobación con
# un PATH sin Python.
import os

ROOT = os.path.abspath(os.path.join(SPECPATH, ".."))          # windows-assistant/
CONTRACT = os.path.abspath(os.path.join(ROOT, "..", "photo-contract"))

a = Analysis(
    [os.path.join(ROOT, "packaging", "launcher.py")],
    pathex=[os.path.join(ROOT, "src"), os.path.join(CONTRACT, "src")],
    datas=[
        # Bytes ORIGINALES de Dirección (ver packaging/direccion-schemas/PROCEDENCIA.md).
        (os.path.join(ROOT, "packaging", "direccion-schemas", "photo-manifest-v0.2.0.schema.json"), "schemas"),
        (os.path.join(ROOT, "packaging", "direccion-schemas", "photo-receipt-v0.2.0.schema.json"), "schemas"),
    ],
    hiddenimports=[
        "ivandra_photo_contract.validator",
        "ivandra_assistant.selftest",
        "jsonschema",
        "PIL.ImageCms",
    ],
    excludes=["PySide6.QtNetwork", "PySide6.QtQml", "PySide6.QtQuick", "tkinter",
              "pytest", "pytestqt", "_pytest"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="IVANDRA-Asistente",
          console=False, upx=False)
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name="IVANDRA-Asistente")
