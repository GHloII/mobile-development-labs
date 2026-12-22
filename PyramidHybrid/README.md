# Lab 5: Hybrid pyramid calculator

Variant 5, group 433. The Java activity hosts a WebView and an author dialog.
The server-hosted HTML form and CSS adapt to light/dark mode and screen orientation.
JavaScript validates the dimensions, uses jQuery 3.7.1 for an asynchronous HTTPS POST, and
renders the JSON answer from the [Lab 4 PHP service](../PyramidClient/server/solve.php).
The Android project uses framework APIs and has no external runtime libraries.

## Run on an emulator

1. Start the local HTTPS service following [Lab 4 setup](../PyramidClient/README.md).
2. Start an API 30+ AVD and run `adb reverse tcp:8443 tcp:8443`.
3. Open this directory in Android Studio and run the debug `app` configuration.
   The default page URL is `https://localhost:8443/lab5/index.html`. The server
   delivers HTML, CSS, JS and strings from `PyramidClient/server/lab5/`. Its
   same-origin AJAX request to `/solve.php` reaches the PHP service.

## Run over Wi-Fi (physical phone, no USB)

Use the same PHP/HTTPS server as Lab 4. From the repository root, replace the example
IP below with the computer's actual Wi-Fi IPv4 address (from `ipconfig` on Windows).

1. `python -m pip install cryptography`
2. `python PyramidClient/server/create_dev_certificate.py --lan-ip 10.65.167.137`
3. Build Lab 5's debug APK and install it on the phone. The certificate script
   writes the shared CA, debug trust settings and WebView page origin automatically.
4. `python PyramidClient/server/serve_dev.py --php C:/php/php.exe --lan-ip 10.65.167.137 --gui`
   and click **Запустить**. Permit inbound TCP 8443 on the hotspot network if needed.
5. Open Lab 5. The HTTPS address field contains the generated IP by default.
   To change it, enter the full endpoint (for example
   `https://10.65.167.137:8443/solve.php`) and click **Применить**.
   The address is saved and WebView reloads the server page with the matching origin.
   The server must have a trusted certificate for the selected address.
   For certificate diagnostics see [Lab 4](../PyramidClient/README.md#diagnose-certificate-errors).
   Enter dimensions and calculate.
   Lab 4 can use the same running server and certificate at the same time.

Regenerate the certificate with the current IP and rebuild both debug APKs if
the computer's IP changes. Running the certificate script without `--lan-ip`
restores the localhost setup for ADB reverse. For release builds, use a
system-trusted HTTPS certificate, configure the main `page_url` string and deploy
`solve.php` at the origin's root and all files in `PyramidClient/server/lab5/`
at `/lab5/`.

The `jquery-3.7.1.min.js` file is the full official jQuery build, used under MIT
(https://code.jquery.com/jquery-3.7.1.min.js).

```powershell
.\gradlew.bat :app:assembleDebug :app:lintDebug --no-daemon
```

With the debug APK built, the local service running and one Pixel 8a AVD
connected, run `python scripts/verify_emulator.py` from this directory. The
script clears Lab 5's emulator data and changes the emulator theme and rotation.
For a localhost emulator run, generate the certificate without `--lan-ip` first.
It writes the results and screenshots under `app/build/verification/`.

Report: [Lab 5 report](../reports/lab5-report.docx).
