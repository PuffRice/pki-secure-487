#!/usr/bin/env python3
"""Synthetic PDF Diagnostic Report Generator for Dhrubotara Diagnostics (D2-A02 / CR8).

Pure Python 3 standard-library PDF 1.4 generator with zero external dependencies.
Consumes the contract report JSON (contracts/README.md) and writes a valid,
viewer-compatible PDF ready for digital signing by sign_report.py.
"""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_FIXTURE_REPORTS = REPO_ROOT / "database" / "synthetic_data" / "lab_reports.json"
DEFAULT_FIXTURE_PATIENTS = REPO_ROOT / "database" / "synthetic_data" / "patients.json"
DEFAULT_SAMPLES_DIR = Path(__file__).resolve().parent / "samples"


def _pdf_escape(text: str) -> str:
    """Escape characters special to PDF literal strings and ensure ASCII-safe output."""
    safe = text.encode("latin-1", errors="replace").decode("latin-1")
    return safe.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def _build_content_stream(report: dict[str, Any], patient: dict[str, Any] | None = None) -> bytes:
    report_id = str(report["report_id"])
    patient_id = str(report["patient_id"])
    branch_id = str(report.get("branch_id") or report.get("assigned_branch_id") or "head-office-lab")
    generated_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")

    patient_name = patient["full_name"] if patient else f"Synthetic Patient ({patient_id})"
    patient_dob = patient["date_of_birth"] if patient else "N/A (Synthetic)"
    patient_sex = patient["sex"] if patient else "N/A"

    canonical_json = json.dumps(
        {
            "report_id": report_id,
            "patient_id": patient_id,
            "results": report["results"],
        },
        sort_keys=True,
    )
    payload_sha256 = hashlib.sha256(canonical_json.encode("utf-8")).hexdigest()

    lines: list[str] = []

    def add_text(x: int, y: int, text: str, font: str = "F1", size: int = 10) -> None:
        lines.append(f"BT /{font} {size} Tf {x} {y} Td ({_pdf_escape(text)}) Tj ET")

    def add_line(x1: int, y1: int, x2: int, y2: int, width: float = 0.75) -> None:
        lines.append(f"{width:.2f} w {x1} {y1} m {x2} {y2} l S")

    # Header bar
    lines.append("0.10 0.25 0.45 rg 40 735 532 55 re f")
    lines.append("1 1 1 rg")
    add_text(55, 766, "DHRUBOTARA DIAGNOSTICS", font="F2", size=16)
    add_text(55, 748, "Official Laboratory Diagnostic Report (Isolated PKI Lab Prototype)", font="F1", size=10)

    # Synthetic data warning banner
    lines.append("0.98 0.92 0.80 rg 40 708 532 22 re f")
    lines.append("0.55 0.20 0.00 rg")
    add_text(55, 715, "NOTICE: SYNTHETIC DATA ONLY — GENERATED FOR CSE487 PKI LAB TESTING — NOT FOR CLINICAL USE", font="F2", size=8)

    # Reset text color to dark charcoal
    lines.append("0.10 0.10 0.10 rg")
    lines.append("0.60 0.60 0.60 RG")

    # Metadata block
    y = 684
    add_text(45, y, f"Report ID:   {report_id}", font="F2", size=11)
    add_text(320, y, f"Branch Source: {branch_id}", font="F1", size=10)
    y -= 18
    add_text(45, y, f"Patient ID:  {patient_id}", font="F1", size=10)
    add_text(320, y, f"Generated:     {generated_utc}", font="F1", size=10)
    y -= 18
    add_text(45, y, f"Patient:     {patient_name}", font="F1", size=10)
    add_text(320, y, f"DOB / Sex:     {patient_dob} / {patient_sex}", font="F1", size=10)

    y -= 14
    add_line(40, y, 572, y, 1.0)

    # Results table header
    y -= 24
    lines.append("0.92 0.94 0.97 rg 40 " + str(y - 6) + " 532 20 re f")
    lines.append("0.10 0.10 0.10 rg")
    add_text(48, y, "Diagnostic Test", font="F2", size=10)
    add_text(275, y, "Result", font="F2", size=10)
    add_text(355, y, "Unit", font="F2", size=10)
    add_text(450, y, "Reference Range", font="F2", size=10)

    y -= 10
    add_line(40, y, 572, y, 0.75)

    # Results rows
    for item in report["results"]:
        y -= 20
        if y < 120:
            break
        test_name = str(item.get("test", ""))[:36]
        val = str(item.get("value", ""))[:14]
        unit = str(item.get("unit", ""))[:16]
        ref = str(item.get("reference_range", "-"))[:22]
        add_text(48, y, test_name, font="F1", size=10)
        add_text(275, y, val, font="F2", size=10)
        add_text(355, y, unit, font="F1", size=10)
        add_text(450, y, ref, font="F1", size=10)
        add_line(40, y - 6, 572, y - 6, 0.3)

    # Footer / Integrity box
    add_line(40, 108, 572, 108, 0.8)
    add_text(45, 92, "Document Integrity & Verification Notice (CR8)", font="F2", size=9)
    add_text(45, 78, f"Canonical Report Payload SHA-256: {payload_sha256}", font="F1", size=8)
    add_text(45, 65, "Verify this PDF's digital signature against Dhrubotara's public trust chain (root.crt + issuing.crt) and CRL.", font="F1", size=8)
    add_text(45, 52, "Domain: portal.dhrubotara.test | Signer Identity: report-signer.dhrubotara.test (RSA-3072)", font="F1", size=8)

    return ("\n".join(lines) + "\n").encode("latin-1")


def build_pdf_bytes(report: dict[str, Any], patient: dict[str, Any] | None = None) -> bytes:
    """Build a valid PDF 1.4 byte stream for the supplied report dictionary."""
    if not report.get("report_id") or not report.get("patient_id") or not report.get("results"):
        raise ValueError("Report JSON must include non-empty 'report_id', 'patient_id', and 'results'.")

    stream_bytes = _build_content_stream(report, patient=patient)
    created_pdf_date = datetime.now(timezone.utc).strftime("D:%Y%m%d%H%M%SZ")
    title = f"Dhrubotara Diagnostic Report {report['report_id']}"

    objects: list[bytes] = [
        # 1: Catalog
        b"<< /Type /Catalog /Pages 2 0 R >>",
        # 2: Pages
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        # 3: Page (Letter 612 x 792 pt)
        (
            b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Resources << /Font << /F1 4 0 R /F2 5 0 R >> >> /Contents 6 0 R >>"
        ),
        # 4: Helvetica Regular
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        # 5: Helvetica Bold
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>",
        # 6: Content stream
        (
            f"<< /Length {len(stream_bytes)} >>\nstream\n".encode("latin-1")
            + stream_bytes
            + b"endstream"
        ),
        # 7: Document Info
        (
            f"<< /Title ({_pdf_escape(title)}) "
            f"/Author (Dhrubotara Diagnostics Lab) "
            f"/Creator (Dhrubotara Report Generator 1.0) "
            f"/CreationDate ({created_pdf_date}) >>"
        ).encode("latin-1"),
    ]

    buf = bytearray()
    buf.extend(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")

    offsets: list[int] = [0]  # object 0 is the free head
    for idx, obj_body in enumerate(objects, start=1):
        offsets.append(len(buf))
        buf.extend(f"{idx} 0 obj\n".encode("latin-1"))
        buf.extend(obj_body)
        buf.extend(b"\nendobj\n")

    xref_offset = len(buf)
    buf.extend(f"xref\n0 {len(objects) + 1}\n".encode("latin-1"))
    buf.extend(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        buf.extend(f"{off:010d} 00000 n \n".encode("latin-1"))

    buf.extend(
        (
            f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R /Info 7 0 R >>\n"
            f"startxref\n{xref_offset}\n%%EOF\n"
        ).encode("latin-1")
    )
    return bytes(buf)


def generate_pdf_file(
    report: dict[str, Any],
    output_path: Path,
    patient: dict[str, Any] | None = None,
) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    pdf_bytes = build_pdf_bytes(report, patient=patient)
    output_path.write_bytes(pdf_bytes)
    return output_path


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Generate synthetic PDF diagnostic reports from contract JSON (D2-A02)."
    )
    parser.add_argument("--input", type=Path, help="Path to single report JSON file.")
    parser.add_argument("--output", type=Path, help="Output PDF file path (used with --input).")
    parser.add_argument(
        "--from-fixtures",
        action="store_true",
        help="Generate sample PDFs from database/synthetic_data/lab_reports.json.",
    )
    parser.add_argument("--limit", type=int, default=3, help="Number of fixture reports to generate (default: 3).")
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_SAMPLES_DIR, help="Output directory for --from-fixtures.")
    args = parser.parse_args()

    if args.from_fixtures:
        reports = json.loads(DEFAULT_FIXTURE_REPORTS.read_text(encoding="utf-8"))
        patients_list = json.loads(DEFAULT_FIXTURE_PATIENTS.read_text(encoding="utf-8"))
        patients_by_id = {p["patient_id"]: p for p in patients_list}

        generated = []
        for report in reports[: args.limit]:
            out_path = args.out_dir / f"{report['report_id']}.pdf"
            generate_pdf_file(report, out_path, patient=patients_by_id.get(report["patient_id"]))
            generated.append(out_path)
            print(f"Generated synthetic PDF: {out_path}")
        print(f"Total generated: {len(generated)} PDF(s).")
        return 0

    if not args.input or not args.output:
        parser.error("Provide either --from-fixtures OR both --input and --output.")

    report_data = json.loads(args.input.read_text(encoding="utf-8"))
    out_path = generate_pdf_file(report_data, args.output)
    print(f"Generated synthetic PDF: {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
