# Lab 4 — HTTPS pyramid calculator, variant 5

Java Android client and PHP calculation service. The assignment reuses the lab 1
geometry: a pyramid with its apex above the centre of a rectangular base.
It is regular when `a == b`. The **PHP server** calculates:

`S = a*b + a*hypot(h,b/2) + b*hypot(h,a/2)` and `V = a*b*h/3`.

The Android app only validates, sends a POST, parses JSON and displays the answer.
It has no external runtime dependencies. Java 11 source, min SDK 30, compile/target
37, the repository's Gradle 9.6 / AGP 9.4.1 setup. Both themes and orientations,
system/keyboard insets, resource strings, own vector icon and authors are included.

## Local demonstration

PHP 8.4+ and Python 3 with `cryptography` are needed on the development computer.
Use official PHP binaries: <https://www.php.net/downloads.php?os=windows>.
Python is used only for development TLS setup and the gateway, not by Android.

1. `python server/create_dev_certificate.py` creates a fresh local certificate,
   private server key in ignored `server/.local`, and public debug trust anchors for Labs 4 and 5.
2. Build **after** generating the certificate:
   `.\gradlew.bat :app:assembleDebug :app:lintDebug --no-daemon`.
3. `python server/serve_dev.py --php C:/path/to/php.exe` starts real PHP on host
   loopback 8084 and a TLS gateway on host loopback 8443. Leave it running.
4. `adb reverse tcp:8443 tcp:8443` connects emulator/device localhost to host.
5. Install/run `app/build/outputs/apk/debug/app-debug.apk`, keep the default
   `https://localhost:8443/solve.php`, enter `6, 6, 4`, calculate: `96`, `48`.

The gateway forwards `/solve.php` to PHP and serves the five Lab 5 web resources
from `server/lab5/` via HTTPS.
Nothing is deployed publicly by these steps. Regenerating the certificate requires
rebuilding/reinstalling both debug APKs if both apps are used. Never commit `.local` private keys.

### Start, stop and view logs

Run `python server/serve_dev.py --php C:/path/to/php.exe --gui` to open the local
control window. It requires Python with Tk support. Click **Запустить** to start
both processes and **Остановить** to stop them. The window shows PHP and HTTPS
gateway logs. Closing the window also stops the server. In console mode omit
`--gui`, read the same logs in the terminal and press Ctrl+C to stop.

## Physical Android phone over Wi-Fi (without USB)

Connect the computer to the phone's hotspot. In Windows run `ipconfig` and
find the IPv4 address of the computer's Wi-Fi adapter (for example 192.168.43.100).
Replace the example address below with that actual address.

1. `python -m pip install cryptography`
2. `python server/create_dev_certificate.py --lan-ip 192.168.43.100`
3. Build the debug APK again using `.\gradlew.bat :app:assembleDebug` and install
   the APK on the phone (for example by transferring it over Wi-Fi).
4. `python server/serve_dev.py --php C:/path/to/php.exe --lan-ip 192.168.43.100 --gui`
   and click **Запустить**. Permit inbound TCP 8443 on the hotspot network in the
   computer firewall if required.
5. On the phone enter `https://192.168.43.100:8443/solve.php` in the endpoint
   field and calculate. No ADB reverse is required in this mode.

The certificate script also sets the Lab 5 WebView origin automatically for the
same server. If the computer's address changes, regenerate the certificate with the new IP,
restart the server, rebuild and reinstall the debug APK. The LAN option exposes
the HTTPS gateway on the local network; use it on a trusted network.

## HTTPS and deployment

Cleartext traffic is disabled. No permissive hostname verifier or trust manager is
installed. The **debug** build trusts the local development CA through Android's
`debug-overrides`. The server certificate is valid for `localhost` and the
optional IP supplied when generating the certificate. Hostname checks stay enabled.
The **release** source set contains no extra trust anchor/configuration and uses
normal system certificate trust. For a physical phone, `adb reverse` also works
over USB; otherwise deploy `solve.php` behind Apache/Nginx with a valid publicly
trusted certificate, then enter its HTTPS URL in the app. Deploy only the PHP
endpoint, not the local development scripts/key directory. A public server/account
is not supplied by the coursework repository.

Running the generator again with the same IP reuses a valid compatible
certificate. Older certificates without key identifiers are replaced once.
After any CA change, restart the gateway and rebuild and reinstall both debug
APKs. Use `--renew` only to deliberately replace the CA and server certificate.
Use `python -m pip install -U cryptography` for the generator and verifier.

### Diagnose certificate errors

After generating the certificate and building both debug APKs, run from
`PyramidClient`:

```powershell
python server/verify_certificates.py --lan-ip 10.65.167.137
```

Replace the example address with the actual computer IP. The script checks
the server certificate's validity and SAN and compares the embedded CA in
both APKs with the generated CA. Add `--check-server` while the HTTPS gateway
is running to verify the certificate served by port 8443.

## API

POST `/solve.php`, `Content-Type: application/x-www-form-urlencoded`, fields `a`,
`b`, `h`: finite numbers, `0 < value <= 1000000`. Decimal dot in the protocol;
the app also normalizes a typed decimal comma. Unit choice is consistent with input.

Success: `{"ok":true,"res":{"surface":96,"volume":48}}`.
Errors use JSON with `ok:false` and a code; HTTP 405/415/422 reject invalid methods,
content types or dimensions. Invalid/missing/array/infinite values are rejected
server-side too. Positive results that underflow floating-point storage are rejected.

The app uses an executor with connect/read timeouts of 8 seconds, disables
redirects, caps response size, validates the JSON result and resets its button
after errors. The client checks for an active Android network before sending.
If there is no network, it shows a separate message immediately. If the network
is available and the server cannot be reached, it reports that the server is
unavailable. Rotation saves fields and completed output; an in-flight request is
cancelled and a retry message is shown. It does not silently recalculate locally.

See [test results](TESTING.md) and [report](../reports/lab4-report.docx).
