# IVANDRA Glass TV for Android

Developer preview `0.1.0-alpha-c08`. Build from the project root on Linux with JDK 17, Android SDK 34 and Build Tools 34.0.0.

```bash
cd android
bash ./gradlew --no-daemon :launcher:assembleDebug :launcher:testDebugUnitTest :launcher:lintDebug
```

The debug APK is written under `launcher/build/outputs/apk/debug/`. Test reports are in `launcher/build/reports/`. Debug builds from different environments may have different signing certificates. Check signatures before any in-place upgrade.

The launcher is started manually. It does not take over the Home button. Long-press OK in the catalogue to select up to six favourites. Wallpaper import uses a system folder picker, a local preview and explicit confirmation. The first-generation Fire TV Stick 4K and its document picker still need physical testing.

[Shared test cases](launcher/src/test/resources/shared/photo-exchange-fixtures-v0.2.0/) · [Build notes](../CONTRIBUTING.md) · [MIT license](LICENSE)
