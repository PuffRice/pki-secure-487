"""Copy a signed CRL from a read-only lab share to a local service atomically."""
import argparse
import os
import sys
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from cryptography import x509


def sync(source, issuer, output):
    raw = source.read_bytes()
    crl = x509.load_pem_x509_crl(raw)
    ca = x509.load_pem_x509_certificate(issuer.read_bytes())
    now = datetime.now(timezone.utc)
    if crl.issuer != ca.subject or not crl.is_signature_valid(ca.public_key()):
        raise ValueError("CRL issuer or signature mismatch")
    if not crl.last_update_utc <= now < crl.next_update_utc <= crl.last_update_utc + timedelta(minutes=15):
        raise ValueError("CRL outside freshness window")
    def number(item):
        return item.extensions.get_extension_for_class(x509.CRLNumber).value.crl_number
    if output.exists():
        old = output.read_bytes()
        if old == raw:
            return
        if number(crl) <= number(x509.load_pem_x509_crl(old)):
            raise ValueError("refusing rollback")
    output.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=output.parent,delete=False) as tmp:
        tmp.write(raw)
        os.fchmod(tmp.fileno(),0o644)
    os.replace(tmp.name,output)
    print("Installed CRL",number(crl),crl.next_update_utc,flush=True)

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("source","issuer","output"):
        p.add_argument(name,type=Path)
    p.add_argument("--watch",action="store_true")
    a = p.parse_args()
    while True:
        try:
            sync(a.source,a.issuer,a.output)
        except (OSError,ValueError,x509.ExtensionNotFound) as e:
            if not a.watch:
                raise
            print("CRL refresh failed",e,file=sys.stderr)
        if not a.watch:
            break
        time.sleep(60)
