#!/usr/bin/env python3
"""Synthetic patient portal for Dhrubotara Diagnostics (HTTPS + HSTS + DB/Signing integration)."""

from __future__ import annotations

import argparse
from http.server import BaseHTTPRequestHandler
import html
import importlib.util
import json
from pathlib import Path
import sys
import threading
from typing import Any
from urllib.parse import parse_qs, urlparse

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent
for extra_path in (REPO_ROOT / "tls", REPO_ROOT / "database"):
    if str(extra_path) not in sys.path:
        sys.path.insert(0, str(extra_path))

from db import DEFAULT_DB_PATH, get_connection, get_report  # noqa: E402
from tls_config import (  # noqa: E402
    DEFAULT_SECURITY_HEADERS,
    HardenedTLSHTTPServer,
    append_security_log,
    build_server_ssl_context,
    create_http_redirect_server,
)

TEMPLATE = (HERE / "templates" / "index.html").read_text(encoding="utf-8")


def verify_report_via_signing_interface(
    report_id: str,
    *,
    db_path: Path,
    signing_dir: Path,
) -> tuple[int, dict[str, Any]]:
    """Verify a report using the database and the documented report-signing interface.

    Contract (final-task-plan.md D2-A07 / D3-S01):
    - If `report-signing/verifier.py` is present and exposes
      `verify_report(report_id, ...)` or `verify_pdf(...)`, invoke it.
    - Otherwise, check the synthetic report record in `database/` and return a
      documented `indeterminate` / scaffold-ready status without modifying A's directory.
    """
    report = None
    if db_path.exists():
        try:
            with get_connection(db_path) as conn:
                report = get_report(conn, report_id)
        except Exception:
            report = None

    verifier_path = signing_dir / "verifier.py"
    if verifier_path.exists():
        spec = importlib.util.spec_from_file_location("report_signing_verifier", verifier_path)
        if spec and spec.loader:
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
            if hasattr(module, "verify_report"):
                result = module.verify_report(report_id, require_crl=True, require_timestamp=True)
                payload = {k: result[k] for k in ("signature_status", "reason")}
                if report:
                    payload.update(patient_id=report["patient_id"], branch_id=report["branch_id"],
                                   report_status=report["status"])
                else:
                    payload.update(signature_status="indeterminate", reason="No matching stored report")
                return 200, {"report_id": report_id, "source": "report-signing", **payload}

    if report is not None:
        return 200, {
            "report_id": report_id,
            "patient_id": report["patient_id"],
            "branch_id": report["branch_id"],
            "report_status": report["status"],
            "signature_status": "indeterminate",
            "reason": "Report found in lab database; verification service unavailable.",
        }

    return 200, {
        "report_id": report_id,
        "signature_status": "indeterminate",
        "reason": f"Verification workflow scaffold ready for report {report_id}.",
    }


class PortalServer(HardenedTLSHTTPServer):
    """Hardened portal HTTP/HTTPS server."""

    def __init__(
        self,
        server_address: tuple[str, int],
        *,
        db_path: Path = DEFAULT_DB_PATH,
        signing_dir: Path = REPO_ROOT / "report-signing",
        tls_enabled: bool = False,
        **kwargs: Any,
    ) -> None:
        self.db_path = Path(db_path)
        self.signing_dir = Path(signing_dir)
        self.tls_enabled = tls_enabled
        super().__init__(server_address, PortalHandler, **kwargs)


class PortalHandler(BaseHTTPRequestHandler):
    server_version = "DhrubotaraLab/2.0"
    server: PortalServer  # type: ignore[assignment]

    def _send_security_headers(self) -> None:
        for header, value in DEFAULT_SECURITY_HEADERS.items():
            if header == "Strict-Transport-Security" and not self.server.tls_enabled:
                continue
            self.send_header(header, value)

    def _send_bytes(self, status: int, content_type: str, body: bytes) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self._send_security_headers()
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path == "/health":
            payload = {
                "status": "ok",
                "environment": "lab",
                "data": "synthetic",
                "tls": self.server.tls_enabled,
            }
            self._send_bytes(
                200,
                "application/json; charset=utf-8",
                (json.dumps(payload, separators=(",", ":")) + "\n").encode("utf-8"),
            )
            return

        if parsed.path.startswith("/api/reports/"):
            report_id = parsed.path[len("/api/reports/") :].strip("/")
            if not report_id or "/" in report_id:
                self._send_bytes(404, "application/json; charset=utf-8", b'{"error":"Not found."}\n')
                return
            status, payload = verify_report_via_signing_interface(
                report_id,
                db_path=self.server.db_path,
                signing_dir=self.server.signing_dir,
            )
            self._send_bytes(
                status,
                "application/json; charset=utf-8",
                (json.dumps(payload) + "\n").encode("utf-8"),
            )
            return

        if parsed.path not in ("/", "/index.html"):
            self.send_error(404)
            return

        self._send_bytes(200, "text/html; charset=utf-8", TEMPLATE.encode("utf-8"))

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path != "/verify":
            self.send_error(404)
            return
        length = int(self.headers.get("Content-Length", "0"))
        params = parse_qs(self.rfile.read(length).decode("utf-8"))
        report_id = html.escape(params.get("report_id", [""])[0].strip())
        if not report_id:
            status = 400
            body = b"400:Enter a synthetic report ID."
            append_security_log(
                self.server.security_log_path,
                {
                    "event": "portal_verify_rejected",
                    "outcome": "rejected",
                    "remote_addr": self.client_address[0] if self.client_address else "unknown",
                    "reason": "Empty report_id submitted to /verify.",
                },
            )
        else:
            status, result = verify_report_via_signing_interface(
                report_id,
                db_path=self.server.db_path,
                signing_dir=self.server.signing_dir,
            )
            body = f"{status}:{result['reason']} (report={report_id}, signature={result['signature_status']})".encode(
                "utf-8"
            )
        self._send_bytes(status, "text/plain; charset=utf-8", body)

    def log_message(self, fmt: str, *args: object) -> None:
        print("%s - %s" % (self.address_string(), fmt % args))


def create_portal_server(
    host: str = "127.0.0.1",
    port: int = 8443,
    *,
    tls: bool = False,
    certfile: Path | str | None = None,
    keyfile: Path | str | None = None,
    db_path: Path | str = DEFAULT_DB_PATH,
    signing_dir: Path | str = REPO_ROOT / "report-signing",
    security_log_path: Path | str | None = None,
) -> PortalServer:
    ssl_ctx = None
    if tls:
        if not certfile or not keyfile:
            raise ValueError("certfile and keyfile are required when tls=True")
        ssl_ctx, _ = build_server_ssl_context(certfile=certfile, keyfile=keyfile)
    return PortalServer(
        (host, port),
        db_path=Path(db_path),
        signing_dir=Path(signing_dir),
        tls_enabled=tls,
        ssl_context=ssl_ctx,
        security_log_path=Path(security_log_path) if security_log_path else None,
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Dhrubotara Diagnostics lab patient portal.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--tls", action="store_true", help="Enable HTTPS with hardened TLS 1.2+/1.3 and HSTS.")
    parser.add_argument("--cert", type=Path, default=REPO_ROOT / "tls" / "fixtures" / "server-portal.pem")
    parser.add_argument("--key", type=Path, default=REPO_ROOT / "tls" / "fixtures" / "private" / "server-portal.key")
    parser.add_argument("--redirect-port", type=int, default=None, help="Optional HTTP port that redirects to HTTPS.")
    parser.add_argument("--https-host", default="portal.dhrubotara.test", help="Target host for HTTP->HTTPS redirects.")
    parser.add_argument("--db", type=Path, default=DEFAULT_DB_PATH)
    parser.add_argument("--signing-dir", type=Path, default=REPO_ROOT / "report-signing")
    parser.add_argument("--security-log", type=Path, default=REPO_ROOT / "tls" / "logs" / "portal-security.jsonl")
    args = parser.parse_args()

    redirect_server = None
    if args.tls and args.redirect_port is not None:
        redirect_server = create_http_redirect_server(args.host, args.redirect_port, args.https_host, args.port)
        threading.Thread(target=redirect_server.serve_forever, daemon=True).start()
        print(f"HTTP->HTTPS redirect listening on http://{args.host}:{args.redirect_port}")

    server = create_portal_server(
        host=args.host,
        port=args.port,
        tls=args.tls,
        certfile=args.cert,
        keyfile=args.key,
        db_path=args.db,
        signing_dir=args.signing_dir,
        security_log_path=args.security_log,
    )
    scheme = "https" if args.tls else "http"
    print(f"Dhrubotara lab portal listening on {scheme}://{args.host}:{args.port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        if redirect_server is not None:
            redirect_server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
