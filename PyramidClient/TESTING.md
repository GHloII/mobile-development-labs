# Lab 4 verification

Run from the project directory after building and starting the local HTTPS/PHP
server as documented in README. Use one disposable emulator.

```
python server/verify_service.py
python scripts/verify_emulator.py
```

The server script verifies the real TLS certificate against the generated CA and
checks four known answers and twelve invalid protocol/input cases. Results are
written to ignored `app/build/verification/service-results.json`.

The Android script installs the debug APK, fills fields through ADB/UI Automator,
checks actual PHP answers, empty/zero/oversized dimensions, HTTP URL and query
rejection, TLS failure, HTTP error, malformed JSON, read timeout, rotation during
a request, retry, all theme/orientation combinations and author information.
It temporarily runs a separate localhost HTTPS fixture for error responses only.
Screenshots, fresh XML hierarchies and `ui-results.json` are saved in that directory.

## Manual checks for network and server availability

Use an active network and confirm the sample `6, 6, 4` returns `96` and `48`.

1. In the server control window click **Остановить**, then repeat the calculation.
   Expect **Сервер недоступен** and an empty result. Click **Запустить** and
   repeat. The result should return, and the PHP and HTTPS requests should be
   visible in the window.
2. With the server running, enable airplane mode and turn Wi-Fi off. Repeat the
   calculation. Expect **Нет подключения к сети** immediately and no new request
   in the server log. Restore the network and retry. Airplane mode with a
   connected Wi-Fi network should still permit a request.

## Previous verification environment

Environment: Windows, Pixel_8a AVD, Android 17 / API 37, x86_64; PHP 8.4.27.
Build/lint command: `gradlew.bat :app:assembleDebug :app:lintDebug --no-daemon`.
Android Lint has no errors; warnings are not claimed absent. No physical phone or
public production server was tested. The default server requires the local process
and ADB reverse. A missing server or ADB reverse shows a server availability error.
