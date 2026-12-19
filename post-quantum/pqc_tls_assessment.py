#!/usr/bin/env python3
"""Assess and verify hybrid PQC (X25519MLKEM768) TLS 1.3 support (D2-S09, D3-S08, D3-S09 / EX3)."""

from __future__ import annotations

import json
from pathlib import Path
import socket
import ssl
import subprocess
import sys
import threading
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT / "tls") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "tls"))

from tls_config import build_server_ssl_context  # noqa: E402


def assess_pqc_capabilities() -> dict[str, Any]:
    """Inspect OpenSSL / Python ssl KEM and hybrid group support."""
    openssl_ver = subprocess.run(
        ["openssl", "version"], capture_output=True, text=True, check=True
    ).stdout.strip()
    kem_out = subprocess.run(
        ["openssl", "list", "-kem-algorithms"], capture_output=True, text=True, check=True
    ).stdout
    has_x25519mlkem768 = "X25519MLKEM768" in kem_out
    has_mlkem768 = "ML-KEM-768" in kem_out

    # Check Python's set_ecdh_curve limitation vs native OpenSSL 4.0 TLS 1.3 group negotiation
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    set_ecdh_curve_supports_hybrid = True
    set_ecdh_curve_error = None
    try:
        ctx.set_ecdh_curve("X25519MLKEM768")
    except ValueError as exc:
        set_ecdh_curve_supports_hybrid = False
        set_ecdh_curve_error = str(exc)

    return {
        "python_version": sys.version.split()[0],
        "python_ssl_openssl_version": ssl.OPENSSL_VERSION,
        "openssl_cli_version": openssl_ver,
        "ml_kem_768_available": has_mlkem768,
        "x25519mlkem768_available": has_x25519mlkem768,
        "python_set_ecdh_curve_supports_hybrid": set_ecdh_curve_supports_hybrid,
        "python_set_ecdh_curve_error": set_ecdh_curve_error,
    }


def verify_hybrid_tls_negotiation(
    certfile: Path,
    keyfile: Path,
    cafile: Path,
    preferred_group: str = "X25519MLKEM768",
) -> dict[str, Any]:
    """Start a local hardened TLS 1.3 server and verify negotiated group with openssl s_client."""
    ctx, _ = build_server_ssl_context(certfile=certfile, keyfile=keyfile)
    srv_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    srv_sock.bind(("127.0.0.1", 0))
    port = srv_sock.getsockname()[1]
    srv_sock.listen(2)

    server_seen: dict[str, Any] = {}

    def _serve_one() -> None:
        try:
            conn, _ = srv_sock.accept()
            with ctx.wrap_socket(conn, server_side=True) as tls_conn:
                server_seen["version"] = tls_conn.version()
                server_seen["cipher"] = tls_conn.cipher()
                tls_conn.recv(64)
        finally:
            srv_sock.close()

    thread = threading.Thread(target=_serve_one, daemon=True)
    thread.start()

    proc = subprocess.run(
        [
            "openssl",
            "s_client",
            "-connect",
            f"127.0.0.1:{port}",
            "-CAfile",
            str(cafile),
            "-groups",
            preferred_group,
            "-brief",
        ],
        input="Q\n",
        capture_output=True,
        text=True,
        timeout=10,
    )
    thread.join(timeout=5)

    combined = proc.stdout + "\n" + proc.stderr
    negotiated_group = None
    protocol_version = None
    ciphersuite = None
    for line in combined.splitlines():
        if "Negotiated TLS1.3 group:" in line:
            negotiated_group = line.split(":", 1)[1].strip()
        elif "Protocol version:" in line:
            protocol_version = line.split(":", 1)[1].strip()
        elif "Ciphersuite:" in line:
            ciphersuite = line.split(":", 1)[1].strip()

    return {
        "requested_group": preferred_group,
        "negotiated_group": negotiated_group,
        "protocol_version": protocol_version or server_seen.get("version"),
        "ciphersuite": ciphersuite,
        "returncode": proc.returncode,
        "hybrid_negotiated": negotiated_group == preferred_group,
    }


def main() -> int:
    fixtures = REPO_ROOT / "tls" / "fixtures"
    keys = REPO_ROOT / "deployment" / "services" / "keys"
    report = {
        "assessment": assess_pqc_capabilities(),
        "negotiation_test": verify_hybrid_tls_negotiation(
            certfile=fixtures / "server-portal.pem",
            keyfile=keys / "server-portal.key",
            cafile=fixtures / "ca-chain.pem",
        ),
    }
    print(json.dumps(report, indent=2))
    return 0 if report["negotiation_test"]["hybrid_negotiated"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
