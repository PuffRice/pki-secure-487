#!/usr/bin/env python3
"""SQLite database helper for Dhrubotara Diagnostics upload API (synthetic lab only)."""

from __future__ import annotations

from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sqlite3
from typing import Any, Iterator


DATABASE_DIR = Path(__file__).resolve().parent
SCHEMA_PATH = DATABASE_DIR / "schema.sql"
DEFAULT_DB_PATH = DATABASE_DIR / "dhrubotara_lab.db"
DEFAULT_DATA_DIR = DATABASE_DIR / "synthetic_data"


class DuplicateReportError(Exception):
    """Raised when attempting to store a report with an existing report_id."""


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


@contextmanager
def get_connection(db_path: Path | str = DEFAULT_DB_PATH) -> Iterator[sqlite3.Connection]:
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        yield conn
    finally:
        conn.close()


def init_db(db_path: Path | str = DEFAULT_DB_PATH, reset: bool = False) -> Path:
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if reset and path.exists():
        path.unlink()
    schema_sql = SCHEMA_PATH.read_text(encoding="utf-8")
    with get_connection(path) as conn:
        conn.executescript(schema_sql)
    return path


def get_branch_by_identity(
    conn: sqlite3.Connection, identity: str
) -> dict[str, Any] | None:
    """Look up a branch by either branch_id (e.g. branch-01) or cert_cn (e.g. branch-01.dhrubotara.test)."""
    row = conn.execute(
        """
        SELECT branch_id, branch_name, cert_cn, city, status, created_at
        FROM branches
        WHERE branch_id = ? OR cert_cn = ?
        """,
        (identity, identity),
    ).fetchone()
    return dict(row) if row is not None else None


def insert_report(
    conn: sqlite3.Connection,
    report_id: str,
    patient_id: str,
    branch_id: str,
    results: list[dict[str, str]],
    payload_sha256: str,
) -> dict[str, Any]:
    """Atomically store a validated report and its test results."""
    uploaded_at = utc_now_iso()
    try:
        with conn:
            conn.execute(
                """
                INSERT INTO reports (report_id, patient_id, branch_id, status, uploaded_at, raw_payload_sha256)
                VALUES (?, ?, ?, 'accepted', ?, ?)
                """,
                (report_id, patient_id, branch_id, uploaded_at, payload_sha256),
            )
            conn.executemany(
                """
                INSERT INTO report_results (report_id, test_name, result_value, unit, reference_range)
                VALUES (?, ?, ?, ?, ?)
                """,
                [
                    (
                        report_id,
                        item["test"],
                        item["value"],
                        item["unit"],
                        item.get("reference_range"),
                    )
                    for item in results
                ],
            )
    except sqlite3.IntegrityError as exc:
        if "UNIQUE constraint failed: reports.report_id" in str(exc) or "PRIMARY KEY" in str(exc):
            raise DuplicateReportError(f"Report {report_id} already exists.") from exc
        raise
    return {"report_id": report_id, "status": "accepted"}


def get_report(conn: sqlite3.Connection, report_id: str) -> dict[str, Any] | None:
    """Retrieve a stored report in the contract JSON shape."""
    report_row = conn.execute(
        """
        SELECT report_id, patient_id, branch_id, status, uploaded_at, raw_payload_sha256
        FROM reports
        WHERE report_id = ?
        """,
        (report_id,),
    ).fetchone()
    if report_row is None:
        return None
    result_rows = conn.execute(
        """
        SELECT test_name, result_value, unit, reference_range
        FROM report_results
        WHERE report_id = ?
        ORDER BY id ASC
        """,
        (report_id,),
    ).fetchall()
    results = []
    for row in result_rows:
        entry: dict[str, str] = {
            "test": row["test_name"],
            "value": row["result_value"],
            "unit": row["unit"],
        }
        if row["reference_range"]:
            entry["reference_range"] = row["reference_range"]
        results.append(entry)
    return {
        "report_id": report_row["report_id"],
        "patient_id": report_row["patient_id"],
        "branch_id": report_row["branch_id"],
        "status": report_row["status"],
        "uploaded_at": report_row["uploaded_at"],
        "results": results,
    }


def list_reports(
    conn: sqlite3.Connection,
    patient_id: str | None = None,
    branch_id: str | None = None,
) -> list[dict[str, Any]]:
    query = """
        SELECT report_id, patient_id, branch_id, status, uploaded_at
        FROM reports
        WHERE 1 = 1
    """
    params: list[str] = []
    if patient_id:
        query += " AND patient_id = ?"
        params.append(patient_id)
    if branch_id:
        query += " AND branch_id = ?"
        params.append(branch_id)
    query += " ORDER BY uploaded_at DESC, report_id ASC"
    rows = conn.execute(query, params).fetchall()
    return [dict(row) for row in rows]


def record_audit_event(
    conn: sqlite3.Connection,
    branch_identity: str | None,
    report_id: str | None,
    outcome: str,
    http_status: int,
    reason: str,
    remote_addr: str | None = None,
) -> None:
    with conn:
        conn.execute(
            """
            INSERT INTO upload_audit_log (
                timestamp_utc, branch_identity, report_id, outcome, http_status, reason, remote_addr
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                utc_now_iso(),
                branch_identity,
                report_id,
                outcome,
                http_status,
                reason,
                remote_addr,
            ),
        )


def load_synthetic_fixtures(
    db_path: Path | str = DEFAULT_DB_PATH,
    data_dir: Path | str = DEFAULT_DATA_DIR,
) -> dict[str, int]:
    """Load synthetic branches, patients, and sample lab reports into SQLite."""
    data_path = Path(data_dir)
    branches = json.loads((data_path / "branches.json").read_text(encoding="utf-8"))
    patients = json.loads((data_path / "patients.json").read_text(encoding="utf-8"))
    reports = json.loads((data_path / "lab_reports.json").read_text(encoding="utf-8"))

    counts = {"branches": 0, "patients": 0, "reports": 0}
    with get_connection(db_path) as conn:
        with conn:
            for b in branches:
                conn.execute(
                    """
                    INSERT OR IGNORE INTO branches (branch_id, branch_name, cert_cn, city, status)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (b["branch_id"], b["branch_name"], b["cert_cn"], b["city"], b["status"]),
                )
                counts["branches"] += 1

            for p in patients:
                conn.execute(
                    """
                    INSERT OR IGNORE INTO patients (
                        patient_id, full_name, date_of_birth, sex,
                        phone_synthetic, email_synthetic, registered_branch_id
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        p["patient_id"],
                        p["full_name"],
                        p["date_of_birth"],
                        p["sex"],
                        p["phone_synthetic"],
                        p["email_synthetic"],
                        p["registered_branch_id"],
                    ),
                )
                counts["patients"] += 1

        for r in reports:
            contract_payload = {
                "report_id": r["report_id"],
                "patient_id": r["patient_id"],
                "results": r["results"],
            }
            payload_sha = hashlib.sha256(
                json.dumps(contract_payload, sort_keys=True).encode("utf-8")
            ).hexdigest()
            try:
                insert_report(
                    conn=conn,
                    report_id=r["report_id"],
                    patient_id=r["patient_id"],
                    branch_id=r["assigned_branch_id"],
                    results=r["results"],
                    payload_sha256=payload_sha,
                )
                counts["reports"] += 1
            except DuplicateReportError:
                pass

    return counts
