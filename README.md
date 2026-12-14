# ![IVANDRA Glass TV Community](docs/glass-tv.svg)

<p align="center">
  <a href="README.es.md"><strong>Castellano</strong></a> ·
  <a href="#try-it-without-a-tv">Run the demo</a> ·
  <a href="CONTRIBUTING.md">Build &amp; test</a> ·
  <a href="docs/PRIVACY.md">Privacy</a> ·
  <a href="LICENSE">MIT</a>
</p>

**A quiet launcher for Fire TV Stick 4K.** Pin up to six apps. Leave the remote alone for 45 seconds and the controls fade away. The next press brings them back without opening anything.

![Android test render showing a clock and six sample apps against a twilight landscape](android/evidence/ui07/main-api28.png)

*Developer preview · Android API 28 test render with sample apps and a synthetic landscape. Physical testing on the first-generation Stick is still pending.*

## From a photo to the big screen

1. **Frame it on Windows.** The [desktop assistant](windows-assistant/) lets you check the 16∶9 crop before it creates a fresh 1920 × 1080 JPEG without the original metadata. Your source file stays untouched.
2. **Choose it on the TV.** Move the package manually, open [Glass TV](android/) like any other app and select the folder. Preview the image before confirming. The Android app has no Internet permission. The Home button still opens Amazon Home.
3. **Check the receipt.** Import the TV’s receipt into the assistant to verify the result. A matching short code alone cannot confirm delivery.

## Try it without a TV

See what happens when just one byte of the picture changes. From the project root, use a fresh Python 3.12 virtual environment.

```bash
python -m pip install "Pillow>=10"
python tools/demo.py
```

| Stage | Expected output |
| --- | --- |
| The desktop prepares a sample image and waits for confirmation | `IMPORT_PENDING_ACK` |
| The reference validator checks the package | `ACCEPTED` |
| A simulated receipt matches this transfer | `VERIFIED_ACCEPTED` |
| The validator catches a one-byte edit | `HASH_MISMATCH` |

**The final mismatch is intentional.** Look for `OK` at the end. The demo removes its temporary files and never contacts a device.

## What needs testing

Can you select a local folder using only the Fire TV remote? The main target is the **first-generation Fire TV Stick 4K (AFTMM, API 25)**. Follow the [remote test checklist](docs/REMOTE.md) to check focus, import, receipt export and wake from sleep. For now, frame photos on the desktop.

[Report a bug](https://github.com/ivandrafilms/ivandra-glass-tv-community/issues/new?template=bug.md) in English or Spanish with a synthetic image. Keep personal photos, file paths and device logs private.

## For developers

| Component | Where to start |
| --- | --- |
| [Android launcher](android/) | Long-press OK in the catalogue to pin favourites. Adjust the dock position and opacity. |
| [Windows assistant](windows-assistant/) | Prepare one picture per package and track its receipt locally. |
| [Photo Exchange 0.2.0](photo-contract/) | Compare the Python and Android readers using [68 shared cases](android/launcher/src/test/resources/shared/photo-exchange-fixtures-v0.2.0/). |
| [Safe Optimizer](safe-optimizer/) | Explore optional read-only diagnostics using a simulated device. |

**Automated checks** · [Android build, tests & lint](https://github.com/ivandrafilms/ivandra-glass-tv-community/actions/workflows/build-android.yml) · [Windows & Linux tests and packaging](https://github.com/ivandrafilms/ivandra-glass-tv-community/actions/workflows/build-windows.yml)

Maintained by [@ivandrafilms](https://github.com/ivandrafilms). Original code is [MIT licensed](LICENSE). See [third-party notices](docs/THIRD_PARTY.md) before distributing builds.
