#!/usr/bin/env python3
"""PDF Digital Signature Verification and Tampering Detection (D2-A04 / CR8).

Verifies ISO 32000-1 /adbe.pkcs7.detached CMS signatures embedded by sign_report.py
against the Dhrubotara public trust chain and optional CRL revocation list.

Contract (contracts/README.md):
- Returns status of 'valid', 'invalid', or 'indeterminate' with an explicit reason.
- Exit codes: 0 = valid, 2 = invalid, 3 = indeterminate.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from typing import Any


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
        "OpenSSL binary not found. Install OpenSSL or set OPENSSL_BIN."
    )


def _extract_signature_components(pdf_bytes: bytes) -> tuple[list[int], bytes]:
    """Extract the final /ByteRange [a b c d] and /Contents <hex> from a signed PDF."""
    br_matches = list(
        re.finditer(rb"/ByteRange\s*\[\s*(\d+)\s+(\d+)\s+(\d+)\s+(\d+)\s*\]", pdf_bytes)
    )
    if not br_matches:
        raise ValueError("No PDF digital signature (/ByteRange) found.")
    br_match = br_matches[-1]
    byte_range = [int(br_match.group(i)) for i in range(1, 5)]

    # Search for /Contents <hex> following /ByteRange
    tail = pdf_bytes[br_match.end() :]
    contents_match = re.search(rb"/Contents\s*<([0-9a-fA-F\s]+)>", tail)
    if not contents_match:
        raise ValueError("PDF signature dictionary missing /Contents hex payload.")

    hex_str = re.sub(rb"\s+", b"", contents_match.group(1)).decode("latin-1")
    if len(hex_str) % 2 != 0:
        raise ValueError("Malformed hex signature length in /Contents.")

    # Strip trailing zero padding from DER CMS structure cleanly by parsing ASN.1 SEQUENCE length
    raw_bytes = bytes.fromhex(hex_str)
    cms_der = _trim_der_sequence(raw_bytes)
    return byte_range, cms_der


def _trim_der_sequence(raw: bytes) -> bytes:
    """Trim trailing 0x00 padding after the outer ASN.1 DER SEQUENCE."""
    if len(raw) < 2 or raw[0] != 0x30:
        return raw.rstrip(b"\x00")
    first_len = raw[1]
    if first_len < 0x80:
        total = 2 + first_len
    else:
        num_octets = first_len & 0x7F
        if len(raw) < 2 + num_octets:
            return raw.rstrip(b"\x00")
        content_len = int.from_bytes(raw[2 : 2 + num_octets], "big")
        total = 2 + num_octets + content_len
    if total <= len(raw):
        return raw[:total]
    return raw.rstrip(b"\x00")


def _extract_signer_metadata(openssl: str, sig_file: Path) -> dict[str, str]:
    """Extract signer certificate subject/issuer/serial/dates from CMS DER."""
    meta: dict[str, str] = {}
    p7 = subprocess.run(
        [openssl, "pkcs7", "-inform", "DER", "-in", str(sig_file), "-print_certs"],
        capture_output=True,
        text=True,
    )
    if p7.returncode != 0 or "BEGIN CERTIFICATE" not in p7.stdout:
        return meta

    # First PEM certificate in CMS is typically the signer cert
    certs = re.findall(
        r"-----BEGIN CERTIFICATE-----.*?-----END CERTIFICATE-----",
        p7.stdout,
        flags=re.DOTALL,
    )
    if not certs:
        return meta

    x509 = subprocess.run(
        [openssl, "x509", "-noout", "-subject", "-issuer", "-serial", "-dates"],
        input=certs[0],
        capture_output=True,
        text=True,
    )
    if x509.returncode == 0:
        for line in x509.stdout.splitlines():
            if "=" in line:
                k, v = line.split("=", 1)
                meta[k.strip().lower()] = v.strip()
    return meta


def verify_pdf_file(
    pdf_path: Path,
    ca_file: Path | None = None,
    crl_file: Path | None = None,
    require_crl: bool = False,
) -> dict[str, Any]:
    """Verify a signed PDF and return a contract result dict."""
    if not pdf_path.exists():
        return {
            "status": "invalid",
            "reason": f"PDF file not found: {pdf_path}",
            "file": str(pdf_path),
        }

    pdf_bytes = pdf_path.read_bytes()
    try:
        byte_range, cms_der = _extract_signature_components(pdf_bytes)
    except ValueError as exc:
        return {
            "status": "invalid",
            "reason": str(exc),
            "file": str(pdf_path),
        }

    a, b, c, d = byte_range
    # Verify ByteRange covers the entire PDF from byte 0 to EOF (blocks append tampering)
    if a != 0 or b <= 0 or c <= b or d <= 0 or (c + d) != len(pdf_bytes):
        return {
            "status": "invalid",
            "reason": (
                "Unsigned bytes or malformed ByteRange detected "
                f"(ByteRange={byte_range}, file_size={len(pdf_bytes)}): possible tampering."
            ),
            "file": str(pdf_path),
            "byte_range": byte_range,
        }

    signed_content = pdf_bytes[a : a + b] + pdf_bytes[c : c + d]
    openssl = find_openssl()

    with tempfile.TemporaryDirectory() as tmpdir:
        content_file = Path(tmpdir) / "signed_content.bin"
        sig_file = Path(tmpdir) / "signature.der"
        content_file.write_bytes(signed_content)
        sig_file.write_bytes(cms_der)

        signer_meta = _extract_signer_metadata(openssl, sig_file)

        # Step 1: Verify cryptographic signature integrity (detects any byte tampering)
        integrity_proc = subprocess.run(
            [
                openssl,
                "cms",
                "-verify",
                "-binary",
                "-inform",
                "DER",
                "-in",
                str(sig_file),
                "-content",
                str(content_file),
                "-noverify",
                "-out",
                os.devnull,
            ],
            capture_output=True,
            text=True,
        )
        if integrity_proc.returncode != 0:
            return {
                "status": "invalid",
                "reason": (
                    "Cryptographic signature verification failed: PDF content has been "
                    "tampered with or signature is corrupted."
                ),
                "details": integrity_proc.stderr.strip(),
                "file": str(pdf_path),
                "byte_range": byte_range,
                "signer": signer_meta,
            }

        # Step 2: Check trust anchor availability
        if ca_file is None or not ca_file.exists():
            return {
                "status": "indeterminate",
                "reason": (
                    "Cryptographic signature matches PDF bytes, but trust chain (--ca-file) "
                    "was not provided or not found."
                ),
                "file": str(pdf_path),
                "byte_range": byte_range,
                "signer": signer_meta,
            }

        # Step 3: Check CRL availability if required
        if require_crl and (crl_file is None or not crl_file.exists()):
            return {
                "status": "indeterminate",
                "reason": (
                    "Revocation data (CRL) is required by policy but unavailable or missing."
                ),
                "file": str(pdf_path),
                "byte_range": byte_range,
                "signer": signer_meta,
            }

        # Step 4: Verify certificate chain (and CRL if supplied)
        # OpenSSL `cms -verify` reads CRLs from the combined -CAfile bundle when -crl_check is set.
        effective_ca_file = ca_file
        crl_checked = False
        if crl_file is not None and crl_file.exists():
            combined_bundle = Path(tmpdir) / "ca_and_crl.pem"
            combined_bundle.write_text(
                ca_file.read_text(encoding="utf-8").rstrip()
                + "\n"
                + crl_file.read_text(encoding="utf-8").lstrip(),
                encoding="utf-8",
            )
            effective_ca_file = combined_bundle
            crl_checked = True

        verify_cmd = [
            openssl,
            "cms",
            "-verify",
            "-binary",
            "-inform",
            "DER",
            "-in",
            str(sig_file),
            "-content",
            str(content_file),
            "-CAfile",
            str(effective_ca_file),
            "-signer", str(Path(tmpdir) / "actual.crt"),
            "-purpose",
            "any",
            "-out",
            os.devnull,
        ]
        if crl_checked:
            verify_cmd.append("-crl_check")

        trust_proc = subprocess.run(verify_cmd, capture_output=True, text=True)
        if trust_proc.returncode != 0:
            err_text = trust_proc.stderr.strip()
            lower_err = err_text.lower()
            if "certificate revoked" in lower_err:
                reason = "Signing certificate has been revoked (flagged by CRL)."
                status = "invalid"
            elif "crl has expired" in lower_err or "unable to get certificate crl" in lower_err:
                reason = "Revocation data (CRL) is expired or unverifiable."
                status = "indeterminate"
            elif "certificate has expired" in lower_err:
                reason = "Signing certificate has expired."
                status = "invalid"
            else:
                reason = "Signer certificate chain failed trust verification."
                status = "invalid"
            return {
                "status": status,
                "reason": reason,
                "details": err_text,
                "file": str(pdf_path),
                "byte_range": byte_range,
                "crl_checked": crl_checked,
                "signer": signer_meta,
            }

        # Check the verified CMS signer itself, independent of embedded chain ordering.
        actual = Path(tmpdir) / "actual.crt"
        eku = subprocess.check_output([openssl, "x509", "-in", str(actual), "-noout",
                                       "-ext", "extendedKeyUsage"], text=True).splitlines()
        if (actual.read_bytes().count(b"BEGIN CERTIFICATE") != 1 or len(eku) != 2
                or eku[1].strip() not in ("1.3.6.1.5.5.7.3.36", "Document Signing", "Document Signing (RFC 9336)")):
            return {"status":"invalid", "reason":"Document signing EKU required"}
    return {
        "status": "valid",
        "reason": (
            "PDF signature is intact, covers the full document, and chains to the trusted CA"
            + (" with CRL revocation check passed." if crl_checked else " (no CRL supplied).")
        ),
        "file": str(pdf_path),
        "byte_range": byte_range,
        "crl_checked": crl_checked,
        "signer": signer_meta,
    }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Verify a digitally signed PDF diagnostic report (D2-A04 / CR8)."
    )
    parser.add_argument("--input", type=Path, required=True, help="Signed PDF path to verify.")
    parser.add_argument(
        "--ca-file",
        type=Path,
        default=None,
        help="Trusted CA chain PEM (root.crt + issuing.crt).",
    )
    parser.add_argument(
        "--crl",
        type=Path,
        default=None,
        help="Optional issuing CA CRL PEM file for revocation checking.",
    )
    parser.add_argument(
        "--require-crl",
        action="store_true",
        help="Return 'indeterminate' if --crl is missing or unavailable.",
    )
    args = parser.parse_args()

    result = verify_pdf_file(
        pdf_path=args.input,
        ca_file=args.ca_file,
        crl_file=args.crl,
        require_crl=args.require_crl,
    )
    print(json.dumps(result, indent=2))
    if result["status"] == "valid":
        return 0
    if result["status"] == "indeterminate":
        return 3
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
