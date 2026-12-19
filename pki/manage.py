"""Run on the issuing VM. Reviewer signs detached authorizations elsewhere."""
import argparse
import base64
import fcntl
import json
import pwd
import os
import sys
import time
from datetime import datetime, timedelta
from getpass import getpass
from hashlib import sha256
from pathlib import Path
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric import ed25519
from profiles import PROFILES, PEM, hashes, issue, key_id, now, require, ser, validate, x
from journal import Journal, encode


def atomic(path, data):
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("wb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    tmp.replace(path)


def decision(ca, action, role, data, serial, reason, urgent=False):
    return dict(issuer=ca.fingerprint(hashes.SHA256()).hex(), action=action, role=role, urgent=urgent,
                sha256=sha256(data).hexdigest(), serial=serial, reason=reason)


def approval(request, reviewer, key):
    body = dict(request=request, reviewer=reviewer, confirmed=now().isoformat())
    return dict(body=body, signature=base64.b64encode(key.sign(encode(body))).decode())


class Authority:
    def __init__(self, state, checkpoint=None):
        self.state = state
        require(not state.stat().st_mode & 0o077, "CA state must be private")
        self.public = state / "public"
        require((state / "role").read_text().strip() == "issuing", "wrong VM role")
        self.ca = x.load_pem_x509_certificate((state / "ca.crt").read_bytes())
        root = x.load_pem_x509_certificate((self.public / "root.crt").read_bytes())
        self.ca.verify_directly_issued_by(root)
        require(now() < root.not_valid_after_utc and now() < self.ca.not_valid_after_utc, "expired CA")
        require(self.ca.extensions.get_extension_for_class(x.BasicConstraints).value.path_length == 0, "issuer constraints")
        if checkpoint is not None:
            require(len(checkpoint.strip()) == 64, "invalid checkpoint")
        self.log = Journal(state / "registry", checkpoint)
        self.certs = {}
        self.revoked = {}
        self.seen = set()
        for row in self.log.events:
            if row["kind"] == "issue":
                cert = x.load_pem_x509_certificate(row["certificate"].encode())
                cert.verify_directly_issued_by(self.ca)
                validate(cert, row["role"])
                require(row["serial"] == format(cert.serial_number, "X"), "incorrect serial")
                self.certs[row["serial"]] = (row["role"], cert)
                self.seen.add(key_id(cert.public_key()))
            if row["kind"] == "revoke":
                self.revoked[row["serial"]] = row

    def unlock(self, password):
        path = self.state / "private/ca.key"
        require(not path.stat().st_mode & 0o077, "unsafe key permissions")
        self.key = ser.load_pem_private_key(path.read_bytes(), password)
        require(key_id(self.key.public_key()) == key_id(self.ca.public_key()), "issuer key mismatch")

    def check(self, request, proof):
        require(proof, "independent approval required")
        body = proof["body"]
        require(body["request"] == request, "approval does not match action")
        name = body["reviewer"]
        require(name == "managing-director", "unregistered reviewer")
        pub = ser.load_pem_public_key((self.state / "reviewers" / (name + ".pub")).read_bytes())
        require(isinstance(pub, ed25519.Ed25519PublicKey), "wrong reviewer key")
        pub.verify(base64.b64decode(proof["signature"], validate=True), encode(body))
        require(timedelta() <= now() - datetime.fromisoformat(body["confirmed"]) <= timedelta(minutes=15), "stale approval")
        require(not any(e.get("proof") == proof for e in self.log.events), "approval already consumed")

    def process(self, request, data, proof, operator_digest=None):
        role, serial, action = (request[k] for k in ("role", "serial", "action"))
        try:
            require(request == decision(self.ca, action, role, data, serial, request["reason"], request["urgent"]), "wrong request")
            sensitive = role in ("document","tsa") or request["urgent"] or action == "revoke"
            if proof is not None or sensitive:
                self.check(request, proof)
            else:
                require(operator_digest == sha256(encode(request)).hexdigest(), "operator approval required")
                proof = {"operator":pwd.getpwuid(os.getuid()).pw_name,"request":request,"digest":operator_digest}
            require(action in ("issue", "renew", "revoke"), "unsupported action")
            if action != "issue":
                require(serial in self.certs and self.certs[serial][0] == role and serial not in self.revoked, "unknown or inactive serial")
            else:
                require(not serial, "unexpected serial")
                require(not any(r == role and s not in self.revoked for s,(r,_) in self.certs.items()), "use renewal")
            if action == "revoke":
                require(request["reason"] in ("key_compromise", "cessation_of_operation", "superseded"), "reason required")
            else:
                csr = x.load_pem_x509_csr(data)
                validate(csr, role)
                require(key_id(csr.public_key()) not in self.seen, "generate a fresh key")
        except (ValueError, KeyError, InvalidSignature, TypeError, OSError) as err:
            self.log.append("denied", request=request, reason=str(err) or type(err).__name__)
            raise
        if action == "revoke":
            self.revoke(serial, request["reason"], proof)
            return
        cert = issue(self.ca, self.key, csr, role)
        number = format(cert.serial_number, "X")
        self.log.append("issue", operator=pwd.getpwuid(os.getuid()).pw_name, role=role, serial=number, certificate=cert.public_bytes(PEM).decode(), proof=proof)
        self.certs[number] = (role, cert)
        self.seen.add(key_id(csr.public_key()))
        self.audit(role,cert)
        if action == "renew":
            self.revoke(serial, "superseded", proof)
        atomic(self.public / (role + ".crt"), cert.public_bytes(PEM))
        return number

    def revoke(self, serial, reason, proof):
        self.log.append("revoke", operator=pwd.getpwuid(os.getuid()).pw_name, serial=serial, reason=reason, proof=proof)
        self.revoked[serial] = self.log.events[-1]
        self.publish()

    def publish(self):
        start = now()
        require(self.ca.not_valid_before_utc <= start < self.ca.not_valid_after_utc, "issuer outside validity")
        number = len(self.log.events) + 1
        builder = (x.CertificateRevocationListBuilder().issuer_name(self.ca.subject)
                   .last_update(start).next_update(start + timedelta(minutes=15))
                   .add_extension(x.CRLNumber(number), False)
                   .add_extension(x.AuthorityKeyIdentifier.from_issuer_public_key(self.ca.public_key()), False))
        for serial, row in self.revoked.items():
            entry = (x.RevokedCertificateBuilder().serial_number(int(serial,16))
                     .revocation_date(datetime.fromisoformat(row["time"]))
                     .add_extension(x.CRLReason(x.ReasonFlags[row["reason"]]), False).build())
            builder = builder.add_revoked_certificate(entry)
        crl = builder.sign(self.key, hashes.SHA384())
        require(crl.is_signature_valid(self.ca.public_key()), "CRL verification")
        self.log.append("crl", number=number, digest=crl.fingerprint(hashes.SHA256()).hex())
        atomic(self.public / "issuing.crl", crl.public_bytes(PEM))

    def audit(self, role, cert):
        cert.verify_directly_issued_by(self.ca)
        serial = format(cert.serial_number, "X")
        try:
            validate(cert, role)
            require(self.certs.get(serial) == (role,cert), "unregistered issuance")
        except ValueError as e:
            self.log.append("ALERT", role=role, serial=serial, reason=str(e))
            raise ValueError(f"ALERT {serial} {e}") from e
        self.log.append("compliant", serial=serial, role=role)


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["issue","renew","revoke","crl","watch","audit","status"])
    parser.add_argument("--role", choices=PROFILES)
    parser.add_argument("--file", type=Path)
    parser.add_argument("--serial", default="")
    parser.add_argument("--reason", default="")
    parser.add_argument("--approval", type=Path)
    parser.add_argument("--urgent",action="store_true")
    parser.add_argument("--operator",action="store_true",help="IT officer approves a routine request interactively")
    parser.add_argument("--checkpoint", type=Path)
    args = parser.parse_args()
    state = Path.home() / "ca-state"
    password = None
    while True:
        with (state / "lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            ca = Authority(state, args.checkpoint.read_text() if args.checkpoint else None)
            if args.action == "status":
                for number, (role, cert) in ca.certs.items():
                    print(number, role, cert.not_valid_after_utc, "revoked" if number in ca.revoked else "issued")
            elif args.action == "audit":
                require(args.role and args.file, "supply --role and --file")
                ca.audit(args.role, x.load_pem_x509_certificate(args.file.read_bytes()))
            else:
                if not password:
                    password = getpass("Issuer passphrase: ").encode()
                ca.unlock(password)
                if args.action in ("crl", "watch"):
                    ca.publish()
                else:
                    require(args.role, "supply --role")
                    data = args.file.read_bytes() if args.file else b""
                    request = decision(ca.ca, args.action, args.role, data, args.serial, args.reason, args.urgent)
                    proof = json.loads(args.approval.read_text()) if args.approval else None
                    operator_digest = None
                    if args.operator:
                        require(not args.approval, "choose one approval method")
                        print(request)
                        if input("Check owner and digest through the registered channel. Type APPROVE: ") == "APPROVE":
                            operator_digest = sha256(encode(request)).hexdigest()
                    print(ca.process(request, data, proof, operator_digest) or "revoked")
            print("Checkpoint", ca.log.head, flush=True)
        if args.action != "watch":
            break
        time.sleep(300)

if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, InvalidSignature, KeyError, TypeError) as e:
        sys.exit("REFUSED: " + (str(e) or type(e).__name__))
