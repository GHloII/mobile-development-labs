# Mobile Development Labs

Android laboratory projects written in Java.

## Lab 1: Pyramid surface area and volume

Project: [`Calculatingtheparametersofaregularpyramid`](Calculatingtheparametersofaregularpyramid/)

The app reads two base side lengths and a height, validates that all values are positive, and displays the surface area and volume. It models a right pyramid whose apex is above the center of a rectangular base; when the two base sides are equal, the pyramid is regular. The UI supports light and dark themes and portrait and landscape layouts.

Open the project directory in Android Studio (Koala or newer) and run the `app` configuration on an emulator with API 30 or newer. The project uses the included Gradle wrapper. No SDK path, build output, or IDE user state is committed.

## Lab 2: Magnetic field sensor (variant 5)

Project: [`MagneticFieldMonitor`](MagneticFieldMonitor/).

A separate Java application using only the Android framework (no external libraries). It displays live magnetometer X/Y/Z values in microteslas, field magnitude and accuracy, with start/stop and reset controls, a full sensor inventory and author information. Reset reconnects the listener; hardware calibration is controlled by Android. The listener is released while the activity is paused. Both screen orientations and light/dark themes are supported.

Open `MagneticFieldMonitor` in Android Studio (Koala or newer). Use an API 30+ device or an emulator with a magnetometer. The projects have different application IDs and can be installed together.

```powershell
cd MagneticFieldMonitor
.\gradlew.bat :app:assembleDebug :app:lintDebug --no-daemon
```

See [testing instructions and results](MagneticFieldMonitor/TESTING.md).

Report: [Lab 2 report](reports/lab2-report.docx).

## Lab 3: Local document register (variant 5)

Project: [`DocumentRegister`](DocumentRegister/).

A separate Java app for employee memoranda and applications awaiting signature.
It uses SQLite and a locally integrated RecyclerView, supports adding, editing,
deleting records and clearing the database, and sorts documents by date ascending.
Both themes and orientations are supported. See the project README and testing notes.

Report: [Lab 3 report](reports/lab3-report.docx).

## Lab 4: HTTPS pyramid calculator (variant 5)

Project: [`PyramidClient`](PyramidClient/).

Java client with no external runtime dependencies and a real PHP computation
service. The app sends dimensions over HTTPS from a worker thread, validates the
JSON answer and shows surface area and volume. Local TLS server setup, tests,
light/dark themes and portrait/landscape layouts are included. The server runs
locally for demonstration; no public hosting is configured.

Report: [Lab 4 report](reports/lab4-report.docx).

## Lab 5: Hybrid pyramid calculator (variant 5)

Project: [PyramidHybrid](PyramidHybrid/).

A Java activity hosts an adaptive HTML form in WebView. JavaScript sends an
asynchronous HTTPS request and displays the answer from the Lab 4 PHP service.
The local emulator setup is documented in the project README.

Report: [Lab 5 report](reports/lab5-report.docx).
