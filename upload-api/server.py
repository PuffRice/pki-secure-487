#!/usr/bin/env python3
"""Branch Result Upload API for Dhrubotara Diagnostics (synthetic lab only).

Owner: Member A (Day 1 scaffold) -> Handed over to Member S (Day 2+).
Day 1 runs over local HTTP for scaffolding and contract verification.
Day 2 (Member S) terminates mTLS in front of or directly on this service,
validates client certificates + CRL, and supplies the verified branch identity.
"""

from __future__ import annotations

import argparse
import hashlib
from http.server import BaseHTTPRequestHandler
import json
import os
from pathlib import Path
import ssl
import sys
from typing import Any
from urllib.parse import parse_qs, urlparse

REPO_ROOT = Path(__file__).resolve().parent.parent
for extra_dir in (REPO_ROOT / "database", REPO_ROOT / "tls"):
    if str(extra_dir) not in sys.path:
        sys.path.insert(0, str(extra_dir))

# pyrefly: ignore[missing-import]
from db import (  # noqa: E402
    DEFAULT_DB_PATH,
    DuplicateReportError,
    get_branch_by_identity,
    get_connection,
    get_report,
    init_db,
    insert_report,
    list_reports,
    record_audit_event,
)
from tls_config import (  # noqa: E402
    DEFAULT_SECURITY_HEADERS,
    HardenedTLSHTTPServer,
    append_security_log,
    build_server_ssl_context,
    extract_cert_identity,
)

MAX_BODY_BYTES = 1024 * 1024  # 1 MiB
FORBIDDEN_BRANCH_FIELDS = frozenset(
    {"branch_id", "branch", "branch_code", "branch_cn", "client_branch", "source_branch"}
)


def validate_upload_payload(payload: Any) -> tuple[dict[str, Any] | None, str | None]:
    """Validate POST /v1/uploads JSON against contracts/README.md.

    Returns (cleaned_payload, error_message).
    """
    if not isinstance(payload, dict):
        return None, "Request body must be a JSON object."

    supplied_branch_keys = sorted(FORBIDDEN_BRANCH_FIELDS.intersection(payload.keys()))
    if supplied_branch_keys:
        return (
            None,
            "Client-supplied branch identity is forbidden "
            f"({', '.join(supplied_branch_keys)}); branch is derived from mTLS certificate.",
        )

    report_id = payload.get("report_id")
    if not isinstance(report_id, str) or not report_id.strip():
        return None, "Field 'report_id' must be a non-empty string."

    patient_id = payload.get("patient_id")
    if not isinstance(patient_id, str) or not patient_id.strip():
        return None, "Field 'patient_id' must be a non-empty string."

    results = payload.get("results")
    if not isinstance(results, list) or len(results) == 0:
        return None, "Field 'results' must be a non-empty array."

    cleaned_results: list[dict[str, str]] = []
    for idx, item in enumerate(results):
        if not isinstance(item, dict):
            return None, f"results[{idx}] must be an object."
        cleaned_item: dict[str, str] = {}
        for field in ("test", "value", "unit"):
            val = item.get(field)
            if not isinstance(val, str) or not val.strip():
                return (
                    None,
                    f"results[{idx}].{field} must be a non-empty string.",
                )
            cleaned_item[field] = val.strip()
        ref_range = item.get("reference_range")
        if ref_range is not None:
            if not isinstance(ref_range, str) or not ref_range.strip():
                return None, f"results[{idx}].reference_range must be a non-empty string when provided."
            cleaned_item["reference_range"] = ref_range.strip()
        cleaned_results.append(cleaned_item)

    return (
        {
            "report_id": report_id.strip(),
            "patient_id": patient_id.strip(),
            "results": cleaned_results,
        },
        None,
    )


class UploadAPIServer(HardenedTLSHTTPServer):
    """HTTP/HTTPS+mTLS server carrying database path and mTLS identity configuration."""

    def __init__(
        self,
        server_address: tuple[str, int],
        db_path: Path,
        trusted_branch_header: str = "X-Authenticated-Branch",
        dev_branch: str | None = None,
        quiet: bool = False,
        tls_enabled: bool = False,
        mtls_enabled: bool = False,
        ssl_context: ssl.SSLContext | None = None,
        security_log_path: Path | None = None,
        temp_ca_bundle: Path | None = None,
    ) -> None:
        self.db_path = Path(db_path)
        self.trusted_branch_header = trusted_branch_header
        self.dev_branch = dev_branch
        self.quiet = quiet
        self.tls_enabled = tls_enabled
        self.mtls_enabled = mtls_enabled

        def _record_tls_rejection(remote_ip: str, reason: str) -> None:
            with get_connection(self.db_path) as conn:
                record_audit_event(
                    conn=conn,
                    branch_identity=None,
                    report_id=None,
                    outcome="rejected",
                    http_status=495,
                    reason=reason,
                    remote_addr=remote_ip,
                )

        super().__init__(
            server_address,
            UploadAPIHandler,
            ssl_context=ssl_context,
            security_log_path=security_log_path,
            on_tls_rejection=_record_tls_rejection,
            temp_ca_bundle=temp_ca_bundle,
        )


class UploadAPIHandler(BaseHTTPRequestHandler):
    server_version = "DhrubotaraUploadAPI/2.0"
    server: UploadAPIServer  # type: ignore[assignment]

    def _send_json(self, status: int, data: dict[str, Any]) -> None:
        body = (json.dumps(data) + "\n").encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        for header, value in DEFAULT_SECURITY_HEADERS.items():
            if header == "Strict-Transport-Security" and not self.server.tls_enabled:
                continue
            self.send_header(header, value)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _audit(
        self,
        *,
        branch_identity: str | None,
        report_id: str | None,
        outcome: str,
        http_status: int,
        reason: str,
    ) -> None:
        remote_addr = self.client_address[0] if self.client_address else None
        with get_connection(self.server.db_path) as conn:
            record_audit_event(
                conn=conn,
                branch_identity=branch_identity,
                report_id=report_id,
                outcome=outcome,
                http_status=http_status,
                reason=reason,
                remote_addr=remote_addr,
            )
        if not self.server.quiet:
            print(
                json.dumps(
                    {
                        "event": "upload_attempt",
                        "outcome": outcome,
                        "http_status": http_status,
                        "branch_identity": branch_identity,
                        "report_id": report_id,
                        "reason": reason,
                        "remote_addr": remote_addr,
                    }
                )
            )
        if outcome == "rejected":
            append_security_log(
                self.server.security_log_path,
                {
                    "event": "upload_rejected",
                    "outcome": outcome,
                    "http_status": http_status,
                    "branch_identity": branch_identity,
                    "report_id": report_id,
                    "reason": reason,
                    "remote_addr": remote_addr,
                },
            )

    def resolve_branch_identity(self) -> str | None:
        """Resolve verified branch identity from direct mTLS or trusted reverse-proxy header."""
        if self.server.mtls_enabled and isinstance(self.connection, ssl.SSLSocket):
            return extract_cert_identity(self.connection.getpeercert())
        header_val = self.headers.get(self.server.trusted_branch_header)
        if header_val and header_val.strip():
            return header_val.strip()
        if self.server.dev_branch:
            return self.server.dev_branch
        return None

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = parsed.path

        if path == "/health":
            self._send_json(
                200,
                {
                    "status": "ok",
                    "service": "upload-api",
                    "environment": "lab",
                    "data": "synthetic",
                },
            )
            return

        if path == "/v1/uploads":
            qs = parse_qs(parsed.query)
            patient_id = qs.get("patient_id", [None])[0]
            branch_id = qs.get("branch_id", [None])[0]
            with get_connection(self.server.db_path) as conn:
                reports = list_reports(conn, patient_id=patient_id, branch_id=branch_id)
            self._send_json(200, {"reports": reports, "count": len(reports)})
            return

        if path.startswith("/v1/uploads/"):
            report_id = path[len("/v1/uploads/") :].strip("/")
            if not report_id or "/" in report_id:
                self._send_json(404, {"error": "Not found."})
                return
            with get_connection(self.server.db_path) as conn:
                report = get_report(conn, report_id)
            if report is None:
                self._send_json(404, {"error": f"Report '{report_id}' not found."})
                return
            self._send_json(200, report)
            return

        self._send_json(404, {"error": "Endpoint not found."})

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        if parsed.path != "/v1/uploads":
            self._send_json(404, {"error": "Endpoint not found."})
            return

        # 1. Verify authenticated branch identity (from mTLS layer)
        branch_identity = self.resolve_branch_identity()
        if not branch_identity:
            reason = "Missing authenticated branch identity."
            self._audit(
                branch_identity=None,
                report_id=None,
                outcome="rejected",
                http_status=401,
                reason=reason,
            )
            self._send_json(401, {"error": reason})
            return

        with get_connection(self.server.db_path) as conn:
            branch = get_branch_by_identity(conn, branch_identity)

        if branch is None:
            reason = f"Authenticated identity '{branch_identity}' is not a registered branch."
            self._audit(
                branch_identity=branch_identity,
                report_id=None,
                outcome="rejected",
                http_status=403,
                reason=reason,
            )
            self._send_json(403, {"error": reason})
            return

        if branch["status"] != "active":
            reason = (
                f"Branch '{branch['branch_id']}' has status '{branch['status']}' "
                "and is not authorized to upload."
            )
            self._audit(
                branch_identity=branch_identity,
                report_id=None,
                outcome="rejected",
                http_status=403,
                reason=reason,
            )
            self._send_json(403, {"error": reason})
            return

        # 2. Enforce Content-Type: application/json
        content_type = self.headers.get("Content-Type", "")
        media_type = content_type.split(";", 1)[0].strip().lower()
        if media_type != "application/json":
            reason = "Content-Type must be application/json."
            self._audit(
                branch_identity=branch["branch_id"],
                report_id=None,
                outcome="rejected",
                http_status=400,
                reason=reason,
            )
            self._send_json(400, {"error": reason})
            return

        # 3. Read and parse JSON body
        try:
            content_length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            content_length = -1

        if content_length <= 0 or content_length > MAX_BODY_BYTES:
            reason = f"Invalid Content-Length (must be between 1 and {MAX_BODY_BYTES} bytes)."
            self._audit(
                branch_identity=branch["branch_id"],
                report_id=None,
                outcome="rejected",
                http_status=400,
                reason=reason,
            )
            self._send_json(400, {"error": reason})
            return

        raw_body = self.rfile.read(content_length)
        try:
            payload = json.loads(raw_body.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            reason = "Request body is not valid UTF-8 JSON."
            self._audit(
                branch_identity=branch["branch_id"],
                report_id=None,
                outcome="rejected",
                http_status=400,
                reason=reason,
            )
            self._send_json(400, {"error": reason})
            return

        # 4. Validate payload schema and reject client-supplied branch identity
        cleaned, error = validate_upload_payload(payload)
        if error or cleaned is None:
            candidate_report_id = (
                payload.get("report_id")
                if isinstance(payload, dict) and isinstance(payload.get("report_id"), str)
                else None
            )
            self._audit(
                branch_identity=branch["branch_id"],
                report_id=candidate_report_id,
                outcome="rejected",
                http_status=400,
                reason=error or "Invalid upload payload.",
            )
            self._send_json(400, {"error": error or "Invalid upload payload."})
            return

        # 5. Store report atomically
        payload_sha256 = hashlib.sha256(
            json.dumps(cleaned, sort_keys=True).encode("utf-8")
        ).hexdigest()
        try:
            with get_connection(self.server.db_path) as conn:
                result = insert_report(
                    conn=conn,
                    report_id=cleaned["report_id"],
                    patient_id=cleaned["patient_id"],
                    branch_id=branch["branch_id"],
                    results=cleaned["results"],
                    payload_sha256=payload_sha256,
                )
        except DuplicateReportError:
            reason = f"Report '{cleaned['report_id']}' already exists."
            self._audit(
                branch_identity=branch["branch_id"],
                report_id=cleaned["report_id"],
                outcome="rejected",
                http_status=409,
                reason=reason,
            )
            self._send_json(409, {"error": reason})
            return

        self._audit(
            branch_identity=branch["branch_id"],
            report_id=cleaned["report_id"],
            outcome="accepted",
            http_status=201,
            reason="Report stored.",
        )
        self._send_json(201, result)

    def log_message(self, fmt: str, *args: object) -> None:
        if not self.server.quiet:
            print("%s - %s" % (self.address_string(), fmt % args))


def create_server(
    host: str = "127.0.0.1",
    port: int = 8081,
    db_path: Path | str = DEFAULT_DB_PATH,
    trusted_branch_header: str = "X-Authenticated-Branch",
    dev_branch: str | None = None,
    quiet: bool = False,
    tls: bool = False,
    mtls: bool = False,
    certfile: Path | str | None = None,
    keyfile: Path | str | None = None,
    cafile: Path | str | None = None,
    crlfile: Path | str | None = None,
    security_log_path: Path | str | None = None,
) -> UploadAPIServer:
    init_db(db_path, reset=False)
    ssl_ctx = None
    temp_bundle = None
    if tls or mtls:
        if not certfile or not keyfile:
            raise ValueError("certfile and keyfile are required when tls/mtls is enabled")
        ssl_ctx, temp_bundle = build_server_ssl_context(
            certfile=certfile,
            keyfile=keyfile,
            require_client_cert=mtls,
            cafile=cafile,
            crlfile=crlfile,
        )
    return UploadAPIServer(
        (host, port),
        db_path=Path(db_path),
        trusted_branch_header=trusted_branch_header,
        dev_branch=dev_branch,
        quiet=quiet,
        tls_enabled=(tls or mtls),
        mtls_enabled=mtls,
        ssl_context=ssl_ctx,
        security_log_path=Path(security_log_path) if security_log_path else None,
        temp_ca_bundle=temp_bundle,
    )


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Run the Dhrubotara Diagnostics Branch Upload API."
    )
    parser.add_argument("--host", default=os.environ.get("UPLOAD_API_HOST", "127.0.0.1"))
    parser.add_argument(
        "--port", type=int, default=int(os.environ.get("UPLOAD_API_PORT", "8081"))
    )
    parser.add_argument(
        "--db",
        type=Path,
        default=Path(os.environ.get("UPLOAD_API_DB", str(DEFAULT_DB_PATH))),
        help="Path to SQLite database file.",
    )
    parser.add_argument(
        "--trusted-branch-header",
        default=os.environ.get("UPLOAD_API_BRANCH_HEADER", "X-Authenticated-Branch"),
        help="Header injected by the mTLS terminator containing the verified branch CN/ID.",
    )
    parser.add_argument(
        "--dev-branch",
        default=None,
        help="Day 1 local smoke-test fallback branch identity ONLY. Never enable behind mTLS.",
    )
    parser.add_argument("--tls", action="store_true", help="Enable HTTPS (TLS 1.2+/1.3 + HSTS).")
    parser.add_argument("--mtls", action="store_true", help="Enable mutual TLS + CRL enforcement.")
    parser.add_argument("--cert", type=Path, default=REPO_ROOT / "tls" / "fixtures" / "api-upload.pem")
    parser.add_argument("--key", type=Path, default=REPO_ROOT / "deployment" / "services" / "keys" / "api-upload.key")
    parser.add_argument("--ca", type=Path, default=REPO_ROOT / "tls" / "fixtures" / "ca-chain.pem")
    parser.add_argument("--crl", type=Path, default=REPO_ROOT / "tls" / "fixtures" / "issuing.crl.pem")
    parser.add_argument("--security-log", type=Path, default=REPO_ROOT / "tls" / "logs" / "upload-api-security.jsonl")
    args = parser.parse_args()

    server = create_server(
        host=args.host,
        port=args.port,
        db_path=args.db,
        trusted_branch_header=args.trusted_branch_header,
        dev_branch=args.dev_branch,
        tls=args.tls,
        mtls=args.mtls,
        certfile=args.cert,
        keyfile=args.key,
        cafile=args.ca,
        crlfile=args.crl,
        security_log_path=args.security_log,
    )
    scheme = "https" if (args.tls or args.mtls) else "http"
    print(
        f"Dhrubotara lab Upload API listening on {scheme}://{args.host}:{args.port} "
        f"(db={args.db}, mtls={args.mtls})"
    )
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
