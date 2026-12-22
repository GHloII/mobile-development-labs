"""Verify the development CA, certificate and both built debug APKs."""
import argparse
import hashlib
import ipaddress
from pathlib import Path
import socket
import ssl
from zipfile import ZipFile
from datetime import datetime, timezone

from cryptography import x509
from cryptography.exceptions import InvalidSignature

# Сравнивает сертификаты по SHA-256 независимо от оформления PEM.
def fingerprint(cert):
    from cryptography.hazmat.primitives import hashes
    return cert.fingerprint(hashes.SHA256()).hex()


# Проверяет наличие нужного публичного CA непосредственно в собранном APK.
def check_apk(apk, expected):
    if not apk.is_file():
        raise ValueError(f'APK not found: {apk}. Build the debug variant.')
    with ZipFile(apk) as archive:
        for name in archive.namelist():
            if name.startswith('res/') and name.endswith(('.pem', '.cer', '.crt')):
                data = archive.read(name)
                try:
                    cert = x509.load_pem_x509_certificate(data)
                except ValueError:
                    try:
                        cert = x509.load_der_x509_certificate(data)
                    except ValueError:
                        continue
                if fingerprint(cert) == expected:
                    print(f'OK {apk}: CA {expected}')
                    return
    raise ValueError(f'CA mismatch: {apk}. Rebuild after generating the certificate.')


# Проверяет цепочку, срок действия, адрес и CA обоих APK.
def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--lan-ip', type=ipaddress.IPv4Address)
    parser.add_argument('--check-server', action='store_true')
    args = parser.parse_args()
    root = Path(__file__).resolve().parent
    ca_path = root / '.local/ca.pem'
    ca = x509.load_pem_x509_certificate(ca_path.read_bytes())
    leaf = x509.load_pem_x509_certificate((root / '.local/server.pem').read_bytes())
    try:
        leaf.verify_directly_issued_by(ca)
        ca.extensions.get_extension_for_class(x509.SubjectKeyIdentifier)
        leaf.extensions.get_extension_for_class(x509.AuthorityKeyIdentifier)
    except (InvalidSignature, ValueError, x509.ExtensionNotFound) as error:
        raise ValueError('Old or mismatched chain. Run create_dev_certificate.py with --renew and your --lan-ip, then rebuild both debug APKs.') from error
    now = datetime.now(timezone.utc)
    for cert in (ca, leaf):
        if not cert.not_valid_before_utc <= now <= cert.not_valid_after_utc:
            raise ValueError('Certificate is outside its validity period.')
    names = leaf.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
    if args.lan_ip and args.lan_ip not in names.get_values_for_type(x509.IPAddress):
        raise ValueError(f'Certificate SAN does not include {args.lan_ip}.')
    host = str(args.lan_ip) if args.lan_ip else 'localhost'
    expected = fingerprint(ca)
    print(f'OK server certificate for {host}; CA SHA-256: {expected}')
    for project in (root.parent, root.parent.parent / 'PyramidHybrid'):
        check_apk(project / 'app/build/outputs/apk/debug/app-debug.apk', expected)
    if args.check_server:
        context = ssl.create_default_context(cafile=str(ca_path))
        context.verify_flags |= ssl.VERIFY_X509_STRICT
        with socket.create_connection((host, 8443), timeout=5) as raw:
            with context.wrap_socket(raw, server_hostname=host) as connection:
                received = hashlib.sha256(connection.getpeercert(binary_form=True)).hexdigest()
                if received != fingerprint(leaf):
                    raise ValueError('Gateway serves a different certificate. Restart the server.')
        print(f'OK live TLS gateway at {host}:8443')


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError) as error:
        raise SystemExit(f'ERROR: {error}')
