"""Create a local-only CA/server certificate. Rebuild the debug APK afterwards.

Requires Python cryptography on the development computer; no Android dependency.
Private keys stay in ignored .local/ and are never packaged in the APK.
"""
from pathlib import Path
from datetime import datetime, timedelta, timezone
import argparse
import ssl
import ipaddress
from cryptography import x509
from cryptography.x509.oid import NameOID, ExtendedKeyUsageOID
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa

parser = argparse.ArgumentParser(description='Create a development HTTPS certificate.')
parser.add_argument('--lan-ip', type=ipaddress.IPv4Address, help='IPv4 address of the computer on Wi-Fi')
parser.add_argument('--renew', action='store_true', help='Replace the local CA and certificate')
args = parser.parse_args()
root = Path(__file__).resolve().parent
local = root / '.local'
local.mkdir(exist_ok=True)
# Сохраняет закрытый ключ сервера в формате PEM.
def write_key(path, value):
    path.write_bytes(value.private_bytes(serialization.Encoding.PEM,
        serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))

now = datetime.now(timezone.utc)

# При повторном запуске сохраняем доверие уже установленных приложений.
def existing_ca():
    try:
        data = (local / 'ca.pem').read_bytes()
        ca = x509.load_pem_x509_certificate(data)
        leaf = x509.load_pem_x509_certificate((local / 'server.pem').read_bytes())
        leaf.verify_directly_issued_by(ca)
        ca.extensions.get_extension_for_class(x509.SubjectKeyIdentifier)
        leaf.extensions.get_extension_for_class(x509.AuthorityKeyIdentifier)
        names = leaf.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
        if x509.DNSName('localhost') not in names or (args.lan_ip and x509.IPAddress(args.lan_ip) not in names):
            return None
        for cert in (ca, leaf):
            if not cert.not_valid_before_utc <= now < cert.not_valid_after_utc:
                return None
        # Проверяем соответствие закрытого ключа серверному сертификату.
        ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER).load_cert_chain(
            local / 'server.pem', local / 'server-key.pem')
        return data
    except (FileNotFoundError, x509.ExtensionNotFound):
        return None


ca_bytes = None if args.renew else existing_ca()
if ca_bytes is None:
    # Создаём локальный центр сертификации и его самоподписанный сертификат.
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, 'Mobile Lab Local Development CA')])
    ca = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key())
          .serial_number(x509.random_serial_number()).not_valid_before(now - timedelta(days=1))
          .not_valid_after(now + timedelta(days=365))
          .add_extension(x509.SubjectKeyIdentifier.from_public_key(key.public_key()), critical=False)
          .add_extension(x509.BasicConstraints(ca=True, path_length=0), critical=True)
          .add_extension(x509.KeyUsage(False, False, False, False, False, True, True, False, False), critical=True)
          .sign(key, hashes.SHA256()))
    # Включаем localhost и, при необходимости, IP компьютера в сертификат.
    names = [x509.DNSName('localhost')]
    if args.lan_ip:
        names.append(x509.IPAddress(args.lan_ip))
    server_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    server_name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, 'localhost')])
    server = (x509.CertificateBuilder().subject_name(server_name).issuer_name(name)
              .public_key(server_key.public_key()).serial_number(x509.random_serial_number())
              .not_valid_before(now - timedelta(days=1)).not_valid_after(now + timedelta(days=365))
              .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
              .add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(key.public_key()), critical=False)
              .add_extension(x509.SubjectKeyIdentifier.from_public_key(server_key.public_key()), critical=False)
              .add_extension(x509.KeyUsage(True, False, True, False, False, False, False, False, False), critical=True)
              .add_extension(x509.SubjectAlternativeName(names), critical=False)
              .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]), critical=False)
              .sign(key, hashes.SHA256()))
    # Сохраняем ключ сервера, сертификаты и публичный CA для debug-сборки.
    write_key(local / 'server-key.pem', server_key)
    (local / 'server.pem').write_bytes(server.public_bytes(serialization.Encoding.PEM))
    ca_bytes = ca.public_bytes(serialization.Encoding.PEM)
    (local / 'ca.pem').write_bytes(ca_bytes)
    print('New CA. Restart the gateway and rebuild/reinstall BOTH debug APKs.')
else:
    print('Reusing the existing development CA and server certificate.')
# Добавляем учебный CA через debug-overrides Android, независимо от имени узла.
# Проверка IP/имени по SAN сертификата остаётся обязательной.
network_config = """<?xml version="1.0" encoding="utf-8"?>
<network-security-config>
    <base-config cleartextTrafficPermitted="false">
        <trust-anchors>
            <certificates src="system" />
        </trust-anchors>
    </base-config>
    <debug-overrides>
        <trust-anchors>
            <certificates src="@raw/lab_ca" />
        </trust-anchors>
    </debug-overrides>
</network-security-config>
"""
for project in (root.parent, root.parent.parent / 'PyramidHybrid'):
    resources = project / 'app/src/debug/res'
    (resources / 'raw').mkdir(parents=True, exist_ok=True)
    (resources / 'raw/lab_ca.pem').write_bytes(ca_bytes)
    (resources / 'xml').mkdir(parents=True, exist_ok=True)
    (resources / 'xml/debug_network_security.xml').write_text(network_config, encoding='utf-8')

# WebView открывает серверную страницу с того же HTTPS-адреса, что и PHP.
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
print('CA SHA-256:', x509.load_pem_x509_certificate(ca_bytes).fingerprint(hashes.SHA256()).hex())
