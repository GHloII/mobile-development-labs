# Lab 5: Hybrid pyramid calculator

Variant 5, group 433. The Java activity hosts a WebView and an author dialog.
The bundled HTML form and CSS adapt to light/dark mode and screen orientation.
JavaScript validates the dimensions, sends an asynchronous HTTPS POST, and
renders the JSON answer from the [Lab 4 PHP service](../PyramidClient/server/solve.php).
The Android project uses framework APIs and has no external runtime libraries.

## Run on an emulator

1. Start the local HTTPS service following [Lab 4 setup](../PyramidClient/README.md).
2. Start an API 30+ AVD and run `adb reverse tcp:8443 tcp:8443`.
3. Open this directory in Android Studio and run the debug `app` configuration.
   The default page origin is `https://localhost:8443`. The page itself is read
   from APK assets. Its same-origin request to `/solve.php` reaches the server.

The debug build trusts the same localhost development CA as Lab 4. If you
regenerate that CA, copy the new public `lab_ca.pem` to this project's
`app/src/debug/res/raw/` and rebuild. A release deployment requires a server
with a system-trusted certificate. Set the `page_url` Android string to that
HTTPS origin with the `/lab5/index.html` path and deploy `solve.php` at the
origin's root.

```powershell
.\gradlew.bat :app:assembleDebug :app:lintDebug --no-daemon
```

With the debug APK built, the local service running and one Pixel 8a AVD
connected, run `python scripts/verify_emulator.py` from this directory. The
script clears Lab 5's emulator data and changes the emulator theme and rotation.
It writes the results and screenshots under `app/build/verification/`.

Report: [Lab 5 report](../reports/lab5-report.docx).
