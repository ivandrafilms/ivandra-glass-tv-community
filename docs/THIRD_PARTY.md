# Dependencies and attribution

This source tree includes the Gradle wrapper in `android/gradle/wrapper` and the Gradle launch scripts. Gradle is distributed under [Apache License 2.0](licenses/Apache-2.0.txt). The wrapper downloads the distribution declared in [gradle-wrapper.properties](../android/gradle/wrapper/gradle-wrapper.properties).

Android builds use the Android SDK, Android Gradle Plugin, JUnit and Robolectric. The Python components use Pillow, jsonschema and Qt for Python (PySide6). Windows packaging also uses PyInstaller. The [Windows lock file](../windows-assistant/packaging/requirements-win64.lock) identifies the packages used to build the assistant. These projects retain their own licenses. Review notices and redistribution terms for all bundled components before shipping an executable.

The [device research notes](../safe-optimizer/docs/REFERENCIA_DUMBTV.md) credit dumbtv as a reference. The illustrative launcher image is from an Android test with generated app entries.
