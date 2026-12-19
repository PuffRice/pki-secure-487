#!/usr/bin/env python3
"""ISO 32000-1 PDF Digital Signing Service for Dhrubotara Diagnostics (D2-A03 / CR8).

Embeds a detached CMS/PKCS#7 (/adbe.pkcs7.detached) signature over the entire PDF
using an incremental update and SHA-384 + RSA-3072 (via OpenSSL CMS).

Security & Contract Rules (contracts/README.md):
- Consumes an unsigned PDF and writes a separate signed PDF; preserves original untouched.
- Key access stays strictly inside this module; private keys are never logged or exported.
- Atomic output write ensures no partial/corrupt signed PDF is left on failure.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

CONTENTS_PLACEHOLDER_BYTES = 8192  # 16,384 hex chars — ample for RSA-3072 + full chain
BYTERANGE_PLACEHOLDER = b"[0 0000000000 0000000000 0000000000]"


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


def _pdf_escape(text: str) -> str:
    safe = text.encode("latin-1", errors="replace").decode("latin-1")
    return safe.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _parse_pdf_trailer_info(pdf_bytes: bytes) -> tuple[int, int, int, bytes]:
    """Extract (prev_startxref, size, root_obj_num, pages_ref) from a PDF 1.4 file."""
    startxref_matches = list(re.finditer(rb"startxref\s+(\d+)\s+%%EOF", pdf_bytes))
    if not startxref_matches:
        raise ValueError("Input file does not appear to be a valid PDF (missing startxref/%%EOF).")
    prev_startxref = int(startxref_matches[-1].group(1))

    size_matches = list(re.finditer(rb"/Size\s+(\d+)", pdf_bytes))
    root_matches = list(re.finditer(rb"/Root\s+(\d+)\s+0\s+R", pdf_bytes))
    if not size_matches or not root_matches:
        raise ValueError("Input PDF trailer missing /Size or /Root.")
    size = int(size_matches[-1].group(1))
    root_num = int(root_matches[-1].group(1))

    pages_match = re.search(rb"/Pages\s+\d+\s+0\s+R", pdf_bytes)
    if not pages_match:
        raise ValueError("Input PDF Catalog missing /Pages reference.")
    pages_ref = pages_match.group(0)

    return prev_startxref, size, root_num, pages_ref


def sign_pdf_bytes(
    pdf_bytes: bytes,
    cert_path: Path,
    key_path: Path,
    chain_path: Path | None = None,
    signer_name: str = "Dhrubotara Diagnostics Report Signing",
    reason: str = "Official Diagnostic Report Integrity and Authenticity",
    location: str = "Dhaka, Bangladesh (Isolated PKI Lab)",
) -> bytes:
    """Append an ISO 32000-1 /adbe.pkcs7.detached CMS signature to pdf_bytes."""
    if not cert_path.exists():
        raise FileNotFoundError(f"Signing certificate not found: {cert_path}")
    if not key_path.exists():
        raise FileNotFoundError(f"Signing private key not found: {key_path}")
    if chain_path is not None and not chain_path.exists():
        raise FileNotFoundError(f"Certificate chain not found: {chain_path}")

    openssl = find_openssl()
    prev_startxref, orig_size, root_num, pages_ref = _parse_pdf_trailer_info(pdf_bytes)

    sig_obj_num = orig_size
    field_obj_num = orig_size + 1
    new_size = orig_size + 2

    sign_date = datetime.now(timezone.utc).strftime("D:%Y%m%d%H%M%S+00'00'")
    hex_placeholder = b"0" * (CONTENTS_PLACEHOLDER_BYTES * 2)

    buf = bytearray(pdf_bytes)
    if not buf.endswith(b"\n"):
        buf.extend(b"\n")

    # Updated Catalog object (preserves /Pages and adds /AcroForm with /SigFlags 3)
    root_offset = len(buf)
    buf.extend(
        (
            f"{root_num} 0 obj\n"
            f"<< /Type /Catalog "
        ).encode("latin-1")
        + pages_ref
        + f" /AcroForm << /Fields [{field_obj_num} 0 R] /SigFlags 3 >> >>\nendobj\n".encode("latin-1")
    )

    # Signature dictionary object
    sig_offset = len(buf)
    buf.extend(
        (
            f"{sig_obj_num} 0 obj\n"
            f"<< /Type /Sig\n"
            f"   /Filter /Adobe.PPKLite\n"
            f"   /SubFilter /adbe.pkcs7.detached\n"
            f"   /Name ({_pdf_escape(signer_name)})\n"
            f"   /Reason ({_pdf_escape(reason)})\n"
            f"   /Location ({_pdf_escape(location)})\n"
            f"   /M ({sign_date})\n"
            f"   /ByteRange "
        ).encode("latin-1")
    )
    byterange_pos = len(buf)
    buf.extend(BYTERANGE_PLACEHOLDER)
    buf.extend(b"\n   /Contents <")
    contents_lt_pos = len(buf) - 1  # position of '<'
    contents_hex_pos = len(buf)
    buf.extend(hex_placeholder)
    buf.extend(b">\n>>\nendobj\n")
    contents_gt_pos = contents_hex_pos + len(hex_placeholder)  # position of '>'

    # Signature field / widget annotation object
    field_offset = len(buf)
    buf.extend(
        (
            f"{field_obj_num} 0 obj\n"
            f"<< /Type /Annot /Subtype /Widget /FT /Sig "
            f"/T (DhrubotaraSignature) /V {sig_obj_num} 0 R /Rect [0 0 0 0] >>\n"
            f"endobj\n"
        ).encode("latin-1")
    )

    # Incremental xref table (subsections for root_num and the two new objects)
    xref_offset = len(buf)
    buf.extend(
        (
            f"xref\n"
            f"{root_num} 1\n"
            f"{root_offset:010d} 00000 n \n"
            f"{sig_obj_num} 2\n"
            f"{sig_offset:010d} 00000 n \n"
            f"{field_offset:010d} 00000 n \n"
            f"trailer\n"
            f"<< /Size {new_size} /Root {root_num} 0 R /Prev {prev_startxref} >>\n"
            f"startxref\n"
            f"{xref_offset}\n"
            f"%%EOF\n"
        ).encode("latin-1")
    )

    # Compute exact ByteRange: [0, contents_lt_pos, contents_gt_pos + 1, remaining_len]
    part1_len = contents_lt_pos
    part2_start = contents_gt_pos + 1
    part2_len = len(buf) - part2_start
    byterange_value = f"[0 {part1_len} {part2_start} {part2_len}]".encode("latin-1")
    if len(byterange_value) > len(BYTERANGE_PLACEHOLDER):
        raise ValueError("PDF too large for fixed ByteRange placeholder.")
    padded_byterange = byterange_value + b" " * (len(BYTERANGE_PLACEHOLDER) - len(byterange_value))
    buf[byterange_pos : byterange_pos + len(BYTERANGE_PLACEHOLDER)] = padded_byterange

    # Bytes covered by the digital signature
    signed_data = bytes(buf[:part1_len]) + bytes(buf[part2_start : part2_start + part2_len])

    with tempfile.TemporaryDirectory() as tmpdir:
        data_file = Path(tmpdir) / "byterange.bin"
        sig_file = Path(tmpdir) / "signature.der"
        data_file.write_bytes(signed_data)

        cmd = [
            openssl,
            "cms",
            "-sign",
            "-binary",
            "-in",
            str(data_file),
            "-signer",
            str(cert_path),
            "-inkey",
            str(key_path),
            "-outform",
            "DER",
            "-md",
            "sha384",
            "-nosmimecap",
            "-out",
            str(sig_file),
        ]
        if chain_path is not None:
            cmd.extend(["-certfile", str(chain_path)])

        proc = subprocess.run(cmd, capture_output=True, text=True)
        if proc.returncode != 0:
            raise RuntimeError(f"OpenSSL CMS signing failed: {proc.stderr.strip()}")
        sig_der = sig_file.read_bytes()

    if len(sig_der) > CONTENTS_PLACEHOLDER_BYTES:
        raise RuntimeError(
            f"DER CMS signature ({len(sig_der)} bytes) exceeds placeholder ({CONTENTS_PLACEHOLDER_BYTES} bytes)."
        )

    sig_hex = sig_der.hex().encode("latin-1")
    padded_hex = sig_hex + b"0" * (len(hex_placeholder) - len(sig_hex))
    buf[contents_hex_pos : contents_hex_pos + len(hex_placeholder)] = padded_hex

    return bytes(buf)


def sign_pdf_file(
    input_path: Path,
    output_path: Path,
    cert_path: Path,
    key_path: Path,
    chain_path: Path | None = None,
) -> Path:
    if input_path.resolve() == output_path.resolve():
        raise ValueError("Output path must be separate from input path to preserve the original PDF.")
    pdf_bytes = input_path.read_bytes()
    signed_bytes = sign_pdf_bytes(
        pdf_bytes=pdf_bytes,
        cert_path=cert_path,
        key_path=key_path,
        chain_path=chain_path,
    )
    output_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_out = output_path.with_suffix(output_path.suffix + ".tmp")
    tmp_out.write_bytes(signed_bytes)
    tmp_out.replace(output_path)
    return output_path


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Digitally sign a synthetic PDF diagnostic report (D2-A03 / CR8)."
    )
    parser.add_argument("--input", type=Path, required=True, help="Unsigned input PDF path.")
    parser.add_argument("--output", type=Path, required=True, help="Signed output PDF path (separate file).")
    parser.add_argument(
        "--cert",
        type=Path,
        default=Path(os.environ.get("SIGNING_CERT", "pki/public/report-signer.crt")),
        help="Signing certificate PEM path.",
    )
    parser.add_argument(
        "--key",
        type=Path,
        default=Path(os.environ.get("SIGNING_KEY", "deployment/signing/keys/report-signer.key")),
        help="Local signing private key PEM path (never committed).",
    )
    parser.add_argument(
        "--chain",
        type=Path,
        default=None,
        help="Optional issuer/intermediate certificate chain PEM to embed in CMS.",
    )
    args = parser.parse_args()

    out = sign_pdf_file(
        input_path=args.input,
        output_path=args.output,
        cert_path=args.cert,
        key_path=args.key,
        chain_path=args.chain,
    )
    print(f"Signed PDF written to: {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
