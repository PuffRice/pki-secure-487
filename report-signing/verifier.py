#!/usr/bin/env python3
"""Trust-chain and CRL-integrated PDF verification interface (D2-A05 / CR8).

Exposes `verify_report(report_id)` for seamless integration with Member S's
patient portal (`portal/server.py`) and automated end-to-end workflows (TC23-TC25, TC32).
"""

from __future__ import annotations

import os
from pathlib import Path
import sys
import tempfile
from typing import Any

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from verify_report import verify_pdf_file  # noqa: E402

DEFAULT_SIGNED_DIR = HERE / "signed"
DEFAULT_ROOT_CERT = REPO_ROOT / "pki" / "public" / "root.crt"
DEFAULT_ISSUING_CERT = REPO_ROOT / "pki" / "public" / "issuing.crt"
DEFAULT_CRL_PATH = REPO_ROOT / "lifecycle" / "public" / "issuing.crl"


def _resolve_ca_bundle(
    ca_file: Path | None = None,
    root_cert: Path | None = None,
    issuing_cert: Path | None = None,
) -> tuple[Path | None, Path | None]:
    """Return (ca_bundle_path, temp_file_to_cleanup)."""
    if ca_file is not None and ca_file.exists():
        return ca_file, None

    env_chain = os.environ.get("CERT_CHAIN") or os.environ.get("TRUST_CHAIN")
    if env_chain and Path(env_chain).exists():
        return Path(env_chain), None

    env_root = os.environ.get("TRUST_ROOT")
    root_path = Path(env_root) if env_root else (root_cert or DEFAULT_ROOT_CERT)
    issuing_path = issuing_cert or DEFAULT_ISSUING_CERT

    parts: list[str] = []
    if root_path.exists():
        parts.append(root_path.read_text(encoding="utf-8").strip())
    if issuing_path.exists():
        parts.append(issuing_path.read_text(encoding="utf-8").strip())

    if not parts:
        return None, None

    tmp = tempfile.NamedTemporaryFile("w", suffix=".pem", delete=False, encoding="utf-8")
    tmp.write("\n".join(parts) + "\n")
    tmp.close()
    tmp_path = Path(tmp.name)
    return tmp_path, tmp_path


def _resolve_crl_path(crl_file: Path | None = None) -> Path | None:
    if crl_file is not None and crl_file.exists():
        return crl_file
    env_crl = os.environ.get("CRL_PATH")
    if env_crl and Path(env_crl).exists():
        return Path(env_crl)
    if DEFAULT_CRL_PATH.exists():
        return DEFAULT_CRL_PATH
    return None


def verify_report(
    report_id: str,
    *,
    signed_dir: Path | None = None,
    ca_file: Path | None = None,
    crl_file: Path | None = None,
    require_crl: bool = False,
) -> dict[str, Any]:
    """Verify a signed PDF by report_id using the lab trust chain and CRL.

    Returns a dictionary compatible with both `contracts/README.md` (`status`, `reason`)
    and `portal/server.py` (`signature_status`, `reason`).
    """
    clean_id = report_id.strip()
    if not clean_id or "/" in clean_id or "\\" in clean_id or ".." in clean_id:
        return {
            "status": "invalid",
            "signature_status": "invalid",
            "reason": "Invalid report identifier.",
        }

    search_dir = signed_dir or Path(os.environ.get("REPORT_SIGNED_DIR", str(DEFAULT_SIGNED_DIR)))
    candidates = [
        search_dir / f"{clean_id}.signed.pdf",
        search_dir / f"{clean_id}.pdf",
    ]
    pdf_path = next((p for p in candidates if p.exists()), None)
    if pdf_path is None:
        return {
            "status": "indeterminate",
            "signature_status": "indeterminate",
            "reason": f"No signed PDF artifact found for report {clean_id} in {search_dir.name}/.",
        }

    resolved_ca, cleanup_ca = _resolve_ca_bundle(ca_file=ca_file)
    resolved_crl = _resolve_crl_path(crl_file=crl_file)

    try:
        result = verify_pdf_file(
            pdf_path=pdf_path,
            ca_file=resolved_ca,
            crl_file=resolved_crl,
            require_crl=require_crl,
        )
    finally:
        if cleanup_ca is not None:
            cleanup_ca.unlink(missing_ok=True)

    result["signature_status"] = result["status"]
    return result
