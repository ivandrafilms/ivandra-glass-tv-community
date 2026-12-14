# Contributing to IVANDRA Glass TV

Use English or Spanish. Start with a small example that somebody else can reproduce.
For photo handling, use the generated examples in `photo-contract`. Keep personal images, paths, device IDs and raw reports out of the repository and issue tracker.

## Reproduce the checks

Use a fresh Python 3.12 environment. The following commands run from the project root in Bash on Linux. With a graphical desktop you may omit the two Qt variables.

```bash
python -m pip install -r photo-contract/requirements-dev.txt PySide6-Essentials pytest-qt
export QT_QPA_PLATFORM=offscreen PYTEST_QT_API=pyside6
python tools/demo.py
(cd photo-contract && python -m pytest -q)
(cd windows-assistant && python -m pytest -q tests)
(cd safe-optimizer && python -m pytest -q)
```

The Windows packaging workflow checks the portable executable on a second Windows runner. The three real directory-lock tests need Windows. An offscreen test cannot verify the TV remote.

For Android use JDK 17, Android SDK 34 and Build Tools 34.0.0 on Linux. Run from the repository root.

```bash
cd android
bash ./gradlew --no-daemon :launcher:assembleDebug :launcher:testDebugUnitTest :launcher:lintDebug
```

Inspect the reports in `launcher/build/reports`. Use a consistent signing key for upgrades. A debug APK from a different build may have a different signature.

## Before opening a pull request

- Describe the user-visible change, the checks you ran and what hardware you actually used.
- Keep window management, remote navigation and offline import independent of network services.
- Preserve explicit photo confirmation. A matching code alone cannot confirm an import.
- Keep the diagnostic tool read-only. Use simulated devices in automated tests.
- For a format change, test the Python and Android readers against the same examples. Keep invalid examples invalid.

## Cómo colaborar

Puedes abrir una incidencia en castellano. Indica el componente, la versión, el síntoma y los pasos para reproducirlo con una imagen sintética. Distingue las pruebas en un televisor real de las simulaciones. Si corriges un fallo, incluye una prueba que lo reproduzca. No adjuntes informes sin revisar, paquetes con fotografías ni datos del dispositivo.
