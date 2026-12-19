# Dhrubotara Diagnostics — Organization and System Description (CR1)

> **Owner:** Member A (Day 1 — Task `D1-A02`)  
> **Scope:** Real-world target system description for Section 2 of the technical report. (See [lab-architecture.md](../../docs/S/lab-architecture.md) for Member S's isolated lab replica.)  
> **Data Notice:** Dhrubotara Diagnostics is a fictional organization. All domains use `.test` and all sample patient/laboratory records in this repository are strictly synthetic.

---

## 1. Organizational Overview

**Dhrubotara Diagnostics** is a multi-branch clinical diagnostic and pathology network operating a central head-office laboratory in Dhaka and three collection branches in and around the city. Two IT officers administer the services. The five synthetic database entries include extra test identities for authorization checks.

The organization processes sensitive patient medical and laboratory data daily:
- **Collection and regional branches** register patients, collect specimens, perform local or automated analyzer measurements, and transmit structured diagnostic results to the central head-office system.
- **Head-office clinical and IT operations** store diagnostic records, generate official PDF diagnostic reports, digitally sign reports for integrity and authenticity, and publish reports to a patient/doctor web portal.
- **Patients and referring physicians** access and download diagnostic reports over the internet and need a simple, trustworthy way to verify that a downloaded PDF report is genuine and unmodified.

Because diagnostic reports directly influence clinical decisions and contain sensitive personal health information (PHI), unauthorized disclosure, tampering, branch impersonation, or forged reports pose severe clinical, legal, and reputational risks.

---

## 2. Target System Architecture and Core Workflows

To protect end-to-end communication and document integrity without relying on untrusted ad-hoc credentials, Dhrubotara Diagnostics deploys an internal **two-tier Public Key Infrastructure (PKI)** supporting three primary operational workflows:

### 2.1 Private Two-Tier PKI (Trust Foundation)
- **Offline Root CA (`ECDSA P-384`, SHA-384):** Air-gapped / disconnected trust anchor used exclusively to sign the Online Issuing CA certificate and root CRL/maintenance operations. Kept powered off during routine operations.
- **Online Issuing CA (`ECDSA P-384`, SHA-384):** Issues short-to-medium-lived end-entity certificates under strict certificate profiles (Key Usage / Extended Key Usage separation) and publishes signed Certificate Revocation Lists (CRLs).
- **Governance & Transparency:** Sensitive certificate requests require an out-of-band approval workflow (CR13), and all issuances are recorded in a protected append-only issuance transparency log with policy-violation detection (EX4).

### 2.2 Workflow A — Authenticated Branch Result Upload (CR6)
1. An authorized branch workstation (`branch-XX.dhrubotara.test`) holds a locally generated `ECDSA P-256` private key and an Issuing-CA-signed client certificate (`EKU: clientAuth`).
2. The branch connects to the Head-Office Upload API (`https://api.dhrubotara.test/v1/uploads`) using **mutual TLS (mTLS)**.
3. The API verifies the branch certificate chain against the internal Root/Issuing CA, checks certificate revocation (CRL), confirms the `clientAuth` profile, and maps the verified certificate identity to an authorized branch record.
4. Client-supplied branch identifiers in the HTTP body are rejected; branch attribution comes solely from the authenticated certificate. Rejected connections are logged with reasons and never write to the database.

### 2.3 Workflow B — Digitally Signed Diagnostic PDF Reports (CR8)
1. Authorized head-office staff or automated report services generate a structured PDF diagnostic report from validated database records.
2. The Report Signing Service signs the PDF using a dedicated `RSA-3072` document-signing key and certificate issued by the Online Issuing CA (kept strictly separated from TLS/mTLS keys).
3. Patients, doctors, and third-party clinics can verify the signed PDF against Dhrubotara's trust chain and revocation data, immediately detecting any post-issuance tampering or revoked signing keys.

### 2.4 Workflow C — Secure Patient & Doctor Portal (CR5)
1. Patients and physicians connect to `https://portal.dhrubotara.test` over hardened **HTTPS** (`ECDSA P-256` server certificate with `EKU: serverAuth`, TLS 1.2+/1.3 only, strong cipher suites, HSTS enabled, HTTP automatically redirected to HTTPS).
2. Users retrieve their signed diagnostic reports and can access verification guidance and public trust-chain instructions.

---

## 3. System Components and Cryptographic Baseline

| Component | Role | Classical Algorithm | Post-Quantum Migration Target (EX3) |
|---|---|---|---|
| **Offline Root CA** | Root trust anchor (offline) | ECDSA P-384 / SHA-384 | ML-DSA-87 or SLH-DSA |
| **Online Issuing CA** | End-entity issuance & CRL | ECDSA P-384 / SHA-384 | ML-DSA-65 |
| **Patient Portal & Upload API** | HTTPS / mTLS server endpoints | ECDSA P-256 | ML-DSA-44 |
| **Branch Workstations** | mTLS client authentication | ECDSA P-256 | ML-DSA-44 |
| **PDF Report Signer** | Document integrity & authenticity | RSA-3072 | ML-DSA (subject to PDF reader support) |
| **TLS Key Exchange** | Transport confidentiality | X25519 (proposed) | Hybrid X25519 + ML-KEM-768 |
| **Symmetric Encryption** | Bulk transport encryption | AES-256-GCM (proposed) | AES-256-GCM |

---

## 4. Trust Boundaries

1. **External User ↔ Patient Portal (`TB-1`):** Untrusted public internet to head-office web tier; protected by server-authenticated HTTPS, HSTS, and strict hostname/SAN validation.
2. **Branch Workstation ↔ Head-Office Upload API (`TB-2`):** Inter-branch network to head-office ingestion API; protected by mTLS, EKU enforcement, CRL verification, and certificate-to-branch authorization mapping.
3. **Head-Office Services ↔ Diagnostic Database (`TB-3`):** Application tier to persistent data store; protected by least-privilege access, input validation, and audit logging.
4. **Report Generator ↔ PDF Signing Service (`TB-4`):** Internal signing boundary; private signing key remains isolated inside the signing service and is never exposed to the portal or branch clients.
5. **Lab Services ↔ Online Issuing CA & CRL Distribution (`TB-5`):** Certificate lifecycle and revocation boundary; protected by CSR verification, approval workflow, and issuance transparency logging.
6. **Online Issuing CA ↔ Offline Root CA (`TB-6`):** Air-gapped administrative trust boundary; crossed only during controlled, audited root ceremonies.

---

## 5. Security Objectives and Operational Constraints

- **Confidentiality:** Protect patient diagnostic records in transit (modern TLS/mTLS) and restrict database/key access.
- **Integrity & Authenticity:** Guarantee that uploaded lab data originates from an authorized branch and that published PDF reports cannot be altered without detection.
- **Lifecycle Resilience:** Support timely revocation (CRL), automated expiry monitoring, and predictable renewal before outages occur.
- **Accountability & Compliance:** Maintain sanitized audit logs for rejected uploads and certificate issuances, and align with applicable Bangladeshi legal and ethical requirements (analyzed in CR14/CR15).
- **Post-Quantum Readiness:** Maintain a cryptographic inventory and migration roadmap toward NIST FIPS 203/204/205 algorithms (EX3).
