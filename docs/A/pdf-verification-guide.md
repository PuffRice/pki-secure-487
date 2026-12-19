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
Use the lab’s independently pinned chain and current signed CRL. Place REP-001.signed.pdf and REP-001.signed.pdf.tsr in the same directory and run from the lab checkout.

```bash
python report-signing/verifier.py REP-001 --directory /path/to/reports
```
- **Exit code `0` (`"status": "valid"`):** Genuine and unmodified.
- **Exit code `2` (`"status": "invalid"`):** Tampered file, unsigned trailing bytes, untrusted signer, or **revoked signing certificate**.
- **Exit code `3` (`"status": "indeterminate"`):** Trust chain or CRL unavailable; do not accept as verified.

### Method C — Standard PDF Reader (Adobe Acrobat / Desktop Reader)
1. Import Dhrubotara's lab public Root CA certificate (`root.crt`) into your PDF reader's Trusted Certificates list (lab environments only — never install lab roots on personal production devices).
2. Open the signed PDF and open the **Signature Panel**.
3. Confirm the signer is **`Dhrubotara Diagnostics Report Signing` (`report-signer.dhrubotara.test`)** and that the document shows **no modifications since signing**.

---

## 2. Timestamp and publication

Keep the signed PDF and its matching .tsr receipt together. A date printed in the PDF is not independent evidence. The portal verifies a separate lab timestamp over the final signed bytes. A missing receipt leaves verification indeterminate. An invalid receipt or revoked TSA certificate blocks release. The lab time source provides no external legal assurance. Contact the laboratory through its registered number if verification fails. Do not rely on a screenshot or on a forwarded PDF without verification.

## 3. Legal & Technical Caveat

- A **`valid`** result proves **technical integrity and authenticity within Dhrubotara Diagnostics' private PKI** (the report was generated and signed by Dhrubotara and has not been altered).
- Because this prototype uses a **private academic lab CA** rather than a Bangladesh **CCA-licensed Certifying Authority**, the signature does not carry statutory legal non-repudiation under the ICT Act, 2006 (see [legal-compliance-cr14.md](legal-compliance-cr14.md)).

---

## 4. Residual Risks (CR8)

| Residual Risk | Impact | Mitigation / Acceptance |
|---|---|---|
| **User skips verification** | Patient/employer accepts a visually convincing forged PDF without checking the signature. | Plain-language guide above + prominent verification notice in every PDF footer + portal `/verify` integration. |
| **Software-protected signing key (no HSM in lab)** | Host OS compromise could expose `report-signer.key`. | Local `0600` permissions, strict key isolation inside `sign_report.py`, gitignored `*.key`, rapid CRL revocation (`TC25`), and HSM migration in production. |
| **CRL propagation window (≤ 15 min)** | A newly compromised signing key could verify as valid until the updated CRL is fetched. | Short CRL refresh interval, `--require-crl` fail-safe (`indeterminate`), and emergency CRL publication playbook (`D2-R09`). |
