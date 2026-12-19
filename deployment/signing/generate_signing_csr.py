#!/usr/bin/env python3
"""Generate an RSA-3072 document-signing key locally and create a public CSR for R (D2-A01).

Security rules:
- Private key is written to a gitignored *.key path (default: deployment/signing/keys/report-signer.key).
- NEVER commit or transfer private keys. Only submit deployment/signing/report-signer.csr to R.
"""

from __future__ import annotations

import argparse
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
DEFAULT_KEY_PATH = HERE / "keys" / "report-signer.key"
DEFAULT_CSR_PATH = HERE / "report-signer.csr"

DEFAULT_SUBJECT = (
    "/C=BD/ST=Dhaka/L=Dhaka/O=Dhrubotara Diagnostics"
    "/OU=Report Signing Service/CN=report-signer.dhrubotara.test"
)


def find_openssl() -> str:
    env_bin = os.environ.get("OPENSSL_BIN")
    if env_bin and Path(env_bin).exists():
        return env_bin
    on_path = shutil.which("openssl")
    if on_path:
        return on_path
    mingw_candidate = Path(r"C:\Program Files\Git\mingw64\bin\openssl.exe")
    if mingw_candidate.exists():
        return str(mingw_candidate)
    raise FileNotFoundError(
        "OpenSSL binary not found. Install OpenSSL or set OPENSSL_BIN environment variable."
    )


def generate_key_and_csr(
    key_path: Path = DEFAULT_KEY_PATH,
    csr_path: Path = DEFAULT_CSR_PATH,
    subject: str = DEFAULT_SUBJECT,
    force: bool = False,
) -> tuple[Path, Path, str]:
    openssl = find_openssl()
    key_path.parent.mkdir(parents=True, exist_ok=True)
    csr_path.parent.mkdir(parents=True, exist_ok=True)

    if key_path.exists() and not force:
        raise FileExistsError(
            f"Private key already exists at {key_path}. Pass --force to overwrite."
        )

    # 1. Generate RSA-3072 private key locally
    subprocess.run(
        [openssl, "genpkey", "-algorithm", "RSA", "-pkeyopt", "rsa_keygen_bits:3072", "-out", str(key_path)],
        check=True,
        capture_output=True,
        text=True,
    )
    try:
        os.chmod(key_path, 0o600)
    except OSError:
        pass

    # 2. Create CSR with document-signing key usage / EKU extension request
    cnf_content = """[req]
distinguished_name = req_dn
req_extensions = v3_req
prompt = no

[req_dn]
C = BD
ST = Dhaka
L = Dhaka
O = Dhrubotara Diagnostics
OU = Report Signing Service
CN = report-signer.dhrubotara.test

[v3_req]
basicConstraints = critical, CA:FALSE
keyUsage = critical, digitalSignature, nonRepudiation
extendedKeyUsage = emailProtection, 1.2.840.113583.1.1.5
subjectAltName = email:signing@dhrubotara.test, DNS:report-signer.dhrubotara.test
"""
    with tempfile.NamedTemporaryFile("w", suffix=".cnf", delete=False, encoding="utf-8") as tmp:
        tmp.write(cnf_content)
        cnf_path = Path(tmp.name)

    try:
        subprocess.run(
            [
                openssl,
                "req",
                "-new",
                "-sha384",
                "-key",
                str(key_path),
                "-subj",
                subject,
                "-config",
                str(cnf_path),
                "-out",
                str(csr_path),
            ],
            check=True,
            capture_output=True,
            text=True,
        )
    finally:
        cnf_path.unlink(missing_ok=True)

    csr_sha256 = hashlib.sha256(csr_path.read_bytes()).hexdigest()
    return key_path, csr_path, csr_sha256


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Generate local RSA-3072 document-signing key and public CSR (D2-A01)."
    )
    parser.add_argument("--key-out", type=Path, default=DEFAULT_KEY_PATH)
    parser.add_argument("--csr-out", type=Path, default=DEFAULT_CSR_PATH)
    parser.add_argument("--subject", default=DEFAULT_SUBJECT)
    parser.add_argument("--force", action="store_true", help="Overwrite existing key/CSR.")
    args = parser.parse_args()

    key_path, csr_path, csr_sha256 = generate_key_and_csr(
        key_path=args.key_out,
        csr_path=args.csr_out,
        subject=args.subject,
        force=args.force,
    )
    print(f"Generated RSA-3072 private key (LOCAL ONLY, gitignored): {key_path}")
    print(f"Generated public CSR (submit to Member R):               {csr_path}")
    print(f"CSR SHA-256:                                             {csr_sha256}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
