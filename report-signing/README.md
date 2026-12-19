# Report Signing Module — Interface, Dependencies & Handover (D2-A07 / CR8, CR16)

> **Owner:** Member A (retained ownership throughout project; Member S integrates via the documented interface below without editing `report-signing/`).  
> **Contract Reference:** `contracts/README.md` and `final-task-plan.md` (`D2-A01`–`D2-A07`, `D3-S01`).

---

## 1. Module Components

| File | Task | Role |
|---|---|---|
| `deployment/signing/generate_signing_csr.py` | D2-A01 | Generates local `RSA-3072` key (`deployment/signing/keys/report-signer.key`, gitignored) and public CSR (`deployment/signing/report-signer.csr`). |
| `report-signing/generate_report.py` | D2-A02 | Pure-Python PDF 1.4 generator consuming contract report JSON (`report_id`, `patient_id`, `results`). |
| `report-signing/sign_report.py` | D2-A03 | Embeds ISO 32000-1 `/SubFilter /adbe.pkcs7.detached` CMS signature (`SHA-384` + `RSA-3072`) into a separate output PDF. |
| `report-signing/verify_report.py` | D2-A04 | Low-level PDF signature verifier: checks `/ByteRange` full-file coverage, cryptographic integrity, CA chain, and CRL revocation. |
| `report-signing/verifier.py` | D2-A05 | Portal-ready verification interface (`verify_report(report_id)`) integrating R's trust chain (`pki/public/`) and CRL (`lifecycle/public/issuing.crl`). |

---

## 2. Dependencies & Environment Variables

- **Python:** 3.12+ standard library only (zero third-party `pip` packages required).
- **OpenSSL:** OpenSSL 3.x (`openssl` on `PATH`, or `C:\Program Files\Git\mingw64\bin\openssl.exe` on Windows, or set `OPENSSL_BIN`).

| Environment Variable | Default Path | Purpose |
|---|---|---|
| `SIGNING_CERT` | `pki/public/report-signer.crt` | Issuing-CA-signed document-signing certificate (from Member R). |
| `SIGNING_KEY` | `deployment/signing/keys/report-signer.key` | Local `RSA-3072` private key (**never** committed or transferred). |
| `TRUST_ROOT` | `pki/public/root.crt` | Offline Root CA public certificate (from Member R). |
| `TRUST_CHAIN` / `CERT_CHAIN` | `pki/public/root.crt` + `pki/public/issuing.crt` | Combined CA chain bundle. |
| `CRL_PATH` | `lifecycle/public/issuing.crl` | Signed Issuing CA CRL (from Member R). |
| `REPORT_SIGNED_DIR` | `report-signing/signed/` | Directory holding published `<report_id>.signed.pdf` files. |

---

## 3. Invocation Interface (for Member S Portal Integration — D3-S01)

### Python Interface (`portal/server.py`)
`portal/server.py` dynamically loads `report-signing/verifier.py` and calls:
```python
result = verifier.verify_report(report_id)
# Returns:
# {
#   "status": "valid" | "invalid" | "indeterminate",
#   "signature_status": "valid" | "invalid" | "indeterminate",
#   "reason": "<human-readable explanation>",
#   "crl_checked": True | False,
#   "signer": {"subject": "...", "issuer": "...", "serial": "..."}
# }
```

### CLI Pipeline
```bash
# 1. Generate unsigned PDF from contract JSON
python report-signing/generate_report.py --input report.json --output report-signing/samples/REP-001.pdf

# 2. Sign PDF (writes separate signed PDF; preserves original)
python report-signing/sign_report.py \
  --input report-signing/samples/REP-001.pdf \
  --output report-signing/signed/REP-001.signed.pdf \
  --cert pki/public/report-signer.crt \
  --key deployment/signing/keys/report-signer.key \
  --chain pki/public/issuing.crt

# 3. Verify signed PDF against CA chain and CRL (exit codes: 0=valid, 2=invalid, 3=indeterminate)
python report-signing/verify_report.py \
  --input report-signing/signed/REP-001.signed.pdf \
  --ca-file pki/public/ca-chain.crt \
  --crl lifecycle/public/issuing.crl \
  --require-crl
```

---

## 4. Security Guarantees & Error Semantics

- **Original Preservation:** `sign_report.py` rejects `--input == --output` and writes atomically via a `.tmp` file so failures never corrupt or overwrite the original PDF.
- **Full-Document Coverage:** `verify_report.py` rejects any PDF with unsigned trailing bytes after the signed `/ByteRange` (mitigating PDF append/shadow attacks).
- **Safe Failure Modes:** Missing CA chain or missing required CRL returns `indeterminate` (exit code `3`), never falsely reporting `valid`. Tampered bytes or revoked signing keys return `invalid` (exit code `2`).

---

## 5. Unresolved / Pending Authoritative PKI Integration

1. **Authoritative Signing Certificate:** Awaiting Member R's issuance of `pki/public/report-signer.crt` from `deployment/signing/report-signer.csr`.
2. **Authoritative CRL & Day 3 Tests (`TC23`–`TC25`):** Automated tests in `tests/A/test_report_signing.py` pass using an ephemeral local CA/CRL fixture; Member A will repeat `TC23`–`TC25` against R's authoritative PKI and record observed evidence (`E-A-01`–`E-A-03`) during `D3-A01`.
3. **Timestamping (RFC 3161 TSA):** Lab prototype embeds signing time (`/M`) without an external trusted TSA; rationale and post-expiry caveat are documented in `docs/A/pdf-verification-guide.md`.
