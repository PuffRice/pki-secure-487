#!/usr/bin/env python3
"""Automated tests for D2-A02/A03/A04 PDF generation, signing, and verification.

Uses an ephemeral local test CA and CRL inside TemporaryDirectory (deleted after each test).
Member A must repeat acceptance tests (TC23-TC25) against R's authoritative lab PKI on Day 3.
"""

from __future__ import annotations

from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "report-signing"))

# pyrefly: ignore[missing-import]
from generate_report import generate_pdf_file  # noqa: E402
# pyrefly: ignore[missing-import]
from sign_report import find_openssl, sign_pdf_file  # noqa: E402
# pyrefly: ignore[missing-import]
from verifier import verify_report  # noqa: E402
# pyrefly: ignore[missing-import]
from verify_report import verify_pdf_file  # noqa: E402


class ReportSigningTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmpdir = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmpdir.name)
        self.openssl = find_openssl()
        self._build_ephemeral_ca_and_signer()

    def tearDown(self) -> None:
        self._tmpdir.cleanup()

    def _run_openssl(self, args: list[str]) -> None:
        proc = subprocess.run(
            [self.openssl, *args],
            cwd=str(self.tmp),
            capture_output=True,
            text=True,
        )
        if proc.returncode != 0:
            raise RuntimeError(f"OpenSSL failed ({args}): {proc.stderr}")

    def _build_ephemeral_ca_and_signer(self) -> None:
        # Minimal OpenSSL CA database in temp directory for CRL generation
        (self.tmp / "index.txt").write_text("", encoding="utf-8")
        (self.tmp / "serial").write_text("1000\n", encoding="utf-8")
        (self.tmp / "crlnumber").write_text("01\n", encoding="utf-8")
        (self.tmp / "newcerts").mkdir()

        ca_cnf = self.tmp / "ca.cnf"
        ca_cnf.write_text(
            f"""[ca]
default_ca = CA_default

[CA_default]
dir = {self.tmp.as_posix()}
database = $dir/index.txt
new_certs_dir = $dir/newcerts
serial = $dir/serial
crlnumber = $dir/crlnumber
certificate = $dir/ca.crt
private_key = $dir/ca.key
default_md = sha384
default_days = 30
default_crl_days = 7
policy = policy_loose
x509_extensions = usr_cert

[policy_loose]
commonName = supplied

[req]
distinguished_name = dn
prompt = no

[dn]
CN = Ephemeral Test Issuing CA

[v3_ca]
basicConstraints = critical, CA:TRUE
keyUsage = critical, keyCertSign, cRLSign

[usr_cert]
basicConstraints = critical, CA:FALSE
keyUsage = critical, digitalSignature, nonRepudiation
extendedKeyUsage = 1.3.6.1.5.5.7.3.36
""",
            encoding="utf-8",
        )

        # 1. Generate ephemeral CA (ECDSA P-384)
        self.ca_key = self.tmp / "ca.key"
        self.ca_cert = self.tmp / "ca.crt"
        self._run_openssl(["ecparam", "-name", "secp384r1", "-genkey", "-noout", "-out", str(self.ca_key)])
        self._run_openssl(
            [
                "req", "-x509", "-new", "-sha384",
                "-key", str(self.ca_key),
                "-config", str(ca_cnf),
                "-extensions", "v3_ca",
                "-days", "30",
                "-out", str(self.ca_cert),
            ]
        )

        # 2. Generate ephemeral second untrusted CA
        self.other_ca_key = self.tmp / "other_ca.key"
        self.other_ca_cert = self.tmp / "other_ca.crt"
        self._run_openssl(["ecparam", "-name", "secp384r1", "-genkey", "-noout", "-out", str(self.other_ca_key)])
        self._run_openssl(
            [
                "req", "-x509", "-new", "-sha384",
                "-key", str(self.other_ca_key),
                "-subj", "/CN=Untrusted Test CA",
                "-days", "30",
                "-out", str(self.other_ca_cert),
            ]
        )

        # 3. Generate ephemeral RSA-3072 signer key + CSR and sign via ephemeral CA
        self.signer_key = self.tmp / "signer.key"
        self.signer_csr = self.tmp / "signer.csr"
        self.signer_cert = self.tmp / "signer.crt"
        self._run_openssl(
            ["genpkey", "-algorithm", "RSA", "-pkeyopt", "rsa_keygen_bits:3072", "-out", str(self.signer_key)]
        )
        self._run_openssl(
            [
                "req", "-new", "-sha384",
                "-key", str(self.signer_key),
                "-subj", "/CN=report-signer.dhrubotara.test",
                "-out", str(self.signer_csr),
            ]
        )
        self._run_openssl(
            [
                "ca", "-batch", "-config", str(ca_cnf),
                "-in", str(self.signer_csr),
                "-out", str(self.signer_cert),
            ]
        )

        # 4. Generate clean CRL (nothing revoked yet)
        self.crl_clean = self.tmp / "clean.crl"
        self._run_openssl(["ca", "-gencrl", "-config", str(ca_cnf), "-out", str(self.crl_clean)])
        self.ca_cnf = ca_cnf

    def _make_sample_pdf(self) -> Path:
        report = {
            "report_id": "REP-TEST-01",
            "patient_id": "SYN-001",
            "branch_id": "branch-01",
            "results": [
                {"test": "Hemoglobin", "value": "12.9", "unit": "g/dL", "reference_range": "12.0-15.5"},
                {"test": "WBC Count", "value": "6.8", "unit": "x10^9/L", "reference_range": "4.0-11.0"},
            ],
        }
        unsigned_pdf = self.tmp / "REP-TEST-01.pdf"
        generate_pdf_file(report, unsigned_pdf)
        return unsigned_pdf

    def test_genuine_signed_pdf_verifies_valid(self) -> None:
        unsigned = self._make_sample_pdf()
        orig_bytes = unsigned.read_bytes()
        signed = self.tmp / "REP-TEST-01.signed.pdf"

        sign_pdf_file(unsigned, signed, cert_path=self.signer_cert, key_path=self.signer_key)
        # Original unsigned PDF must remain untouched
        self.assertEqual(unsigned.read_bytes(), orig_bytes)

        res = verify_pdf_file(signed, ca_file=self.ca_cert, crl_file=self.crl_clean, require_crl=True)
        self.assertEqual(res["status"], "valid", res)
        self.assertTrue(res["crl_checked"])

    def test_tampered_pdf_content_detected_invalid(self) -> None:
        unsigned = self._make_sample_pdf()
        signed = self.tmp / "REP-TEST-01.signed.pdf"
        sign_pdf_file(unsigned, signed, cert_path=self.signer_cert, key_path=self.signer_key)

        tampered = self.tmp / "REP-TEST-01.tampered.pdf"
        raw = signed.read_bytes()
        self.assertIn(b"12.9", raw)
        tampered.write_bytes(raw.replace(b"12.9", b"99.9", 1))

        res = verify_pdf_file(tampered, ca_file=self.ca_cert, crl_file=self.crl_clean)
        self.assertEqual(res["status"], "invalid", res)
        self.assertIn("tamper", res["reason"].lower())

    def test_trailing_appended_bytes_detected_invalid(self) -> None:
        unsigned = self._make_sample_pdf()
        signed = self.tmp / "REP-TEST-01.signed.pdf"
        sign_pdf_file(unsigned, signed, cert_path=self.signer_cert, key_path=self.signer_key)

        appended = self.tmp / "REP-TEST-01.appended.pdf"
        appended.write_bytes(signed.read_bytes() + b"\n% malicious trailing data\n")

        res = verify_pdf_file(appended, ca_file=self.ca_cert, crl_file=self.crl_clean)
        self.assertEqual(res["status"], "invalid", res)
        self.assertIn("unsigned", res["reason"].lower())

    def test_revoked_signing_key_flagged_invalid(self) -> None:
        unsigned = self._make_sample_pdf()
        signed = self.tmp / "REP-TEST-01.signed.pdf"
        sign_pdf_file(unsigned, signed, cert_path=self.signer_cert, key_path=self.signer_key)

        # Revoke signer certificate and regenerate CRL
        self._run_openssl(["ca", "-config", str(self.ca_cnf), "-revoke", str(self.signer_cert)])
        crl_revoked = self.tmp / "revoked.crl"
        self._run_openssl(["ca", "-gencrl", "-config", str(self.ca_cnf), "-out", str(crl_revoked)])

        res = verify_pdf_file(signed, ca_file=self.ca_cert, crl_file=crl_revoked, require_crl=True)
        self.assertEqual(res["status"], "invalid", res)
        self.assertIn("revoked", res["reason"].lower())

    def test_missing_required_crl_returns_indeterminate(self) -> None:
        unsigned = self._make_sample_pdf()
        signed = self.tmp / "REP-TEST-01.signed.pdf"
        sign_pdf_file(unsigned, signed, cert_path=self.signer_cert, key_path=self.signer_key)

        res = verify_pdf_file(signed, ca_file=self.ca_cert, crl_file=None, require_crl=True)
        self.assertEqual(res["status"], "indeterminate", res)

    def test_untrusted_ca_rejected_invalid(self) -> None:
        unsigned = self._make_sample_pdf()
        signed = self.tmp / "REP-TEST-01.signed.pdf"
        sign_pdf_file(unsigned, signed, cert_path=self.signer_cert, key_path=self.signer_key)

        res = verify_pdf_file(signed, ca_file=self.other_ca_cert)
        self.assertEqual(res["status"], "invalid", res)

    def test_portal_verifier_interface_valid_and_missing(self) -> None:
        signed_dir = self.tmp / "signed"
        signed_dir.mkdir()
        unsigned = self._make_sample_pdf()
        signed = signed_dir / "REP-TEST-01.signed.pdf"
        sign_pdf_file(unsigned, signed, cert_path=self.signer_cert, key_path=self.signer_key)

        ok_res = verify_report(
            "REP-TEST-01",
            signed_dir=signed_dir,
            ca_file=self.ca_cert,
            crl_file=self.crl_clean,
            require_crl=True,
            require_timestamp=False,  # CMS-only unit case. Integrated TSA tested under tests/R.
        )
        self.assertEqual(ok_res["status"], "valid", ok_res)
        self.assertEqual(ok_res["signature_status"], "valid")

        missing_res = verify_report("REP-DOES-NOT-EXIST", signed_dir=signed_dir)
        self.assertEqual(missing_res["signature_status"], "indeterminate")


if __name__ == "__main__":
    unittest.main()
