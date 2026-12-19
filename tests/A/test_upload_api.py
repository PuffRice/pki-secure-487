#!/usr/bin/env python3
"""Contract and security tests for the Day 1 Upload API and SQLite database."""

from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from urllib.error import HTTPError
from urllib.request import Request, urlopen

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "database"))
sys.path.insert(0, str(REPO_ROOT / "upload-api"))

# pyrefly: ignore[missing-import]
from db import get_connection, init_db, load_synthetic_fixtures  # noqa: E402
# pyrefly: ignore[missing-import]
from server import create_server  # noqa: E402


class UploadAPITest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmpdir.name) / "test_lab.db"
        init_db(self.db_path, reset=True)
        load_synthetic_fixtures(self.db_path)

        self.server = create_server(
            host="127.0.0.1",
            port=0,
            db_path=self.db_path,
            quiet=True,
        )
        self.port = self.server.server_address[1]
        self.base_url = f"http://127.0.0.1:{self.port}"
        self._thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self._thread.start()

    def tearDown(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self._thread.join(timeout=2)
        self._tmpdir.cleanup()

    def _request(
        self,
        method: str,
        path: str,
        body: dict | bytes | None = None,
        headers: dict[str, str] | None = None,
    ) -> tuple[int, dict]:
        req_headers = dict(headers or {})
        data: bytes | None = None
        if isinstance(body, dict):
            data = json.dumps(body).encode("utf-8")
            req_headers.setdefault("Content-Type", "application/json")
        elif isinstance(body, bytes):
            data = body
        req = Request(f"{self.base_url}{path}", data=data, headers=req_headers, method=method)
        try:
            with urlopen(req, timeout=5) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8"))
        except HTTPError as err:
            try:
                return err.code, json.loads(err.read().decode("utf-8"))
            finally:
                err.close()

    def _count_reports(self) -> int:
        with get_connection(self.db_path) as conn:
            row = conn.execute("SELECT COUNT(*) AS c FROM reports").fetchone()
            return int(row["c"])

    def _audit_count(self, outcome: str) -> int:
        with get_connection(self.db_path) as conn:
            row = conn.execute(
                "SELECT COUNT(*) AS c FROM upload_audit_log WHERE outcome = ?", (outcome,)
            ).fetchone()
            return int(row["c"])

    def test_health_endpoint(self) -> None:
        status, body = self._request("GET", "/health")
        self.assertEqual(status, 200)
        self.assertEqual(body["status"], "ok")
        self.assertEqual(body["data"], "synthetic")

    def test_seeded_synthetic_records_retrievable(self) -> None:
        status, body = self._request("GET", "/v1/uploads/REP-001")
        self.assertEqual(status, 200)
        self.assertEqual(body["report_id"], "REP-001")
        self.assertEqual(body["patient_id"], "SYN-001")
        self.assertEqual(body["branch_id"], "branch-01")
        self.assertGreaterEqual(len(body["results"]), 1)

    def test_valid_upload_accepted_and_mapped_by_cert_cn(self) -> None:
        payload = {
            "report_id": "REP-200",
            "patient_id": "SYN-001",
            "results": [{"test": "Hemoglobin", "value": "13.5", "unit": "g/dL"}],
        }
        status, body = self._request(
            "POST",
            "/v1/uploads",
            body=payload,
            headers={"X-Authenticated-Branch": "branch-01.dhrubotara.test"},
        )
        self.assertEqual(status, 201)
        self.assertEqual(body, {"report_id": "REP-200", "status": "accepted"})

        get_status, stored = self._request("GET", "/v1/uploads/REP-200")
        self.assertEqual(get_status, 200)
        self.assertEqual(stored["branch_id"], "branch-01")
        self.assertEqual(self._audit_count("accepted"), 1)

    def test_missing_branch_identity_rejected_and_not_stored(self) -> None:
        before = self._count_reports()
        payload = {
            "report_id": "REP-201",
            "patient_id": "SYN-001",
            "results": [{"test": "HbA1c", "value": "5.4", "unit": "%"}],
        }
        status, _ = self._request("POST", "/v1/uploads", body=payload)
        self.assertEqual(status, 401)
        self.assertEqual(self._count_reports(), before)
        self.assertEqual(self._audit_count("rejected"), 1)

    def test_suspended_branch_rejected_403_and_not_stored(self) -> None:
        before = self._count_reports()
        payload = {
            "report_id": "REP-202",
            "patient_id": "SYN-002",
            "results": [{"test": "TSH", "value": "2.0", "unit": "mIU/L"}],
        }
        status, _ = self._request(
            "POST",
            "/v1/uploads",
            body=payload,
            headers={"X-Authenticated-Branch": "branch-99.dhrubotara.test"},
        )
        self.assertEqual(status, 403)
        self.assertEqual(self._count_reports(), before)
        self.assertEqual(self._audit_count("rejected"), 1)

    def test_unknown_branch_rejected_403_and_not_stored(self) -> None:
        before = self._count_reports()
        payload = {
            "report_id": "REP-203",
            "patient_id": "SYN-002",
            "results": [{"test": "TSH", "value": "2.0", "unit": "mIU/L"}],
        }
        status, _ = self._request(
            "POST",
            "/v1/uploads",
            body=payload,
            headers={"X-Authenticated-Branch": "rogue-branch.dhrubotara.test"},
        )
        self.assertEqual(status, 403)
        self.assertEqual(self._count_reports(), before)

    def test_client_supplied_branch_identity_rejected_400(self) -> None:
        before = self._count_reports()
        payload = {
            "report_id": "REP-204",
            "patient_id": "SYN-003",
            "branch_id": "branch-02",
            "results": [{"test": "ALT", "value": "30", "unit": "U/L"}],
        }
        status, body = self._request(
            "POST",
            "/v1/uploads",
            body=payload,
            headers={"X-Authenticated-Branch": "branch-01.dhrubotara.test"},
        )
        self.assertEqual(status, 400)
        self.assertIn("forbidden", body["error"].lower())
        self.assertEqual(self._count_reports(), before)

    def test_invalid_payloads_rejected_400(self) -> None:
        before = self._count_reports()
        bad_payloads = [
            {"report_id": "", "patient_id": "SYN-001", "results": [{"test": "A", "value": "1", "unit": "u"}]},
            {"report_id": "REP-205", "patient_id": "SYN-001", "results": []},
            {"report_id": "REP-206", "patient_id": "SYN-001", "results": [{"test": "A", "value": 12, "unit": "u"}]},
        ]
        for payload in bad_payloads:
            status, _ = self._request(
                "POST",
                "/v1/uploads",
                body=payload,
                headers={"X-Authenticated-Branch": "branch-01"},
            )
            self.assertEqual(status, 400)
        self.assertEqual(self._count_reports(), before)

    def test_duplicate_report_id_rejected_409(self) -> None:
        payload = {
            "report_id": "REP-001",
            "patient_id": "SYN-001",
            "results": [{"test": "Hemoglobin", "value": "12.9", "unit": "g/dL"}],
        }
        status, _ = self._request(
            "POST",
            "/v1/uploads",
            body=payload,
            headers={"X-Authenticated-Branch": "branch-01.dhrubotara.test"},
        )
        self.assertEqual(status, 409)


if __name__ == "__main__":
    unittest.main()
