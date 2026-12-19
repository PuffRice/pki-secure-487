#!/usr/bin/env python3
"""Certificate and CRL expiry monitoring for Dhrubotara Diagnostics (D2-S08 / TC11)."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import subprocess
import sys
from typing import Any


def parse_openssl_date(raw_date: str) -> datetime:
    """Parse an OpenSSL date string such as 'Dec 23 05:45:40 2026 GMT'."""
    cleaned = " ".join(raw_date.strip().split())
    return datetime.strptime(cleaned, "%b %d %H:%M:%S %Y %Z").replace(tzinfo=timezone.utc)


def inspect_x509_expiry(
    cert_path: Path,
    *,
    warn_days: int = 30,
    critical_days: int = 7,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Inspect a PEM certificate's notAfter timestamp and return its warning status."""
    now_dt = now or datetime.now(timezone.utc)
    proc = subprocess.run(
        ["openssl", "x509", "-in", str(cert_path), "-noout", "-subject", "-serial", "-enddate"],
        capture_output=True,
        text=True,
        check=True,
    )
    info: dict[str, str] = {}
    for line in proc.stdout.splitlines():
        if "=" in line:
            key, val = line.split("=", 1)
            info[key.strip()] = val.strip()

    not_after = parse_openssl_date(info["notAfter"])
    days_remaining = (not_after - now_dt).total_seconds() / 86400.0
    if days_remaining <= 0:
        level = "EXPIRED"
    elif days_remaining <= critical_days:
        level = "CRITICAL"
    elif days_remaining <= warn_days:
        level = "WARNING"
    else:
        level = "OK"

    return {
        "file": str(cert_path),
        "type": "certificate",
        "subject": info.get("subject", ""),
        "serial": info.get("serial", ""),
        "not_after": not_after.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "days_remaining": round(days_remaining, 2),
        "status": level,
    }


def inspect_crl_freshness(
    crl_path: Path,
    *,
    warn_hours: float = 0.1,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Inspect a PEM CRL's nextUpdate timestamp and return its freshness status."""
    now_dt = now or datetime.now(timezone.utc)
    proc = subprocess.run(
        ["openssl", "crl", "-in", str(crl_path), "-noout", "-issuer", "-lastupdate", "-nextupdate"],
        capture_output=True,
        text=True,
        check=True,
    )
    info: dict[str, str] = {}
    for line in proc.stdout.splitlines():
        if "=" in line:
            key, val = line.split("=", 1)
            info[key.strip()] = val.strip()

    next_update = parse_openssl_date(info["nextUpdate"])
    hours_remaining = (next_update - now_dt).total_seconds() / 3600.0
    if hours_remaining <= 0:
        level = "EXPIRED"
    elif hours_remaining <= warn_hours:
        level = "WARNING"
    else:
        level = "OK"

    return {
        "file": str(crl_path),
        "type": "crl",
        "issuer": info.get("issuer", ""),
        "next_update": next_update.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "hours_remaining": round(hours_remaining, 2),
        "status": level,
    }


def scan_directory(
    target_dir: Path,
    *,
    warn_days: int = 30,
    critical_days: int = 7,
    crl_warn_hours: float = 0.1,
    now: datetime | None = None,
) -> list[dict[str, Any]]:
    """Scan a directory for *.pem certificates and *.crl.pem CRLs."""
    results: list[dict[str, Any]] = []
    for path in sorted(p for p in target_dir.iterdir() if p.suffix in {".pem", ".crt", ".crl"}):
        if path.name.endswith((".crl.pem", ".crl")):
            results.append(inspect_crl_freshness(path, warn_hours=crl_warn_hours, now=now))
        else:
            results.append(
                inspect_x509_expiry(
                    path, warn_days=warn_days, critical_days=critical_days, now=now
                )
            )
    return results


def main() -> int:
    parser = argparse.ArgumentParser(description="Monitor X.509 certificate and CRL expiry.")
    parser.add_argument(
        "--dir",
        type=Path,
        default=Path(__file__).resolve().parents[1] / "tls" / "fixtures",
        help="Directory containing PEM certificates and CRLs.",
    )
    parser.add_argument("--warn-days", type=int, default=30)
    parser.add_argument("--critical-days", type=int, default=7)
    parser.add_argument("--crl-warn-hours", type=float, default=0.1)
    parser.add_argument("--json", action="store_true", help="Output JSON report.")
    args = parser.parse_args()

    findings = scan_directory(
        args.dir,
        warn_days=args.warn_days,
        critical_days=args.critical_days,
        crl_warn_hours=args.crl_warn_hours,
    )
    if args.json:
        print(json.dumps({"findings": findings}, indent=2))
    else:
        for item in findings:
            label = Path(item["file"]).name
            if item["type"] == "crl":
                print(
                    f"[{item['status']:8s}] CRL  {label:28s} "
                    f"nextUpdate={item['next_update']} ({item['hours_remaining']}h remaining)"
                )
            else:
                print(
                    f"[{item['status']:8s}] CERT {label:28s} "
                    f"notAfter={item['not_after']} ({item['days_remaining']}d remaining)"
                )

    has_alert = any(f["status"] in ("WARNING", "CRITICAL", "EXPIRED") for f in findings)
    return 1 if has_alert else 0


if __name__ == "__main__":
    raise SystemExit(main())
