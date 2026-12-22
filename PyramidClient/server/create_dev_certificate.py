"""Create a local-only CA/server certificate. Rebuild the debug APK afterwards.

Requires Python cryptography on the development computer; no Android dependency.
Private keys stay in ignored .local/ and are never packaged in the APK.
"""
from pathlib import Path
from datetime import datetime, timedelta, timezone
import argparse
import ipaddress
from cryptography import x509
from cryptography.x509.oid import NameOID, ExtendedKeyUsageOID
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa

parser = argparse.ArgumentParser(description='Create a development HTTPS certificate.')
parser.add_argument('--lan-ip', type=ipaddress.IPv4Address, help='IPv4 address of the computer on Wi-Fi')
args = parser.parse_args()
root = Path(__file__).resolve().parent
local = root / '.local'
local.mkdir(exist_ok=True)
# Создаём локальный центр сертификации и его самоподписанный сертификат.
key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, 'Mobile Lab Local Development CA')])
now = datetime.now(timezone.utc)
ca = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
      .serial_number(x509.random_serial_number()).not_valid_before(now - timedelta(days=1))
      .not_valid_after(now + timedelta(days=365))
      .add_extension(x509.BasicConstraints(ca=True, path_length=0), critical=True)
      .add_extension(x509.KeyUsage(False, False, False, False, False, True, True, False, False), critical=True)
      .sign(key, hashes.SHA256()))
# Включаем localhost и, при необходимости, IP компьютера в сертификат.
names = [x509.DNSName('localhost'), x509.IPAddress(ipaddress.ip_address('127.0.0.1'))]
if args.lan_ip:
    names.append(x509.IPAddress(args.lan_ip))
server_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
server_name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, 'localhost')])
server = (x509.CertificateBuilder().subject_name(server_name).issuer_name(name)
          .public_key(server_key.public_key()).serial_number(x509.random_serial_number())
          .not_valid_before(now - timedelta(days=1)).not_valid_after(now + timedelta(days=365))
          .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
          .add_extension(x509.SubjectAlternativeName(names), critical=False)
          .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]), critical=False)
          .sign(key, hashes.SHA256()))
# Сохраняет закрытый ключ сервера в формате PEM.
def write_key(path, value):
    path.write_bytes(value.private_bytes(serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
# Сохраняем ключ сервера, сертификаты и публичный CA для debug-сборки.
write_key(local / 'server-key.pem', server_key)
(local / 'server.pem').write_bytes(server.public_bytes(serialization.Encoding.PEM))
ca_bytes = ca.public_bytes(serialization.Encoding.PEM)
(local / 'ca.pem').write_bytes(ca_bytes)
# Разрешаем локальный CA для localhost и выбранного IP в обеих debug-сборках.
domains = '        <domain includeSubdomains="false">localhost</domain>\n'
if args.lan_ip:
    domains += f'        <domain includeSubdomains="false">{args.lan_ip}</domain>\n'
network_config = (
    '<?xml version="1.0" encoding="utf-8"?>\n'
    '<network-security-config>\n'
    '    <base-config cleartextTrafficPermitted="false">\n'
    '        <trust-anchors><certificates src="system" /></trust-anchors>\n'
    '    </base-config>\n'
    '    <domain-config cleartextTrafficPermitted="false">\n'
    + domains +
    '        <trust-anchors><certificates src="@raw/lab_ca" /></trust-anchors>\n'
    '    </domain-config>\n'
    '</network-security-config>\n')
for project in (root.parent, root.parent.parent / 'PyramidHybrid'):
    resources = project / 'app/src/debug/res'
    (resources / 'raw').mkdir(parents=True, exist_ok=True)
    (resources / 'raw/lab_ca.pem').write_bytes(ca_bytes)
    (resources / 'xml').mkdir(parents=True, exist_ok=True)
    (resources / 'xml/debug_network_security.xml').write_text(network_config, encoding='utf-8')

# WebView открывает встроенную страницу с того же HTTPS-адреса, что и PHP.
# Переопределяем адрес только в debug-сборке; AJAX использует относительный /solve.php.
hybrid_values = root.parent.parent / 'PyramidHybrid/app/src/debug/res/values'
hybrid_values.mkdir(parents=True, exist_ok=True)
host = str(args.lan_ip) if args.lan_ip else 'localhost'
(hybrid_values / 'dev_endpoint.xml').write_text(
    '<?xml version="1.0" encoding="utf-8"?>\n'
    '<resources>\n'
    f'    <string name="page_url" translatable="false">https://{host}:8443/lab5/index.html</string>\n'
    '</resources>\n', encoding='utf-8')
if args.lan_ip:
    print(f'Wi-Fi endpoint: https://{args.lan_ip}:8443/solve.php')
# Закрытый ключ CA не сохраняется; повторный запуск создаёт новый CA.
print('Created shared debug certificate and Lab 5 endpoint. Rebuild both debug APKs.')
