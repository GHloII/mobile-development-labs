"""Local HTTPS gateway -> real PHP built-in server on loopback, for lab demonstration.

Usage: python serve_dev.py --php C:/path/php.exe [--gui]
Then: adb reverse tcp:8443 tcp:8443
Not a production web server. Use Apache/Nginx with valid TLS for deployment.
"""
from pathlib import Path
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
import argparse
import ipaddress
from functools import partial
import http.client
import ssl
import subprocess
from threading import Event, Thread

# Запускает PHP и HTTPS-шлюз до сигнала остановки.
def serve(php_path, stop, ready, log, lan_ip=None):
    root = Path(__file__).resolve().parent

    # Обрабатывает HTTPS-запросы и передаёт их локальному PHP-сервису.
    class Gateway(BaseHTTPRequestHandler):
        # Отдаёт разрешённые веб-файлы пятой лабораторной с общего HTTPS-сервера.
        def serve_page(self):
            files = {
                '/lab5/index.html': 'text/html; charset=utf-8',
                '/lab5/style.css': 'text/css; charset=utf-8',
                '/lab5/app.js': 'application/javascript; charset=utf-8',
                '/lab5/jquery-3.7.1.min.js': 'application/javascript; charset=utf-8',
                '/lab5/strings.xml': 'application/xml; charset=utf-8',
            }
            content_type = files.get(self.path)
            if content_type is None:
                self.send_error(404)
                return
            try:
                data = (root / self.path.lstrip('/')).read_bytes()
            except OSError:
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header('Content-Type', content_type)
            self.send_header('Content-Length', str(len(data)))
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.end_headers()
            self.wfile.write(data)

        # Принимает GET веб-страницы и GET к PHP для проверки метода API.
        def do_GET(self):
            if self.path.startswith('/lab5/'):
                self.serve_page()
            else:
                self.forward()

        # Передаёт запрос к PHP и возвращает клиенту его ответ.
        def forward(self):
            # Проверяем путь и допустимый размер тела запроса.
            if self.path != '/solve.php':
                self.send_error(404)
                return
            try:
                length = int(self.headers.get('Content-Length', '0'))
            except ValueError:
                self.send_error(400)
                return
            if length < 0 or length > 1024:
                self.send_error(413)
                return
            # Передаём запрос PHP и возвращаем его HTTP-статус, заголовки и тело.
            connection = http.client.HTTPConnection('127.0.0.1', 8084, timeout=8)
            try:
                body = self.rfile.read(length)
                connection.request(self.command, self.path, body, {
                    'Content-Type': self.headers.get('Content-Type', ''),
                    'Content-Length': str(length)})
                response = connection.getresponse()
                data = response.read(16385)
                self.send_response(response.status)
                for name in ['Content-Type', 'Cache-Control', 'Allow', 'X-Content-Type-Options']:
                    if response.getheader(name): self.send_header(name, response.getheader(name))
                self.send_header('Content-Length', str(len(data)))
                self.end_headers()
                self.wfile.write(data)
            except (OSError, http.client.HTTPException):
                self.send_error(502)
            finally:
                connection.close()
        # Передаёт строки журнала шлюза получателю сообщений.
        def log_message(self, format, *args):
            log('[HTTPS] ' + (format % args))

        # Все поддерживаемые методы проходят через общий обработчик.
        do_POST = forward
        do_PUT = forward
    # Настраиваем TLS с локальным сертификатом и ключом.
    tls = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    tls.minimum_version = ssl.TLSVersion.TLSv1_2
    tls.load_cert_chain(root / '.local/server.pem', root / '.local/server-key.pem')
    # В режиме Wi-Fi шлюз слушает все IPv4-интерфейсы; PHP остаётся локальным.
    bind_address = '0.0.0.0' if lan_ip else '127.0.0.1'
    with ThreadingHTTPServer((bind_address, 8443), Gateway) as server:
        # Выполняем TLS-рукопожатие в потоке запроса, чтобы не мешать остановке.
        server.socket = tls.wrap_socket(server.socket, server_side=True,
                                        do_handshake_on_connect=False)
        # Запускаем PHP и отдельный поток чтения журнала.
        php = subprocess.Popen(
            [php_path, '-S', '127.0.0.1:8084', '-t', str(root)],
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors='replace')
        reader = Thread(target=read_php_log, args=(php, log))
        reader.start()
        try:
            if stop.wait(.5):
                return
            if php.poll() is not None:
                raise RuntimeError('PHP не запустился. Проверьте журнал.')
            # Запускаем HTTPS-шлюз и отслеживаем сигнал остановки или сбой PHP.
            gateway = Thread(target=server.serve_forever)
            gateway.start()
            try:
                ready.set()
                log('[HTTPS] https://localhost:8443/solve.php')
                log('[HTTPS] https://localhost:8443/lab5/index.html')
                if lan_ip:
                    log(f'[HTTPS] Wi-Fi: https://{lan_ip}:8443/solve.php')
                    log(f'[HTTPS] Lab 5: https://{lan_ip}:8443/lab5/index.html')
                while not stop.wait(.25):
                    if php.poll() is not None:
                        raise RuntimeError('Процесс PHP завершился.')
            finally:
                server.shutdown()
                gateway.join()
        finally:
            # Останавливаем PHP и освобождаем ресурсы журнала.
            stop_php(php)
            reader.join()
            php.stdout.close()
            log('Сервер остановлен.')


# Передаёт стандартный вывод и ошибки PHP в общий журнал.
def read_php_log(php, log):
    for line in php.stdout:
        log('[PHP] ' + line.rstrip())


# Завершает дочерний процесс PHP и дожидается освобождения ресурсов.
def stop_php(php):
    if php.poll() is None:
        php.terminate()
        try:
            php.wait(timeout=5)
        except subprocess.TimeoutExpired:
            php.kill()
            php.wait()


# Выбирает режим запуска стенда: консоль или окно управления.
def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--php', required=True)
    parser.add_argument('--gui', action='store_true')
    parser.add_argument('--lan-ip', type=ipaddress.IPv4Address, help='IPv4 address of the computer on Wi-Fi')
    args = parser.parse_args()
    launch = partial(serve, lan_ip=args.lan_ip)
    if args.gui:
        from server_window import show_controls
        show_controls(args.php, launch)
        return
    try:
        launch(args.php, Event(), Event(), console_log)
    except KeyboardInterrupt:
        pass


# Печатает сообщения сервера в консоли сразу после получения.
def console_log(message):
    print(message, flush=True)


if __name__ == '__main__':
    main()
