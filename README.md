# IVANDRA Glass TV Community

**Android TV launcher · Fire TV Stick 4K (1st generation) · Developer preview**

[Castellano](README.es.md) · [Try the demo](#try-the-photo-exchange) · [Build and test](CONTRIBUTING.md) · [Privacy](docs/PRIVACY.md)

Pin up to six apps, set a personal wallpaper and let the controls hide after 45 seconds. The first remote gesture brings the controls back without launching an app. Open Glass TV like any other app. Amazon Home stays in place.

![Android test render with a clock and six synthetic app shortcuts over a landscape](android/evidence/ui07/main-api28.png)

*Automated Android render with sample apps and a synthetic background. The target Fire TV hardware still needs a hands-on test.*

## Try the photo exchange

From the repository root, use Python 3.12 in a fresh virtual environment. The demo needs Pillow. It runs locally without Qt, a TV, ADB or a personal photo.

```bash
python -m pip install "Pillow>=10"
python tools/demo.py
```

The demo creates a sample image, frames it at 1920 × 1080 and packages it in a temporary directory. Look for these four results.

| Step | Expected result | Meaning |
| --- | --- | --- |
| Desktop | `IMPORT_PENDING_ACK` | Preparing an image leaves delivery unconfirmed. |
| Reference validator | `ACCEPTED` | The package passes the offline checks. |
| Simulated receipt | `VERIFIED_ACCEPTED` | The simulated receipt matches this transfer. |
| Changed JPEG | `HASH_MISMATCH` | A one-byte change is detected even if file size stays the same. |

The demo removes its temporary files. It does not install software on a TV or test an actual transfer.

## What is in this repository?

| Component | Purpose |
| --- | --- |
| [Android launcher](android/) | Browse apps, organise favourites with a long press on OK, adjust the dock and preview a wallpaper. |
| [Windows assistant](windows-assistant/) | Frame one photo in 16:9 and create a local JPEG and manifest. Transfer is manual. |
| [Photo Exchange](photo-contract/) | Validate packages and receipts against version 0.2.0. Python and Android share 68 test cases. |
| [Safe Optimizer](safe-optimizer/) | Optional read-only diagnostic tool. Its demo uses simulated devices. |

## Hardware status

The target is the first-generation Fire TV Stick 4K (AFTMM, API 25). Automated checks run without physical hardware. The most useful next test is whether the Fire OS folder picker can be operated entirely with the remote. Remote focus, photo confirmation, receipt export and reopening the app after sleep need physical verification. On-device framing controls are unfinished. Use the desktop assistant to frame the picture.

If you can reproduce a problem, include your model, OS version and the shortest possible steps. Use the [report template](.github/ISSUE_TEMPLATE/bug.md) and synthetic images. Please keep device reports and personal files private.

## Licensing

The original code in this repository is available under the [MIT License](LICENSE). Third-party components retain their own licenses. See [dependencies and attribution](docs/THIRD_PARTY.md) before distributing builds.
