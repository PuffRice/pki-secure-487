# Post-Quantum Cryptographic Inventory, Migration Plan & Adaptation Plan (D3-A06 / D4-A03 / EX3, CR18)

> **Owner:** Member A (documentation & signature migration plan for EX3 + adaptation plan for CR18; complements Member S's technical hybrid TLS negotiation testing in `post-quantum/` / `TC30`.)  
> **Scope:** Report Section 14 (CR18) & EX3 acceptance criteria (complete cryptographic inventory, NIST FIPS 203/204/205 migration roadmap, and ≥ 3 change drivers with explicit triggers and design changes).

---

## 1. Complete Cryptographic Inventory (EX3)

| Asset / Component | Current Classical Algorithm | Key Size / Params | Hash / AEAD | Quantum Threat (Shor / Grover) | Target Post-Quantum Algorithm | Priority |
|---|---|---|---|---|---|---|
| **TLS Key Exchange** (Portal & Upload API) | ECDHE (`X25519` / `P-256`) | 256-bit | TLS 1.3 / 1.2 | **High (Shor — Harvest-Now-Decrypt-Later)** | **Hybrid `X25519 + ML-KEM-768`** (NIST FIPS 203) | **P0 — Immediate** |
| **TLS Bulk Encryption** | `AES-256-GCM` / `CHACHA20-POLY1305` | 256-bit | AEAD | Low (Grover halves to 128-bit security — still safe) | Keep `AES-256-GCM` | Maintain |
| **Offline Root CA** | `ECDSA P-384` | 384-bit | `SHA-384` | Medium-Long (Shor breaks authenticity once CRQC exists) | **`ML-DSA-87`** (FIPS 204) or **`SLH-DSA-SHA2-256s`** (FIPS 205) | **P1 — Long-lived anchor** |
| **Online Issuing CA** | `ECDSA P-384` | 384-bit | `SHA-384` | Medium (Shor) | **`ML-DSA-65`** (NIST FIPS 204) | **P1** |
| **Portal TLS Server Cert** | `ECDSA P-256` | 256-bit | `SHA-384` | Medium (Shor) | **`ML-DSA-44`** (or Composite ECDSA+ML-DSA) | **P2** |
| **Branch mTLS Client Certs** | `ECDSA P-256` | 256-bit | `SHA-384` | Medium (Shor) | **`ML-DSA-44`** (NIST FIPS 204) | **P2** |
| **PDF Document Signing** | `RSA-3072` | 3072-bit | `SHA-384` | Medium-High (long-term report archival integrity) | **`ML-DSA-65`** (FIPS 204, subject to PDF/ISO 32000 & reader support) | **P2 — Reader-gated** |
| **Hashing & Integrity** (CRLs, EX4 log, payload hashes) | `SHA-384` / `SHA-256` | 384 / 256-bit | — | Low (Grover collision resistance remains ≥128-bit for SHA-384) | Standardize on **`SHA-384` / `SHA-512`** | Maintain |

---

## 2. NIST FIPS 204 / 205 Signature Migration Roadmap (EX3)

### Phase 1 — Crypto-Agility & Hybrid Key Establishment (Now – 12 Months)
- **Action:** Enable hybrid **`X25519MLKEM768`** (FIPS 203) on Portal and Upload API TLS 1.3 endpoints (evidenced by Member S in `TC30` / `post-quantum/`), immediately neutralizing **Harvest-Now-Decrypt-Later (HNDL)** attacks against patient health records.
- **Action:** Maintain this cryptographic inventory in Git and decouple certificate profile templates (`pki/`) from hardcoded algorithm names.

### Phase 2 — Dual-Hierarchy / Composite CA Readiness (12 – 24 Months)
- **Action:** Stand up a parallel PQC Offline Root CA (`SLH-DSA` FIPS 205 for conservative hash-based longevity, or `ML-DSA-87` FIPS 204) and Issuing CA (`ML-DSA-65`) once OpenSSL 3.5+, Python `ssl`, and enterprise TLS proxies stabilize IETF composite/pure PQC X.509 OIDs.
- **Action:** Validate larger PQC certificate and handshake sizes (ML-DSA-44/65 signatures are ~2.4–3.3 KB vs. ~64–96 B for ECDSA) on low-bandwidth rural branch links.

### Phase 3 — End-Entity & PDF Signing Cutover (24 – 48 Months)
- **Action:** Rotate branch mTLS and server certificates to `ML-DSA-44` via automated short-lived enrollment.
- **Action:** Migrate `report-signing/` from `RSA-3072` to `ML-DSA-65` (FIPS 204) once ISO 32000 / PDF 2.0 CMS extensions, major PDF readers (Adobe Acrobat, Chrome/Edge PDFium), and Bangladesh CCA guidelines support PQC PDF signatures. For archival reports signed earlier with RSA-3072, apply PQC re-timestamping / archival evidence records.

---

## 3. Adaptation Plan & Change Drivers (CR18 — ≥ 3 Drivers)

| Change Driver | Concrete Monitoring Trigger | Architectural & Operational Design Change | Owner |
|---|---|---|---|
| **1. Post-Quantum Cryptography (EX3)** | (a) OpenSSL/browser/PDF-reader general availability of FIPS 204/205 X.509 & CMS OIDs; (b) NIST/CNSA 2.0 deprecation milestones; (c) CRQC breakthroughs. | Deploy hybrid `X25519+ML-KEM-768` first (Phase 1); stand up parallel FIPS 204/205 CA hierarchy (Phase 2); cut over mTLS & PDF signing once reader/CCA support matures (Phase 3); budget for larger certificate chain sizes over branch links. | S + A + R |
| **2. Shorter Certificate Lifetimes & Automation** | (a) Industry/CA/B Forum reduction of TLS leaf lifetimes toward 47 days (or internal policy shift to 30-day branch certs); (b) ≥ 2 missed manual renewals or expiry warnings (`TC11`). | Replace manual CSR-via-PR workflows with an internal **ACME-style automated enrollment server** (step-ca / internal ACME endpoint) bound to pre-authorized branch hardware identities, reducing human error and shrinking compromise exposure windows. | R + S |
| **3. Escalating AI-Enabled Impersonation (`CR13`)** | (a) Any detected social-engineering / deepfake impersonation attempt against IT or CA staff (`TC26`); (b) Rise in automated voice/video cloning attacks in healthcare. | Upgrade out-of-band approval from manual callback to **cryptographically signed FIDO2/WebAuthn hardware-key dual approvals** inside `approval-workflow/`, and add external witness checkpoints to the `EX4` transparency log so even a compromised Issuing CA host cannot rewrite issuance history. | R + A |
| **4. Bangladeshi Legal & Regulatory Evolution (`CR14`)** | (a) Secondary rules enacted under the Personal Data Protection Act 2026 (mandatory breach timelines, health-data localization); (b) CCA e-Sign / PQC PKI standard updates; (c) Production launch beyond academic lab. | Obtain a **CCA-licensed organizational signing certificate** + RFC 3161 trusted timestamping for legally binding medico-legal reports; migrate lab SQLite to hardened PostgreSQL with encrypted backups; move CA & signing private keys into FIPS 140-3 HSMs; formalize 72-hour breach-notification SOP. | A + R + S |

---

## 4. Reflection Link (Template A9 Input)
- Designing for crypto-agility early (separating `generate_report.py`, `sign_report.py`, and `verify_report.py`, and isolating keys per role) makes future migration from `RSA-3072` to `ML-DSA` and from manual CSRs to ACME an incremental module swap rather than a system rewrite.
