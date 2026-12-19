# Member A Presentation Contribution — Threats, PDF Signing, Law & Ethics (D4-A06 / CR17)

> **Presenter:** Member A  
> **Project:** Dhrubotara Diagnostics — Private PKI & Secure Communication  
> **Scope of Member A's Slides:** Threat Model & AI Impersonation (CR3, CR13), Signed PDF Diagnostic Reports (CR8), Legal Compliance (CR14), Ethical Impact (CR15), and Post-Quantum Signature Migration (EX3 / CR18).  
> **Note for Final Assembly (R):** Evidence IDs marked `[E-A-XX]` should be filled in from Member A's observed Day 3 test runs before final deck export.

---

## Slide 1 — Real-System Trust Boundaries & Threat Model (CR1, CR3)

### Core Architecture & Six Trust Boundaries
- **TB-1:** External Patient/Doctor ↔ Patient Portal (`HTTPS`, TLS 1.2+/1.3, HSTS)
- **TB-2:** Branch Workstation ↔ Upload API (`mTLS`, CRL check, cert-to-branch mapping)
- **TB-3:** Head-Office Services ↔ Diagnostic Database & Audit Logs
- **TB-4:** Report Generator ↔ Isolated PDF Signing Service (`RSA-3072`)
- **TB-5:** Services/Operators ↔ Online Issuing CA, CRL & Transparency Log (`EX4`)
- **TB-6:** Online Issuing CA ↔ Air-Gapped Offline Root CA (`ECDSA P-384`)

### Top STRIDE Risks Addressed
| STRIDE Threat | Target Boundary | Control Implemented |
|---|---|---|
| **Spoofing** | Rogue branch uploads fake lab results (`TB-2`) | mTLS `clientAuth` + cert-to-branch DB mapping + reject client-supplied `branch_id` |
| **Tampering** | Post-issuance alteration of PDF lab values (`TB-4`) | ISO 32000-1 `/adbe.pkcs7.detached` `RSA-3072` signature + full-file ByteRange check |
| **Repudiation / Misissuance** | Unauthorized or out-of-policy certificate (`TB-5`) | Approval workflow (`CR13`) + append-only issuance transparency log (`EX4`) |
| **Information Disclosure** | TLS downgrade / passive interception (`TB-1`) | TLS 1.2 AEAD / TLS 1.3 only, HSTS, HTTP→HTTPS redirect |

> **Speaker Notes:** Emphasize that our threat model is anchored to six explicit trust boundaries from the Level 1 DFD, and every high-risk threat maps directly to an automated or procedural control plus a validation test case.

---

## Slide 2 — Emerging Threat: AI-Enabled Impersonation (CR13)

### Attack Scenario
- Adversary uses AI-assisted social engineering (deepfake voice/urgent executive email style — modeled safely via written role-play, no real-person synthesis) to pressure a CA operator into issuing an **urgent unverified server or signing certificate**.

### Layered Defenses
1. **Process Control:** Mandatory out-of-band approval workflow for all sensitive CSRs (no emergency bypass via chat/phone).
2. **Technical Control:** Strict KU/EKU profile enforcement prevents a branch `clientAuth` cert from impersonating `serverAuth` or document signing.
3. **Detective Control (`EX4`):** Append-only issuance transparency log + automated out-of-policy alerting detects unauthorized issuance even if an operator is coerced.
4. **Validation:** Verified in **TC04** (issuance without approval rejected) and **TC26** (urgent unverified impersonation request blocked).

> **Speaker Notes:** Highlight that cryptography alone cannot stop social engineering — CR13 pairs PKI profile enforcement with human verification gates and EX4 transparency monitoring.

---

## Slide 3 — Digitally Signed Diagnostic PDF Reports (CR8)

### Design & Key Isolation
- **Algorithm:** `RSA-3072` with `SHA-384` (chosen for broad PDF reader compatibility; post-quantum migration path to NIST FIPS 204 `ML-DSA` once PDF reader support matures).
- **Identity Model:** Organization-level signing certificate (`report-signer.dhrubotara.test`) isolated inside `report-signing/sign_report.py`; private key generated locally (`0600`), never committed or exposed to the portal.
- **Format:** Standards-compliant ISO 32000-1 incremental update (`/SubFilter /adbe.pkcs7.detached`, full-document `/ByteRange`).

### Verification Contract (`verify_report.py`)
- Returns deterministic **`valid`**, **`invalid`**, or **`indeterminate`** with an explicit reason:
  - **TC23 (Genuine PDF):** Cryptographic signature + CA chain + CRL check pass → `valid` `[E-A-01]`
  - **TC24 (Modified / Appended PDF):** Byte tampering or unsigned trailing bytes detected → `invalid` `[E-A-02]`
  - **TC25 (Revoked Signing Key):** CRL flags revoked signer certificate → `invalid` `[E-A-03]`
  - **Unavailable CRL (when required):** Fails safely as `indeterminate` (never silently accepts).

> **Speaker Notes:** Explain why we chose organizational signing over per-doctor tokens for the lab prototype (operational feasibility and centralized key protection) and note the clear legal distinction covered on the next slide.

---

## Slide 4 — Legal Compliance Analysis (CR14)

### Key Bangladeshi Legal Dimensions *(verify exact current statutory citations in D4-A01)*
- **Cyber Offences & Unauthorized Access:** Applicable Bangladeshi cyber-security legislation governs unauthorized system access, data tampering, and impersonation — requiring strict **lab-only authorization** and **synthetic data** for all security testing.
- **Digital Signatures vs. Technical PDF Validity:**
  - *Technical validity:* Our private PKI proves integrity and authenticity within Dhrubotara's trust domain.
  - *Legal recognition:* Statutory presumptions for legally binding digital signatures under Bangladesh's ICT Act / Controller of Certifying Authorities (CCA) framework require a **licensed Certifying Authority**, not a self-hosted private lab CA.
- **Privacy & Health Data Protection:** Patient diagnostic records are high-sensitivity data; encryption in transit, least-privilege storage, and sanitized logging reduce breach liability.
- **Telecom / Lawful Access & International Comparator:** Compared against international healthcare/data-protection benchmarks (e.g., GDPR health-data safeguards / HIPAA technical safeguards) to identify compliance gaps.

> **Speaker Notes:** Be ready for viva questions on the difference between *technical cryptographic verification* and *statutory legal non-repudiation* under a licensed CCA.

---

## Slide 5 — Ethical Impact & Safeguards (CR15)

### Core Ethical Dilemma
- **Strict Security vs. Equitable Healthcare Access:** Enforcing **TLS 1.2+/1.3 only** (no legacy fallback) and **fail-closed CRL checks** protects patient confidentiality and report integrity, but can temporarily lock out under-resourced rural branches with older PCs or unstable internet links.

### Ethical Analysis
- **Professional Code & Framework:** Evaluated using the **ACM Code of Ethics** (avoid harm, protect privacy, be fair and do not discriminate) and a **Rights-Based / Utilitarian** ethical framework.
- **Opposing View Considered:** Allowing legacy TLS or fail-open uploads maximizes short-term clinic availability — but exposes vulnerable patients to silent record interception or forged diagnostic results (greater clinical harm).
- **Concrete Design Safeguards:**
  - Documented upgrade / managed local-gateway path for legacy branch hardware.
  - Local branch queuing & retry during transient CRL/link outages (tested in **TC22**).
  - Non-technical PDF verification guide so patients without IT expertise can verify reports.
  - Strict synthetic-data rule and post-semester lab CA key destruction.

> **Speaker Notes:** Emphasize how ethical reasoning directly shaped our engineering trade-offs (e.g., queuing + clear user verification guide rather than weakening TLS).

---

## Slide 6 — Post-Quantum Readiness & Adaptation Plan (EX3, CR18)

### Cryptographic Inventory & Migration Triggers
| Asset | Current Classical | Target Post-Quantum | Trigger for Migration |
|---|---|---|---|
| **TLS Key Exchange** | X25519 | Hybrid `X25519 + ML-KEM-768` (FIPS 203) | Harvest-now-decrypt-later risk; immediate where library supports |
| **Root / Issuing CA** | ECDSA P-384 | `ML-DSA-87` / `SLH-DSA` & `ML-DSA-65` (FIPS 204/205) | CA/OpenSSL & client ecosystem standardization |
| **PDF Report Signing** | RSA-3072 | `ML-DSA` (FIPS 204) | Major PDF reader & CCA/legal standard adoption |

### Change Drivers Covered in Adaptation Plan (CR18)
1. **AI-Assisted Impersonation:** Strengthen out-of-band verification & automated issuance anomaly detection (`EX4`).
2. **Shorter Certificate Lifetimes & Automation:** Transition from manual CSRs to automated renewal (e.g., ACME-style internal enrollment) + proactive expiry monitoring.
3. **Legal & Post-Quantum Evolution:** Align with updated Bangladeshi data-protection / CCA rules and phased NIST FIPS 203/204/205 rollout.

> **Speaker Notes:** Tie back to S's EX3 technical TLS hybrid test (TC30) and R's EX4 transparency log (TC27–TC29) to show how all three members' work connects as one coherent system.
