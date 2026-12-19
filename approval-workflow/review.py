"""Reviewer-only utility. Keep the private key on the reviewer's machine."""
import argparse
import os
import sys
from pathlib import Path
from getpass import getpass
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "pki"))
from manage import approval, decision, encode, ed25519, PEM, PROFILES, require, ser, validate, x

def main():
    os.umask(0o077)
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("name", choices=["managing-director"])
    p.add_argument("action", choices=["enroll","root","issue","renew","revoke"])
    p.add_argument("--urgent",action="store_true")
    p.add_argument("--role", choices=PROFILES)
    p.add_argument("--issuer", type=Path)
    p.add_argument("--file", type=Path)
    p.add_argument("--serial", default="")
    p.add_argument("--reason", default="")
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    private = Path.home() / ("reviewer-" + a.name + ".key")
    if a.action == "enroll":
        key = ed25519.Ed25519PrivateKey.generate()
        secret = getpass("New reviewer passphrase: ")
        require(secret and secret == getpass("Repeat: "), "passphrase mismatch")
        with private.open("xb") as f:
            f.write(key.private_bytes(PEM, ser.PrivateFormat.PKCS8, ser.BestAvailableEncryption(secret.encode())))
        output = key.public_key().public_bytes(PEM, ser.PublicFormat.SubjectPublicKeyInfo)
    elif a.action == "root":
        from hashlib import sha256
        require(a.file, "supply the issuing CA request")
        data = a.file.read_bytes()
        csr = x.load_pem_x509_csr(data)
        require(csr.is_signature_valid, "invalid issuing request")
        print("Authorize offline root and issuer",csr.subject.rfc4514_string(),sha256(data).hexdigest())
        require(input("After independent confirmation type CONFIRMED: ") == "CONFIRMED", "refused")
        key = ser.load_pem_private_key(private.read_bytes(), getpass("Reviewer passphrase: ").encode())
        output = key.sign(b"Dhrubotara CA ceremony v1 " + sha256(data).hexdigest().encode())
    else:
        require(a.issuer and a.role, "supply --issuer and --role")
        data = a.file.read_bytes() if a.file else b""
        if a.action != "revoke":
            validate(x.load_pem_x509_csr(data), a.role)
        req = decision(x.load_pem_x509_certificate(a.issuer.read_bytes()), a.action, a.role, data, a.serial, a.reason, a.urgent)
        print(req)
        require(input("After independent callback and digest check type CONFIRMED: ") == "CONFIRMED", "refused")
        key = ser.load_pem_private_key(private.read_bytes(), getpass("Reviewer passphrase: ").encode())
        output = encode(approval(req, a.name, key))
    with a.out.open("xb") as f:
        f.write(output)

if __name__ == "__main__":
    main()
