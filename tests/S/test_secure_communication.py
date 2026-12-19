#!/usr/bin/env python3
"""Comprehensive Day 2 & Day 3 validation tests for Member S (TC03, TC11-TC22, TC30, TC32)."""

from __future__ import annotations

import http.client
import json
from pathlib import Path
import shutil
import socket
import ssl
import subprocess
import sys
import tempfile
import threading
import unittest

REPO_ROOT = Path(__file__).resolve().parents[2]
for p in (
    REPO_ROOT / "portal",
    REPO_ROOT / "upload-api",
    REPO_ROOT / "database",
    REPO_ROOT / "tls",
    REPO_ROOT / "monitoring",
    REPO_ROOT / "post-quantum",
):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from db import get_connection, init_db, load_synthetic_fixtures  # noqa: E402
from expiry_monitor import scan_directory  # noqa: E402
from portal.server import create_portal_server  # noqa: E402
from pqc_tls_assessment import assess_pqc_capabilities, verify_hybrid_tls_negotiation  # noqa: E402
from tls_config import create_http_redirect_server  # noqa: E402
from server import create_server as create_upload_server  # noqa: E402


FIXTURES = REPO_ROOT / "tls" / "fixtures"
KEYS = REPO_ROOT / "deployment" / "services" / "keys"


class _FixedHostHTTPSConnection(http.client.HTTPSConnection):
    """Connect to 127.0.0.1:<port> while verifying TLS against a .test SNI/hostname."""

    def __init__(self, connect_host: str, port: int, *, sni_hostname: str, context: ssl.SSLContext):
        super().__init__(connect_host, port, context=context, timeout=5)
        self._sni_hostname = sni_hostname

    def connect(self) -> None:
        sock = socket.create_connection((self.host, self.port), self.timeout, self.source_address)
        self.sock = self._context.wrap_socket(sock, server_hostname=self._sni_hostname)


def _client_ctx(*, cert: Path | None = None, key: Path | None = None, check_hostname: bool = True) -> ssl.SSLContext:
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.load_verify_locations(cafile=str(FIXTURES / "ca-chain.pem"))
    ctx.check_hostname = check_hostname
    if cert and key:
        ctx.load_cert_chain(certfile=str(cert), keyfile=str(key))
    return ctx


class SecureCommunicationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if not (FIXTURES / "server-portal.pem").exists():
            subprocess.run(["bash", str(REPO_ROOT / "tls" / "setup_local_fixtures.sh")], check=True)

        cls.tmpdir = Path(tempfile.mkdtemp(prefix="dhrubotara_s_test_"))
        cls.db_path = cls.tmpdir / "test_lab.db"
        init_db(cls.db_path, reset=True)
        load_synthetic_fixtures(cls.db_path)

        cls.portal_log = cls.tmpdir / "portal-security.jsonl"
        cls.api_log = cls.tmpdir / "upload-api-security.jsonl"

        cls.portal = create_portal_server(
            host="127.0.0.1",
            port=0,
            tls=True,
            certfile=FIXTURES / "server-portal.pem",
            keyfile=KEYS / "server-portal.key",
            db_path=cls.db_path,
            security_log_path=cls.portal_log,
        )
        cls.portal_port = cls.portal.server_address[1]
        threading.Thread(target=cls.portal.serve_forever, daemon=True).start()

        cls.redirect_srv = create_http_redirect_server(
            "127.0.0.1", 0, "portal.dhrubotara.test", cls.portal_port
        )
        cls.redirect_port = cls.redirect_srv.server_address[1]
        threading.Thread(target=cls.redirect_srv.serve_forever, daemon=True).start()

        cls.api = create_upload_server(
            host="127.0.0.1",
            port=0,
            db_path=cls.db_path,
            quiet=True,
            tls=True,
            mtls=True,
            certfile=FIXTURES / "api-upload.pem",
            keyfile=KEYS / "api-upload.key",
            cafile=FIXTURES / "ca-chain.pem",
            crlfile=FIXTURES / "issuing.crl.pem",
            security_log_path=cls.api_log,
        )
        cls.api_port = cls.api.server_address[1]
        threading.Thread(target=cls.api.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.portal.server_close()
        cls.redirect_srv.server_close()
        cls.api.server_close()
        shutil.rmtree(cls.tmpdir, ignore_errors=True)

    def _report_count(self) -> int:
        with get_connection(self.db_path) as conn:
            return conn.execute("SELECT COUNT(*) FROM reports").fetchone()[0]

    def _audit_reasons(self) -> list[str]:
        with get_connection(self.db_path) as conn:
            rows = conn.execute("SELECT reason FROM upload_audit_log ORDER BY id DESC").fetchall()
            return [r["reason"] for r in rows]

    # TC12: Valid HTTPS portal + HSTS
    def test_tc12_valid_https_portal_and_hsts(self) -> None:
        conn = _FixedHostHTTPSConnection(
            "127.0.0.1",
            self.portal_port,
            sni_hostname="portal.dhrubotara.test",
            context=_client_ctx(),
        )
        conn.request("GET", "/health")
        resp = conn.getresponse()
        body = json.loads(resp.read().decode("utf-8"))
        self.assertEqual(resp.status, 200)
        self.assertTrue(body["tls"])
        self.assertEqual(
            resp.getheader("Strict-Transport-Security"),
            "max-age=31536000; includeSubDomains",
        )
        self.assertEqual(resp.getheader("X-Content-Type-Options"), "nosniff")
        conn.close()

    # TC03: Hostname mismatch rejected
    def test_tc03_hostname_mismatch_rejected(self) -> None:
        conn = _FixedHostHTTPSConnection(
            "127.0.0.1",
            self.portal_port,
            sni_hostname="wrong-host.dhrubotara.test",
            context=_client_ctx(),
        )
        with self.assertRaises(ssl.SSLCertVerificationError):
            conn.request("GET", "/health")
        conn.close()

    # TC13: Legacy TLS 1.0 / 1.1 rejected
    def test_tc13_legacy_tls_rejected(self) -> None:
        for flag in ("-tls1", "-tls1_1"):
            proc = subprocess.run(
                ["openssl", "s_client", "-connect", f"127.0.0.1:{self.portal_port}", flag],
                input="Q\n",
                capture_output=True,
                text=True,
                timeout=5,
            )
            self.assertNotEqual(proc.returncode, 0, f"Expected {flag} to be rejected")

    # TC14: Weak cipher suite rejected
    def test_tc14_weak_cipher_rejected(self) -> None:
        proc = subprocess.run(
            [
                "openssl",
                "s_client",
                "-connect",
                f"127.0.0.1:{self.portal_port}",
                "-tls1_2",
                "-cipher",
                "AES256-SHA:DES-CBC3-SHA:RC4-SHA",
            ],
            input="Q\n",
            capture_output=True,
            text=True,
            timeout=5,
        )
        self.assertNotEqual(proc.returncode, 0)

    # TC15: HTTP -> HTTPS redirect
    def test_tc15_http_redirects_to_https(self) -> None:
        conn = http.client.HTTPConnection("127.0.0.1", self.redirect_port, timeout=5)
        conn.request("GET", "/?check=1")
        resp = conn.getresponse()
        resp.read()
        self.assertIn(resp.status, (301, 308))
        self.assertEqual(
            resp.getheader("Location"),
            f"https://portal.dhrubotara.test:{self.portal_port}/?check=1",
        )
        conn.close()

    # TC16 & TC32: Valid branch mTLS upload + DB mapping + End-to-end portal retrieval
    def test_tc16_tc32_valid_mtls_upload_and_e2e_portal_lookup(self) -> None:
        payload = {
            "report_id": "REP-E2E-201",
            "patient_id": "SYN-001",
            "results": [{"test": "Hemoglobin", "value": "14.1", "unit": "g/dL"}],
        }
        conn = _FixedHostHTTPSConnection(
            "127.0.0.1",
            self.api_port,
            sni_hostname="api.dhrubotara.test",
            context=_client_ctx(
                cert=FIXTURES / "branch-01.pem",
                key=KEYS / "branch-01.key",
            ),
        )
        conn.request(
            "POST",
            "/v1/uploads",
            body=json.dumps(payload),
            headers={"Content-Type": "application/json"},
        )
        resp = conn.getresponse()
        data = json.loads(resp.read().decode("utf-8"))
        conn.close()
        self.assertEqual(resp.status, 201)
        self.assertEqual(data["report_id"], "REP-E2E-201")

        # Verify in portal over HTTPS (TC32)
        pconn = _FixedHostHTTPSConnection(
            "127.0.0.1",
            self.portal_port,
            sni_hostname="portal.dhrubotara.test",
            context=_client_ctx(),
        )
        pconn.request("GET", "/api/reports/REP-E2E-201")
        presp = pconn.getresponse()
        pdata = json.loads(presp.read().decode("utf-8"))
        pconn.close()
        self.assertEqual(presp.status, 200)
        self.assertEqual(pdata["branch_id"], "branch-01")
        self.assertEqual(pdata["patient_id"], "SYN-001")

    # TC17-TC21: 5 mTLS / authorization rejection cases + no DB storage + logged
    def test_tc17_to_tc21_mtls_rejections_not_stored_and_logged(self) -> None:
        before_count = self._report_count()

        # TC17: Missing client cert
        with self.assertRaises((ssl.SSLError, ConnectionResetError, BrokenPipeError)):
            c = _FixedHostHTTPSConnection(
                "127.0.0.1", self.api_port, sni_hostname="api.dhrubotara.test", context=_client_ctx()
            )
            try:
                c.request("POST", "/v1/uploads", body="{}", headers={"Content-Type": "application/json"})
                c.getresponse()
            finally:
                c.close()

        # TC18: Untrusted client cert (Rogue CA)
        with self.assertRaises((ssl.SSLError, ConnectionResetError, BrokenPipeError)):
            c = _FixedHostHTTPSConnection(
                "127.0.0.1",
                self.api_port,
                sni_hostname="api.dhrubotara.test",
                context=_client_ctx(
                    cert=FIXTURES / "branch-untrusted.pem",
                    key=KEYS / "branch-untrusted.key",
                ),
            )
            try:
                c.request("POST", "/v1/uploads", body="{}", headers={"Content-Type": "application/json"})
                c.getresponse()
            finally:
                c.close()

        # TC19: Expired client cert
        with self.assertRaises((ssl.SSLError, ConnectionResetError, BrokenPipeError)):
            c = _FixedHostHTTPSConnection(
                "127.0.0.1",
                self.api_port,
                sni_hostname="api.dhrubotara.test",
                context=_client_ctx(
                    cert=FIXTURES / "branch-expired.pem",
                    key=KEYS / "branch-expired.key",
                ),
            )
            try:
                c.request("POST", "/v1/uploads", body="{}", headers={"Content-Type": "application/json"})
                c.getresponse()
            finally:
                c.close()

        # TC20: Revoked client cert (CRL check)
        with self.assertRaises((ssl.SSLError, ConnectionResetError, BrokenPipeError)):
            c = _FixedHostHTTPSConnection(
                "127.0.0.1",
                self.api_port,
                sni_hostname="api.dhrubotara.test",
                context=_client_ctx(
                    cert=FIXTURES / "branch-revoked.pem",
                    key=KEYS / "branch-revoked.key",
                ),
            )
            try:
                c.request("POST", "/v1/uploads", body="{}", headers={"Content-Type": "application/json"})
                c.getresponse()
            finally:
                c.close()

        # TC21a: Wrong client profile (serverAuth EKU)
        with self.assertRaises((ssl.SSLError, ConnectionResetError, BrokenPipeError)):
            c = _FixedHostHTTPSConnection(
                "127.0.0.1",
                self.api_port,
                sni_hostname="api.dhrubotara.test",
                context=_client_ctx(
                    cert=FIXTURES / "branch-wrong-profile.pem",
                    key=KEYS / "branch-wrong-profile.key",
                ),
            )
            try:
                c.request("POST", "/v1/uploads", body="{}", headers={"Content-Type": "application/json"})
                c.getresponse()
            finally:
                c.close()

        # TC21b: Suspended branch (branch-99) rejected with 403
        c = _FixedHostHTTPSConnection(
            "127.0.0.1",
            self.api_port,
            sni_hostname="api.dhrubotara.test",
            context=_client_ctx(
                cert=FIXTURES / "branch-99.pem",
                key=KEYS / "branch-99.key",
            ),
        )
        c.request(
            "POST",
            "/v1/uploads",
            body=json.dumps(
                {
                    "report_id": "REP-SHOULD-NOT-STORE",
                    "patient_id": "SYN-001",
                    "results": [{"test": "Hb", "value": "12", "unit": "g/dL"}],
                }
            ),
            headers={"Content-Type": "application/json"},
        )
        resp = c.getresponse()
        resp.read()
        c.close()
        self.assertEqual(resp.status, 403)

        # Verify nothing was stored in DB and security logs recorded the rejections
        self.assertEqual(self._report_count(), before_count)
        log_text = self.api_log.read_text(encoding="utf-8")
        self.assertIn("revoked", log_text.lower())
        self.assertIn("expired", log_text.lower())
        self.assertIn("suspended", log_text.lower())

    # TC22: Fail-closed when CRL is expired or missing
    def test_tc22_fail_closed_on_expired_or_missing_crl(self) -> None:
        for crl_path in (FIXTURES / "expired.crl.pem", self.tmpdir / "nonexistent.crl.pem"):
            srv = create_upload_server(
                host="127.0.0.1",
                port=0,
                db_path=self.db_path,
                quiet=True,
                tls=True,
                mtls=True,
                certfile=FIXTURES / "api-upload.pem",
                keyfile=KEYS / "api-upload.key",
                cafile=FIXTURES / "ca-chain.pem",
                crlfile=crl_path,
                security_log_path=self.api_log,
            )
            port = srv.server_address[1]
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            try:
                with self.assertRaises((ssl.SSLError, ConnectionResetError, BrokenPipeError)):
                    c = _FixedHostHTTPSConnection(
                        "127.0.0.1",
                        port,
                        sni_hostname="api.dhrubotara.test",
                        context=_client_ctx(
                            cert=FIXTURES / "branch-01.pem",
                            key=KEYS / "branch-01.key",
                        ),
                    )
                    try:
                        c.request("GET", "/health")
                        c.getresponse()
                    finally:
                        c.close()
            finally:
                srv.server_close()

    # TC11: Expiry monitoring advance warnings
    def test_tc11_expiry_monitoring_warnings(self) -> None:
        findings = scan_directory(FIXTURES, warn_days=30, critical_days=7, crl_warn_hours=24)
        by_name = {Path(f["file"]).name: f for f in findings}
        self.assertEqual(by_name["expiring-soon.pem"]["status"], "CRITICAL")
        self.assertEqual(by_name["branch-expired.pem"]["status"], "EXPIRED")
        self.assertEqual(by_name["expired.crl.pem"]["status"], "EXPIRED")
        self.assertEqual(by_name["issuing.crl.pem"]["status"], "OK")

    # TC30: Hybrid PQC TLS group negotiation
    def test_tc30_hybrid_pqc_x25519mlkem768_negotiation(self) -> None:
        caps = assess_pqc_capabilities()
        self.assertTrue(caps["x25519mlkem768_available"])
        res = verify_hybrid_tls_negotiation(
            certfile=FIXTURES / "server-portal.pem",
            keyfile=KEYS / "server-portal.key",
            cafile=FIXTURES / "ca-chain.pem",
            preferred_group="X25519MLKEM768",
        )
        self.assertTrue(res["hybrid_negotiated"])
        self.assertEqual(res["negotiated_group"], "X25519MLKEM768")


if __name__ == "__main__":
    unittest.main()
