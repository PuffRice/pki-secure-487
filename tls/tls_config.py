#!/usr/bin/env python3
"""Shared TLS, HSTS, mTLS, CRL, PQC, and security-logging helpers for S services."""

from __future__ import annotations

from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import subprocess
from pathlib import Path
import socket
import ssl
import tempfile
from typing import Any, Callable


# Hardened TLS 1.2 AEAD-only cipher suites (TLS 1.3 suites are enabled by default in OpenSSL).
HARDENED_TLS12_CIPHERS = ":".join(
    [
        "ECDHE-ECDSA-AES256-GCM-SHA384",
        "ECDHE-ECDSA-CHACHA20-POLY1305",
        "ECDHE-ECDSA-AES128-GCM-SHA256",
        "ECDHE-RSA-AES256-GCM-SHA384",
        "ECDHE-RSA-CHACHA20-POLY1305",
        "ECDHE-RSA-AES128-GCM-SHA256",
    ]
)

HSTS_HEADER_VALUE = "max-age=31536000; includeSubDomains"

DEFAULT_SECURITY_HEADERS = {
    "Strict-Transport-Security": HSTS_HEADER_VALUE,
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Cache-Control": "no-store",
}


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def append_security_log(log_path: Path | None, event: dict[str, Any]) -> None:
    """Append a structured JSONL security event (no private keys or secrets)."""
    if log_path is None:
        return
    log_path.parent.mkdir(parents=True, exist_ok=True)
    record = {"timestamp_utc": utc_now_iso(), **event}
    with log_path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(record) + "\n")


def extract_cert_identity(peercert: dict[str, Any] | None) -> str | None:
    """Extract the branch identity (CN, falling back to DNS SAN) from a verified peer cert."""
    if not peercert:
        return None
    for rdn in peercert.get("subject", ()):
        for key, value in rdn:
            if key == "commonName" and value:
                return str(value).strip()
    for san_type, san_val in peercert.get("subjectAltName", ()):
        if san_type == "DNS" and san_val:
            return str(san_val).strip()
    return None


def classify_tls_rejection(exc: BaseException) -> str:
    """Map an OpenSSL / Python ssl exception to a concise, actionable rejection reason."""
    msg = str(exc)
    lower = msg.lower()
    if "certificate revoked" in lower:
        return f"Client certificate revoked (CRL): {msg}"
    if "crl has expired" in lower or "unable to get certificate crl" in lower:
        return f"CRL unavailable or expired (fail-closed): {msg}"
    if "certificate has expired" in lower:
        return f"Client certificate expired: {msg}"
    if "unsuitable certificate purpose" in lower:
        return f"Client certificate EKU/profile mismatch: {msg}"
    if "peer did not return a certificate" in lower or "certificate required" in lower:
        return f"Missing required client certificate: {msg}"
    if "unknown ca" in lower or "self-signed" in lower or "unable to get local issuer" in lower:
        return f"Untrusted client certificate chain: {msg}"
    if "unsupported protocol" in lower or "no protocols available" in lower:
        return f"Legacy/unsupported TLS protocol rejected: {msg}"
    if "no shared cipher" in lower:
        return f"Weak/unsupported cipher suite rejected: {msg}"
    return f"TLS/mTLS handshake rejected: {msg}"


def build_server_ssl_context(
    *,
    certfile: Path | str,
    keyfile: Path | str,
    require_client_cert: bool = False,
    cafile: Path | str | None = None,
    crlfile: Path | str | None = None,
    min_version: ssl.TLSVersion = ssl.TLSVersion.TLSv1_2,
    ciphers: str = HARDENED_TLS12_CIPHERS,
) -> tuple[ssl.SSLContext, Path | None]:
    """Create a hardened TLS 1.2+/1.3 SSLContext, optionally enforcing mTLS + CRL.

    Returns (ssl_context, temp_combined_ca_crl_path_or_None).
    Note: OpenSSL 4.0.3 / Python 3.15 keeps hybrid X25519MLKEM768 enabled in TLS 1.3
    default groups when set_ecdh_curve() is not restricted to a single classical curve.
    """
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.minimum_version = min_version
    ctx.maximum_version = ssl.TLSVersion.TLSv1_3
    ctx.options |= ssl.OP_NO_COMPRESSION | ssl.OP_CIPHER_SERVER_PREFERENCE
    ctx.set_ciphers(ciphers)
    ctx.load_cert_chain(certfile=str(certfile), keyfile=str(keyfile))

    temp_bundle: Path | None = None
    if require_client_cert:
        if not cafile:
            raise ValueError("cafile is required when require_client_cert=True")
        ctx.verify_mode = ssl.CERT_REQUIRED
        ca_path = Path(cafile)
        if not ca_path.exists():
            raise FileNotFoundError(f"CA chain file not found: {ca_path}")

        if not crlfile:
            raise ValueError("mTLS requires a CRL path")
        crl_path = Path(crlfile)
        ctx.verify_flags |= ssl.VERIFY_CRL_CHECK_LEAF
        ctx.options |= ssl.OP_NO_TICKET
        ctx.num_tickets = 0
        raw = crl_path.read_bytes() if crl_path.exists() else b""
        if raw:
            with tempfile.NamedTemporaryFile("wb") as tmp:
                tmp.write(ca_path.read_bytes() + b"\n" + raw)
                tmp.flush()
                ctx.load_verify_locations(cafile=tmp.name)
        else:
            ctx.load_verify_locations(cafile=str(ca_path))

        # Replace the whole trust store on a CRL change. Never accumulate old CRLs.
        cutoff = None
        if raw:
            result = subprocess.run(["openssl", "crl", "-noout", "-lastupdate", "-dateopt",
                                     "iso_8601"], input=raw, check=True, capture_output=True)
            cutoff = datetime.fromisoformat(result.stdout.decode().strip().split("=",1)[1]
                                             .replace("Z","+00:00")).timestamp() + 900

        def refresh():
            current = crl_path.read_bytes() if crl_path.exists() else b""
            if current != raw:
                fresh, _ = build_server_ssl_context(certfile=certfile, keyfile=keyfile,
                    require_client_cert=True, cafile=cafile, crlfile=crlfile,
                    min_version=min_version, ciphers=ciphers)
                return fresh
            return None

        ctx.refresh_crl = refresh
        ctx.crl_cutoff = cutoff

    return ctx, temp_bundle


class HandshakeRejectedError(Exception):
    """Internal signal that a TLS/mTLS handshake failed and was already logged."""


class HardenedTLSHTTPServer(ThreadingHTTPServer):
    """ThreadingHTTPServer that performs per-connection TLS/mTLS wrapping and logs rejections."""

    def __init__(
        self,
        server_address: tuple[str, int],
        RequestHandlerClass: type[BaseHTTPRequestHandler],
        *,
        ssl_context: ssl.SSLContext | None = None,
        security_log_path: Path | None = None,
        on_tls_rejection: Callable[[str, str], None] | None = None,
        temp_ca_bundle: Path | None = None,
    ) -> None:
        self.ssl_context = ssl_context
        self.security_log_path = Path(security_log_path) if security_log_path else None
        self.on_tls_rejection = on_tls_rejection
        self._temp_ca_bundle = temp_ca_bundle
        super().__init__(server_address, RequestHandlerClass)

    def get_request(self) -> tuple[socket.socket, Any]:
        conn, addr = self.socket.accept()
        if self.ssl_context is None:
            return conn, addr
        try:
            if hasattr(self.ssl_context, "refresh_crl"):
                try:
                    self.ssl_context = self.ssl_context.refresh_crl() or self.ssl_context
                except (ValueError, subprocess.SubprocessError) as exc:
                    raise ssl.SSLError("Invalid CRL update") from exc
                cutoff = self.ssl_context.crl_cutoff
                if cutoff and datetime.now(timezone.utc).timestamp() >= cutoff:
                    raise ssl.SSLError("CRL has expired")
            ssl_conn = self.ssl_context.wrap_socket(conn, server_side=True)
            return ssl_conn, addr
        except (ssl.SSLError, OSError) as exc:
            reason = classify_tls_rejection(exc)
            remote_ip = addr[0] if addr else "unknown"
            append_security_log(
                self.security_log_path,
                {
                    "event": "tls_handshake_rejected",
                    "outcome": "rejected",
                    "remote_addr": remote_ip,
                    "reason": reason,
                },
            )
            if self.on_tls_rejection is not None:
                try:
                    self.on_tls_rejection(remote_ip, reason)
                except Exception:
                    pass
            try:
                conn.close()
            except OSError:
                pass
            raise HandshakeRejectedError(reason) from exc

    def handle_error(self, request: Any, client_address: Any) -> None:
        # Suppress noisy tracebacks for expected TLS/mTLS handshake rejections.
        import sys

        exc_type, _, _ = sys.exc_info()
        if exc_type is HandshakeRejectedError:
            return
        super().handle_error(request, client_address)

    def process_request(self, request: Any, client_address: Any) -> None:
        # If get_request raises HandshakeRejectedError, handle_error is called by BaseServer.
        super().process_request(request, client_address)

    def _handle_request_noblock(self) -> None:
        try:
            request, client_address = self.get_request()
        except HandshakeRejectedError:
            return
        except OSError:
            return
        if self.verify_request(request, client_address):
            try:
                self.process_request(request, client_address)
            except Exception:
                self.handle_error(request, client_address)
                self.shutdown_request(request)
            except BaseException:
                self.shutdown_request(request)
                raise
        else:
            self.shutdown_request(request)

    def server_close(self) -> None:
        super().server_close()
        if self._temp_ca_bundle is not None and self._temp_ca_bundle.exists():
            try:
                self._temp_ca_bundle.unlink()
            except OSError:
                pass


def create_http_redirect_server(
    host: str,
    http_port: int,
    https_host: str,
    https_port: int,
) -> ThreadingHTTPServer:
    """Create an HTTP listener that redirects all requests to HTTPS (TC15 / CR5)."""

    class RedirectHandler(BaseHTTPRequestHandler):
        server_version = "DhrubotaraRedirect/1.0"

        def _redirect(self) -> None:
            port_suffix = "" if https_port == 443 else f":{https_port}"
            location = f"https://{https_host}{port_suffix}{self.path}"
            body = f"Redirecting to {location}\n".encode("utf-8")
            self.send_response(308)
            self.send_header("Location", location)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:
            self._redirect()

        def do_POST(self) -> None:
            self._redirect()

        def do_HEAD(self) -> None:
            self._redirect()

        def log_message(self, fmt: str, *args: object) -> None:
            pass

    return ThreadingHTTPServer((host, http_port), RedirectHandler)
