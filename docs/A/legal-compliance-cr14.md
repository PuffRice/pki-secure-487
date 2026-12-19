# Legal Compliance Analysis (D3-A04 / CR14)

> **Owner:** Member A (Draft prepared for `D3-A04`; Member A performs final verification of exact statutory section numbers against official Bangladesh Gazette / `bdlaws.minlaw.gov.bd` texts during Human-led `D4-A01`.)  
> **Scope:** Report Section 11 (CR14) — Cyber offences, privacy/data protection, digital signatures vs. technical validity, telecom/lawful access, CA licensing, international comparator, and authorized testing statement.

---

## 1. Applicable Bangladeshi Legal Framework

### 1.1 Cyber Offences & Unauthorized Access
- **Historical baseline only.** The [ICT Division index](https://ictd.gov.bd/pages/laws?page=1&page_size=100) lists the Cyber Protection Act 2026 and a 2026 amendment. Verify the operative Bengali text, section numbers and commencement before relying on the following earlier analysis. **Cyber Security Ordinance, 2025** (promulgated May 2025, repealing the **Cyber Security Act, 2023**, which had replaced the Digital Security Act, 2018): Refocuses Bangladesh's cybercrime regime on technical offences — unauthorized access to computer systems/networks, illegal data tampering, damage to digital systems, identity fraud, and cyber-enabled impersonation.
- **System Implications for Dhrubotara Diagnostics:**
  - Unauthorized branch uploads (`T-03`), tampering with diagnostic reports (`T-08`), or impersonating an executive to obtain a rogue certificate (`CR13`) constitute actionable technical offences.
  - Maintaining tamper-evident audit logs (`upload_audit_log`, `tls/logs/`, `EX4` issuance transparency log) preserves evidentiary integrity while limiting log contents to sanitized metadata (no private keys or unnecessary PHI).

### 1.2 Digital Signatures, CA Licensing & Technical vs. Legal Validity
- **Information and Communication Technology (ICT) Act, 2006** and the **Controller of Certifying Authorities (CCA)**:
  - The ICT Act, 2006 establishes statutory legal recognition for digital signatures (equating qualifying asymmetric-cryptography digital signatures with handwritten signatures) and empowers the **CCA** to license and regulate Certifying Authorities (CAs) in Bangladesh.
- **Critical Distinction — Technical Validity vs. Statutory Legal Recognition:**
  | Dimension | Dhrubotara Private Lab PKI (`report-signer.dhrubotara.test`) | CCA-Licensed Certifying Authority |
  |---|---|---|
  | **Technical Integrity & Authenticity** | **Yes:** Proves cryptographically that a PDF has not been modified since signing and originated from Dhrubotara's signing key (`CR8`, `TC23`–`TC25`). | **Yes:** Same cryptographic assurance (RSA/ECDSA CMS). |
  | **Statutory Legal Recognition / Non-Repudiation** | **No (internal/contractual trust only):** A private self-hosted CA is **not** a CCA-licensed Certifying Authority and does not automatically carry statutory presumptions of legally binding e-signatures under Bangladeshi law. | **Yes:** Recognized under the ICT Act, 2006 & CCA PKI rules for courts, e-GP, and statutory filings. |
  | **Licensing Requirement** | Permitted for **internal organizational / closed-group** or **isolated academic lab** use without public CA licensing. | Mandatory CCA license required before issuing publicly relied-upon statutory digital certificates in Bangladesh. |
- **Operational Recommendation:** In production, Dhrubotara Diagnostics should either (a) clearly disclose on every PDF that the signature provides **institutional integrity verification** rather than a statutory CCA-licensed digital signature, or (b) procure a **CCA-licensed organizational signing certificate** (and trusted RFC 3161 timestamping) for legally binding medico-legal reports.

### 1.3 Personal Data Protection & Patient Privacy
- **Personal Data Protection Framework (Personal Data Protection Ordinance, 2025 → Personal Data Protection Act, 2026):**
  - Establishes data-controller obligations for lawful basis/consent, purpose limitation, data minimization, technical security safeguards, data-subject rights (access, correction, deletion), breach accountability, and cross-border transfer controls.
  - Clinical diagnostic records are **sensitive personal health data**, requiring elevated confidentiality and integrity controls.
- **Design Alignment:** Enforcing TLS 1.2+/1.3 + HSTS on the portal (`CR5`), mTLS + branch authorization on uploads (`CR6`), least-privilege DB access, and sanitized logging directly support statutory "reasonable security safeguards" and data-minimization duties.

### 1.4 Telecommunications & Lawful Access
- **Bangladesh Telecommunication Regulation Act, 2001** (and recent lawful-interception oversight reforms proposing centralized, auditable interception governance such as CLIP and criminalizing unauthorized monitoring):
  - Prohibits unauthorized third-party interception of communications while requiring licensed telecom operators to comply only with statutorily authorized lawful-access orders.
- **Design Alignment:** Dhrubotara is a diagnostic healthcare provider (not a telecom carrier), so encrypting patient and branch traffic end-to-end with strong TLS/mTLS (`CR5`, `CR6`) protects against unauthorized interception without obstructing lawful judicial requests served directly on Dhrubotara's head-office data controller (governed by a documented lawful-request & verification workflow in A2).

---

## 2. International Comparator (EU GDPR & US HIPAA)

| Control Area | Bangladesh Framework (ICT Act 2006 / CSO 2025 / PDPA 2026) | EU GDPR (Art. 9, Art. 32) / eIDAS & US HIPAA Security Rule | Gap / Takeaway for Dhrubotara |
|---|---|---|---|
| **Health Data Sensitivity** | Protected under PDPA sensitive-data rules; implementing regulations still maturing. | Explicitly classified as Special Category Data (GDPR Art. 9) / ePHI (HIPAA §164.312) with mandatory encryption, access audit, and breach-notification timelines (72h GDPR / 60d HIPAA). | Adopt GDPR/HIPAA-grade technical baselines (TLS 1.2+/1.3, mTLS, audit logs, 72-hour internal breach escalation) ahead of domestic secondary rules. |
| **Electronic Signatures** | Requires CCA-licensed CA for statutory presumption (strict PKI model). | eIDAS distinguishes Simple, Advanced (AdES), and Qualified (QES) signatures; our PDF signature corresponds technically to an **AdES-equivalent** (not QES). | Document clearly that lab PDF signatures provide AdES-like integrity, and plan CCA-licensed QES/RFC 3161 upgrade for medico-legal use. |

---

## 3. Authorized Testing & Academic Lab Boundaries Statement

All security architecture prototyping, cryptographic key generation, TLS/mTLS downgrade testing (`TC13`–`TC14`), unauthorized-upload testing (`TC17`–`TC21`), and PDF tampering tests (`TC24`–`TC25`) in this project are conducted **exclusively**:
1. Inside an **isolated academic lab network** (Docker `internal: true` / host-only VMs) with **zero external internet scanning or third-party targets**.
2. Using reserved **`.test`** hostnames (`portal.dhrubotara.test`, `api.dhrubotara.test`, `branch-01.dhrubotara.test`).
3. Using **100% synthetic patient and diagnostic data** (`SYN-001`–`SYN-015`, `REP-001`–`REP-015`) with no real personal health information.
4. Under **course instructor authorization (Form A)**, with a binding commitment to destroy all lab CA private keys and remove lab root trust anchors at semester end.

> **D4-A01 Verification Checklist (Human-led):** Before final report freeze, Member A will verify the exact Gazette citation numbers and commencement dates of the Cyber Security Ordinance 2025, Personal Data Protection Act 2026, and ICT Act 2006 (Sections 5–12, 18–36) against official `bdlaws.minlaw.gov.bd` / CCA publications and confirm Form A sign-off.
