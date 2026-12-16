# Joint Architecture and Security Decisions (D1-A01 / CR11)

> **Owner:** Member A (drafting & sign-off record for joint `D1-A01` meeting with R and S)  
> **AI Preference Note:** `D1-A01` is **Human-led**. This document compiles the baseline decisions from `final-task-plan.md`, `contracts/README.md`, and `docs/S/lab-architecture.md` together with recommended proposals for open parameters. **R, A, and S must review, adjust as needed, and record final approval before Day 2 integration.**

---

## 1. Decision Summary Matrix (Section 11 Gates)

| ID | Decision Area | Lead | Baseline / Proposed Decision | Status |
|---|---|---|---|---|
| **DEC-01** | Stack, authoritative integration PC, interfaces & lab isolation | All | Python 3.12+ stdlib services (`portal`, `upload-api`), SQLite DB, OpenSSL/Python PKI scripts, Docker `internal: true` / host-only VM lab network, `.test` domains, synthetic data only. **Authoritative integration PC:** `[TBD — confirm R/S/A machine]` | Proposed — confirm PC |
| **DEC-02** | Algorithms, validity periods, KU/EKU & issuance approval | R leads; All approve | Root CA: `ECDSA P-384` (SHA-384, 5–10 yr, offline); Issuing CA: `ECDSA P-384` (SHA-384, 2–3 yr, `pathlen:0`); TLS server: `ECDSA P-256` (90 days, `serverAuth`); Branch client: `ECDSA P-256` (90–180 days, `clientAuth`); PDF signer: `RSA-3072` (1 yr, `emailProtection`/`documentSigning`). Sensitive requests require out-of-band approval (CR13). | Baseline set — confirm exact lifetimes |
| **DEC-03** | Legacy device treatment & TLS policy | All | Enforce TLS 1.2 (AEAD-only: `AES-256-GCM` / `CHACHA20-POLY1305` with ECDHE/X25519) and TLS 1.3; reject SSLv3/TLS 1.0/1.1 and weak/CBC/RSA-key-exchange suites; enable HSTS (`max-age=31536000`) and HTTP→HTTPS redirect. Legacy branch PCs unable to support TLS 1.2+ + ECDSA P-256 are **not** granted downgrade exceptions; they must be upgraded or placed behind a managed local gateway. | Proposed — team approval needed |
| **DEC-04** | Revocation (CRL/OCSP), propagation window & failure mode | All | Primary mechanism: signed **CRL** published by R (`lifecycle/public/issuing.crl`). Proposed max propagation window: **≤ 15 minutes** in lab (and immediate refresh on emergency compromise). **Failure policy:** fail-closed for mTLS branch uploads when CRL is expired/unverifiable; documented grace/alert behavior for temporary branch-link loss (tested in TC22). | Proposed — confirm propagation & fail-closed |
| **DEC-05** | PDF signing identity, timestamping & verification | A leads; All approve | **Organization-level signing certificate** (e.g., `Dhrubotara Diagnostics Report Signing`, `RSA-3072`) for automated head-office signing; lab timestamping decision documented (local/untrusted TSA vs. signing-time + verification caveat, finalized in `D1-A07`). Verification returns `valid` / `invalid` / `indeterminate` with explicit reason. | Proposed — finalize in `D1-A07` |
| **DEC-06** | Key storage, backup, recovery, rotation & compromise response | R leads; All approve | Private keys generated locally on each host (`chmod 0700`), never committed to Git or transferred via chat. Offline Root CA kept disconnected/powered off. Encrypted offline backup for CA keys; immediate revocation + re-issuance + incident log on compromise. | Baseline set — R details in `D2-R09` |

---

## 2. Core Architectural Trade-Offs (Input to CR11 / Template A4)

### Trade-Off 1: Offline Root CA + Online Issuing CA vs. Single-Tier CA
- **Chosen:** Two-tier private PKI (Offline `ECDSA P-384` Root CA + Online `ECDSA P-384` Issuing CA).
- **Benefit:** Limits blast radius if the online issuing host is compromised; Root key remains air-gapped and untouched during daily operations.
- **Cost / Trade-off:** Higher operational complexity (root ceremonies, chain distribution, `pathlen:0` enforcement).
- **Residual Risk:** Physical/host compromise of the offline root VM or unauthorized backup access; mitigated by keeping root VM powered off and enforcing access controls (verified in TC01, TC02, TC31).

### Trade-Off 2: Strict TLS 1.2+/1.3 Policy vs. Legacy Device Compatibility
- **Chosen:** Strict modern TLS (TLS 1.2 AEAD + TLS 1.3, HSTS, no legacy fallback) with no protocol downgrade exceptions.
- **Benefit:** Eliminates downgrade, padding-oracle, and weak-cipher attacks against patient health records.
- **Cost / Trade-off:** Older branch workstations or outdated patient browsers cannot connect directly without software updates.
- **Residual Risk:** Operational friction at under-resourced clinics; mitigated by documented upgrade path or managed gateway (verified in TC12–TC15).

### Trade-Off 3: Fail-Closed Revocation Enforcement vs. Branch Upload Availability
- **Chosen:** Fail-closed on expired/invalid/unverifiable CRL for branch mTLS uploads, paired with local branch-side queuing/retry during transient link outages.
- **Benefit:** Prevents a compromised or revoked branch certificate from uploading forged lab results during a revocation-check outage.
- **Cost / Trade-off:** If the CRL distribution point is unavailable beyond `nextUpdate`, legitimate branch uploads are temporarily blocked until CRL service is restored.
- **Residual Risk:** Availability impact during CRL server outage; mitigated by expiry/CRL freshness monitoring and documented recovery procedure (verified in TC20, TC22).

### Trade-Off 4: Organizational PDF Signing (`RSA-3072`) vs. Per-Doctor Individual Signing
- **Chosen:** Organizational signing key (`RSA-3072`) isolated inside the head-office signing service (rather than issuing per-physician hardware tokens in the lab prototype).
- **Benefit:** Practical, consistent automated signing with broad PDF reader compatibility (RSA-3072) and centralized key protection; avoids distributing and managing hundreds of individual keys.
- **Cost / Trade-off:** Proves institutional authenticity (Dhrubotara Diagnostics) rather than individual clinician legal non-repudiation; requires strict internal access control over the signing service.
- **Residual Risk:** Compromise of the head-office signing key affects all reports signed by that key; mitigated by key isolation, revocation checking, and clear legal disclaimer in CR14 (verified in TC23–TC25).

---

## 3. Agreed Interface & Isolation Rules

1. **Network Isolation:** All lab services run on an isolated Docker internal network (`lab_internal`) or host-only VM network using `.test` hostnames (`portal.dhrubotara.test`, `api.dhrubotara.test`, `branch-01.dhrubotara.test`).
2. **Data Hygiene:** Strictly synthetic patient and diagnostic data only (`SYN-*`, `REP-*`). No real PII/PHI or real-world domain names.
3. **Key Hygiene:** Each member generates private keys locally; only public CSRs, public certificates, and CRLs are exchanged via Git PRs. Fresh keys are generated on the authoritative integration PC for final acceptance testing.
4. **Module Contracts:**
   - Upload API (`POST /v1/uploads`) rejects client-supplied branch fields and relies exclusively on the mTLS-authenticated branch identity (`contracts/README.md`).
   - PDF Signing Service consumes stored report JSON, keeps key access internal, and exposes `valid` / `invalid` / `indeterminate` verification outcomes.

---

## 4. Team Sign-Off Record (Complete During D1-A01 Meeting)

| Member | Role | Authoritative PC / Notes | Approval Status | Date |
|---|---|---|---|---|
| **R** | PKI, Lifecycle, EX4, Integration | `[Confirm CA/integration host]` | `[Pending / Approved]` | `2026-12-15` |
| **A** | Analysis, Day 1 API/DB, PDF Signing, Law/Ethics | `[Confirm signing host]` | `[Pending / Approved]` | `2026-12-15` |
| **S** | Lab Replica, Portal, TLS/mTLS, EX3 | `[Confirm services host]` | `[Pending / Approved]` | `2026-12-15` |
