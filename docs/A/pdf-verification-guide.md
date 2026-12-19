# PDF Diagnostic Report Verification Guide & Residual Risks (D4-A05 / CR8)

> **Owner:** Member A  
> **Audience:** Non-technical patients, referring physicians, clinic receptionists, and third-party verifiers (supports `TC23`–`TC25`).

---

## 1. How to Verify Your Dhrubotara Diagnostic Report (No IT Background Needed)

Every official PDF report downloaded from `https://portal.dhrubotara.test` carries a built-in digital signature from **Dhrubotara Diagnostics Report Signing**. Follow these simple steps to check that your report is genuine and has not been altered:

### Method A — Quick Portal Verification (Easiest)
1. Open **`https://portal.dhrubotara.test`** in your browser and confirm the address bar shows the HTTPS padlock with no certificate warning.
2. Enter your **Report ID** (for example, `REP-001`) into the **Verify Report** box and click **Verify**.
3. Check the result:
   - **`valid`** — The report is genuine, unmodified, and signed by an active Dhrubotara signing certificate.
   - **`invalid`** — **Do not trust this report.** Either the file was altered after signing, the signature is missing, or the signing key has been revoked. Request a fresh copy directly from Dhrubotara Diagnostics.
   - **`indeterminate`** — Verification could not confirm revocation status right now (for example, the revocation list is temporarily unavailable). Treat as unverified until confirmed.

### Method B — Offline / Command-Line Verification (For Clinics & Auditors)
Download the official public trust chain (`root.crt` + `issuing.crt`) and current revocation list (`issuing.crl`) from Dhrubotara's public trust page, then run:
```bash
python report-signing/verify_report.py \
  --input REP-001.signed.pdf \
  --ca-file pki/public/ca-chain.crt \
  --crl lifecycle/public/issuing.crl \
  --require-crl
```
- **Exit code `0` (`"status": "valid"`):** Genuine and unmodified.
- **Exit code `2` (`"status": "invalid"`):** Tampered file, unsigned trailing bytes, untrusted signer, or **revoked signing certificate**.
- **Exit code `3` (`"status": "indeterminate"`):** Trust chain or CRL unavailable; do not accept as verified.

### Method C — Standard PDF Reader (Adobe Acrobat / Desktop Reader)
1. Import Dhrubotara's lab public Root CA certificate (`root.crt`) into your PDF reader's Trusted Certificates list (lab environments only — never install lab roots on personal production devices).
2. Open the signed PDF and open the **Signature Panel**.
3. Confirm the signer is **`Dhrubotara Diagnostics Report Signing` (`report-signer.dhrubotara.test`)** and that the document shows **no modifications since signing**.

---

## 2. Timestamping Decision (D1-A07 / CR8, CR11)

- **Decision for Lab Prototype:** Signed PDFs embed the signing service's UTC signing time (`/M (D:YYYYMMDDHHMMSS+00'00')`) inside the PDF signature dictionary, **without** calling an external third-party RFC 3161 Time Stamping Authority (TSA).
- **Rationale:** The lab runs on an isolated `internal: true` network with no external internet access, and running a separate internal TSA is outside the 64-hour project scope.
- **Limitation & Long-Term Impact:** Without a trusted RFC 3161 timestamp, once the signing certificate expires (or is later revoked), a verifier cannot cryptographically prove that a historical PDF was signed *before* expiration/revocation.
- **Production Upgrade Path:** In production, integrate an RFC 3161 TSA (or CCA-licensed timestamping service) and PAdES-LTV (Long-Term Validation) embedding of CRLs/OCSP responses so diagnostic reports remain verifiable for years.

---

## 3. Legal & Technical Caveat

- A **`valid`** result proves **technical integrity and authenticity within Dhrubotara Diagnostics' private PKI** (the report was generated and signed by Dhrubotara and has not been altered).
- Because this prototype uses a **private academic lab CA** rather than a Bangladesh **CCA-licensed Certifying Authority**, the signature does not carry statutory legal non-repudiation under the ICT Act, 2006 (see [legal-compliance-cr14.md](legal-compliance-cr14.md)).

---

## 4. Residual Risks (CR8)

| Residual Risk | Impact | Mitigation / Acceptance |
|---|---|---|
| **User skips verification** | Patient/employer accepts a visually convincing forged PDF without checking the signature. | Plain-language guide above + prominent verification notice in every PDF footer + portal `/verify` integration. |
| **No RFC 3161 TSA in lab** | Reports cannot prove pre-expiry signing time after certificate expiration. | Documented above; planned RFC 3161 / PAdES-LTV upgrade in production. |
| **Software-protected signing key (no HSM in lab)** | Host OS compromise could expose `report-signer.key`. | Local `0600` permissions, strict key isolation inside `sign_report.py`, gitignored `*.key`, rapid CRL revocation (`TC25`), and HSM migration in production. |
| **CRL propagation window (≤ 15 min)** | A newly compromised signing key could verify as valid until the updated CRL is fetched. | Short CRL refresh interval, `--require-crl` fail-safe (`indeterminate`), and emergency CRL publication playbook (`D2-R09`). |
