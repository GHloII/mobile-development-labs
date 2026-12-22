"""Verify the Lab 5 APK on a running Pixel 8a AVD with the Lab 4 server."""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import json
import os
import re
import ssl
import subprocess
import threading
import time
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "app/build/verification"
PACKAGE = "g433_v5.lab5"
SDK = Path(os.environ.get("ANDROID_SDK_ROOT") or os.environ.get("ANDROID_HOME")
           or Path.home() / "AppData/Local/Android/Sdk")
ADB = SDK / "platform-tools" / ("adb.exe" if os.name == "nt" else "adb")
CHECKS = []


# Выполняет команду ADB и возвращает её текстовый вывод.
def adb(*args):
    return subprocess.check_output([str(ADB), *args], stderr=subprocess.STDOUT,
                                   timeout=40).decode("utf-8", "replace")


# Возвращает свежую иерархию экрана из UI Automator.
def hierarchy():
    response = adb("shell", "uiautomator", "dump", "/sdcard/lab5.xml")
    if "dumped to:" not in response:
        raise RuntimeError(response)
    return ET.fromstring(adb("shell", "cat", "/sdcard/lab5.xml"))


# Ищет элемент в иерархии по идентификатору.
def node(tree, key):
    return next((item for item in tree.iter("node")
                 if item.get("resource-id") in (key, PACKAGE + ":id/" + key)), None)


# Преобразует границы элемента в четыре числовые координаты.
def bounds(item):
    return tuple(map(int, re.findall(r"\d+", item.get("bounds"))))


# Находит элемент на экране и эмулирует нажатие.
def tap(key):
    for _ in range(5):
        tree = hierarchy()
        item = node(tree, key)
        if item is not None and item.get("enabled") == "true":
            x1, y1, x2, y2 = bounds(item)
            if y2 - y1 >= 25:
                adb("shell", "input", "tap", str((x1+x2)//2), str((y1+y2)//2))
                return
        # A short swipe exposes clipped controls in either orientation.
        adb("shell", "input", "swipe", "370", "910", "370", "430", "260")
    raise AssertionError("Unavailable control: " + key)


# Заменяет текст в указанном поле.
def fill(key, value):
    tap(key)
    adb("shell", "input", "keycombination", "113", "29")
    adb("shell", "input", "keyevent", "67")
    if value:
        adb("shell", "input", "text", value)
    adb("shell", "input", "keyevent", "4")


# Читает текст статуса калькулятора.
def status():
    for _ in range(4):
        tree = hierarchy()
        item = node(tree, "status")
        if item is not None:
            return item.get("text")
        adb("shell", "input", "swipe", "450", "900", "450", "380", "300")
    raise AssertionError("Result panel is absent")


# Нажимает кнопку расчёта и читает состояние интерфейса.
def calculate():
    tap("calculate")
    return status()


# Проверяет условие и записывает результат успешной проверки.
def check(condition, message):
    assert condition, message
    CHECKS.append(message)
    print("PASS " + message, flush=True)


# Сохраняет снимок экрана устройства.
def screenshot(name):
    data = subprocess.check_output([str(ADB), "exec-out", "screencap", "-p"])
    (OUT / (name + ".png")).write_bytes(data)


# Проверяет, что оба ожидаемых значения видны на экране.
def answer(surface, volume):
    tree = hierarchy()
    visible = {field.get("text").replace("\u00a0", "").replace("\u202f", "")
               for field in tree.iter("node") if bounds(field)[3] - bounds(field)[1] > 20}
    return surface in visible and volume in visible


# Имитирует ошибки HTTP и JSON, а также задержку ответа для проверки клиента.
class FailureFixture(BaseHTTPRequestHandler):
    mode = "http"

    # Возвращает ошибочный ответ или задержку для проверки клиента.
    def do_POST(self):
        self.rfile.read(int(self.headers.get("Content-Length", "0")))
        if self.mode == "timeout":
            time.sleep(10)
        self.send_response(503 if self.mode == "http" else 200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        try:
            self.wfile.write(b"{broken")
        except OSError:
            pass

    # Отключает журнал запросов тестового сервера.
    def log_message(self, format, *args):
        pass


# Запускает сценарии проверки приложения и сохраняет результаты.
def main():
    # Готовим каталог результатов и отдельный сервер для тестовых ошибок.
    OUT.mkdir(parents=True, exist_ok=True)
    results = OUT / "ui-results.json"
    results.unlink(missing_ok=True)
    certs = ROOT.parent / "PyramidClient/server/.local"
    tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    tls.load_cert_chain(certs / "server.pem", certs / "server-key.pem")
    fixture = ThreadingHTTPServer(("127.0.0.1", 9455), FailureFixture)
    fixture.socket = tls.wrap_socket(fixture.socket, server_side=True)
    threading.Thread(target=fixture.serve_forever, daemon=True).start()
    try:
        adb("install", "-r", str(ROOT / "app/build/outputs/apk/debug/app-debug.apk"))
        adb("shell", "pm", "clear", PACKAGE)
        # Открываем экран без сервера, затем проверяем повторную загрузку по адресу.
        adb("reverse", "tcp:8443", "tcp:8443")
        adb("reverse", "--remove", "tcp:8443")
        adb("shell", "cmd", "window", "user-rotation", "lock", "0")
        adb("shell", "cmd", "uimode", "night", "no")
        adb("shell", "am", "start", "-W", "-n", PACKAGE + "/.MainActivity")
        time.sleep(1)
        for _ in range(8):
            error = node(hierarchy(), "page_error")
            if error is not None and "Сервер недоступен" in error.get("text", ""):
                break
            time.sleep(.5)
        else:
            raise AssertionError("Native connection error is not visible")
        check(node(hierarchy(), "a") is None, "Native server error displayed without connection")
        screenshot("page-load-error")
        adb("reverse", "tcp:8443", "tcp:8443")
        tap("apply_endpoint")
        for _ in range(8):
            control = node(hierarchy(), "calculate")
            if control is not None and control.get("enabled") == "true":
                break
            time.sleep(.5)
        else:
            raise AssertionError("Server-hosted form did not load after retry")
        tree = hierarchy()
        check(node(tree, "a") is not None and node(tree, "page_error") is None,
              "WebView loads form and clears native error after retry")
        # Проверяем пустые поля, контрольные ответы и допустимый диапазон.
        check("Заполните" in calculate(), "Empty form rejected")
        screenshot("empty")
        fill("a", "6")
        check("Заполните" in calculate(), "Incomplete form rejected")
        fill("b", "6")
        fill("h", "4")
        check("выполнен" in calculate() and answer("96", "48"), "PHP square: 96 and 48")
        screenshot("portrait-light")
        fill("b", "8")
        check("выполнен" in calculate() and answer("121,9411255", "64"),
              "PHP rectangle: 121.9411255 and 64")
        screenshot("rectangular")
        fill("b", "6,5")
        check("выполнен" in calculate() and any(n.get("text") == "52" for n in hierarchy().iter("node")),
              "Decimal comma accepted: volume 52")
        fill("b", "x")
        check("десятичной" in calculate(), "Non-numeric input rejected")
        screenshot("format")
        fill("b", "0")
        check("больше 0" in calculate(), "Zero rejected")
        fill("b", "1000001")
        check("больше 0" in calculate(), "Out-of-range dimension rejected")
        screenshot("range")
        fill("b", "6")

        # Перенаправляем запросы на тестовый сервер и проверяем ошибки.
        adb("reverse", "tcp:8443", "tcp:9455")
        check("503" in calculate(), "HTTP 503 shown")
        FailureFixture.mode = "json"
        check("некорректный ответ" in calculate(), "Malformed JSON rejected")
        FailureFixture.mode = "timeout"
        tap("calculate")
        check("отправляется" in status(), "Pending state visible during slow AJAX")
        time.sleep(7)
        check("8 секунд" in status(), "Timeout followed by enabled retry")
        screenshot("timeout")

        # Имитируем недоступность сервера и восстанавливаем соединение.
        adb("reverse", "--remove", "tcp:8443")
        check("недоступен" in calculate(), "Disconnected backend reported")
        adb("reverse", "tcp:8443", "tcp:8443")
        check("выполнен" in calculate() and answer("96", "48"), "Retry succeeds")

        # Проверяем восстановление результата и адаптивную разметку.
        for angle, night, name in (("1", "no", "landscape-light"),
                                   ("1", "yes", "landscape-dark"),
                                   ("0", "yes", "portrait-dark")):
            adb("shell", "cmd", "window", "user-rotation", "lock", angle)
            adb("shell", "cmd", "uimode", "night", night)
            for _ in range(6):
                tree = hierarchy()
                if node(tree, "surface") is not None and node(tree, "result") is not None:
                    break
                time.sleep(.5)
            else:
                raise AssertionError("Result did not restore after configuration change")
            form, result = bounds(node(tree, "dimensions")), bounds(node(tree, "result"))
            positioned = result[0] >= form[2] if angle == "1" else result[1] > form[1]
            button = bounds(node(tree, "calculate"))
            check(positioned and button[3] - button[1] > 40 and answer("96", "48"),
                  name + " preserves result and reflows")
            screenshot(name)

        tap("about")
        check(any("Г.И. Иванов" in item.get("text", "") for item in hierarchy().iter("node")),
              "Author dialog displays group roster")
        screenshot("authors")
        adb("shell", "input", "keyevent", "4")
        adb("shell", "cmd", "uimode", "night", "no")
        results.write_text(json.dumps({"status": "PASS", "checks": CHECKS},
                                      indent=2, ensure_ascii=False), encoding="utf-8")
    finally:
        adb("reverse", "tcp:8443", "tcp:8443")
        fixture.shutdown()
        fixture.server_close()


if __name__ == "__main__":
    main()
