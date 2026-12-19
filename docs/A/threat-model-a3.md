# Threat Model, Attack Trees, and Risk Register — Template A3 (D1-A06 / D3-A02 / CR3)

> **Owner:** Member A (integrating Member S's attack trees `AT-S-01` and `AT-S-02` from [docs/S/attack-trees.md](../S/attack-trees.md))  
> **Scope:** STRIDE analysis per trust boundary (`TB-1`–`TB-6` from [real-system-architecture-dfd.md](real-system-architecture-dfd.md)), attack trees, risk register, and MITRE ATT&CK mappings for Dhrubotara Diagnostics.

---

## 1. STRIDE Threat Analysis per Trust Boundary

| ID | Boundary | STRIDE | Threat Scenario | Affected Assets (A1) | MITRE ATT&CK | Primary Control | Test Case |
|---|---|---|---|---|---|---|---|
| **T-01** | TB-1 (User ↔ Portal) | **Spoofing** | Attacker presents a rogue or misissued server certificate for `portal.dhrubotara.test` to intercept patient downloads. | A-S-01, A-S-03, A-S-16 | T1557 (Adversary-in-the-Middle) | Internal CA chain verification, strict SAN/hostname check, `serverAuth` EKU, issuance transparency log (EX4). | TC02, TC03, TC28 |
| **T-02** | TB-1 (User ↔ Portal) | **Information Disclosure** | Attacker forces SSL/TLS downgrade to TLS 1.0/1.1 or weak cipher suites, or strips HTTPS to HTTP. | A-S-01, A-S-16 | T1557 / T1040 (Network Sniffing) | TLS 1.2 (AEAD-only) & TLS 1.3 enforcement, HTTP→HTTPS redirect, HSTS (`max-age=31536000`). | TC12–TC15 |
| **T-03** | TB-2 (Branch ↔ Upload API) | **Spoofing** | Unauthorized or compromised workstation uploads fabricated lab results claiming to be `branch-01`. | A-S-05, A-S-06, A-S-07 | T1078 (Valid Accounts / Device Identity) | mTLS `clientAuth` EKU enforcement, cert-to-branch DB mapping, reject client-supplied `branch_id` (`400`). | TC16–TC19, TC21 |
| **T-04** | TB-2 (Branch ↔ Upload API) | **Elevation of Privilege** | Revoked or decommissioned branch (`branch-99`) continues uploading after compromise or offboarding. | A-S-04, A-S-06, A-S-08 | T1078 | CRL enforcement on Upload API (`fail-closed`), `branches.status = 'active'` check (`403`), zero DB writes on rejection. | TC20, TC22 |
| **T-05** | TB-2 (Branch ↔ Upload API) | **Repudiation** | Rogue or misconfigured branch denies sending malformed/rejected upload attempts. | A-S-06, A-S-09 | T1070 (Indicator Removal) | Structured audit logging (`upload_audit_log` + security JSONL) with UTC timestamp, branch identity, HTTP status, and reason. | TC17–TC21 |
| **T-06** | TB-2 (Branch ↔ Upload API) | **Denial of Service** | CRL distribution outage or branch link failure disrupts legitimate clinical result uploads. | A-S-06, A-S-14 | T1498 / T1489 (Service Stop) | Documented fail-closed policy on expired CRL paired with branch-side local retry queue and expiry/CRL monitoring. | TC11, TC22 |
| **T-07** | TB-3 (Services ↔ DB) | **Tampering** | Duplicate report replay or malformed JSON overwrites an existing validated diagnostic report. | A-S-07, A-S-08 | T1565.001 (Stored Data Manipulation) | Primary-key uniqueness (`409 Conflict` on duplicate `report_id`), strict schema validation, parameterized SQL, atomic transactions. | TC16, `test_upload_api.py` |
| **T-08** | TB-4 (Generator ↔ Signer) | **Tampering** | Patient or third party alters lab values in a downloaded PDF report (or appends hidden incremental bytes) to falsify medical/employment clearance. | A-S-16 | T1565.001 (Stored Data Manipulation) | `RSA-3072` / `SHA-384` ISO 32000-1 `/adbe.pkcs7.detached` signature + full-document `/ByteRange` verification (`verify_report.py`). | TC23, TC24 |
| **T-09** | TB-4 (Generator ↔ Signer) | **Spoofing / Key Theft** | Attacker steals the document-signing private key (`A-S-15`) from repository or host and signs forged reports. | A-S-15, A-S-16 | T1552.004 (Private Keys) | Local-only key generation (`0600`), gitignored `*.key`, secret scanning, key isolation inside `sign_report.py`, rapid revocation + CRL check. | TC25, TC31 |
| **T-10** | TB-5 (Services ↔ Issuing CA) | **Elevation of Privilege** | Attacker uses social engineering / AI impersonation or operator misuse to obtain an unauthorized certificate or wrong EKU profile (e.g. branch cert used as server cert). | A-S-11, A-S-12 | T1656 (Impersonation) / T1649 (Steal or Forge Auth Certificates) | Out-of-band approval workflow (CR13), strict KU/EKU profile validation, append-only transparency log + out-of-policy alert (EX4). | TC04–TC06, TC26–TC28 |
| **T-11** | TB-5 (Issuing CA ↔ Transparency Log) | **Repudiation / Tampering** | Privileged insider alters or deletes an issuance log entry to hide rogue certificate issuance. | A-S-11, Transparency Log | T1070.002 / T1565.001 | Protected append-only log + hash chaining + documented limitation (requires external/offline checkpoint against privileged host root). | TC27–TC29 |
| **T-12** | TB-6 (Issuing CA ↔ Offline Root) | **Elevation of Privilege** | Compromise of the Offline Root CA key allows attacker to mint arbitrary trusted CAs or certificates. | A-S-13 | T1649 / T1552.004 | Air-gapped offline Root VM kept powered off, `ECDSA P-384`, `pathlen:0` on Issuing CA, lab-only trust store, post-semester key destruction. | TC01, TC02, TC31 |

---

## 2. Required Attack Trees (Integrated from Member S — CR3)

Member S drafted both required attack trees in [docs/S/attack-trees.md](../S/attack-trees.md); Member A reviewed and integrated them here alongside the third emerging-threat tree (`AT-A-03` in [ai-impersonation-cr13.md](ai-impersonation-cr13.md)).

### AT-S-01: Obtain a Certificate Trusted for `portal.dhrubotara.test`
```mermaid
flowchart TD
  Goal["Goal: Trusted server certificate for portal.dhrubotara.test"]
  Goal --> Path1["OR: Wrong or unauthorized issuance"]
  Goal --> Path2["OR: Client trust-store compromise"]
  Path1 --> P1A["Social-engineer / AI-impersonate approval"]
  Path1 --> P1B["Misuse Issuing CA operator access"]
  P1A --> C1["Mitigation: Pre-registered out-of-band verification (CR13 / TC04, TC26)"]
  P1B --> C2["Mitigation: Role separation + EX4 append-only log & policy alert (TC28)"]
  Path2 --> P2A["Install rogue root CA on client"]
  P2A --> C3["Mitigation: Lab-only trust store; managed endpoint inventory"]
```
- **STRIDE:** Spoofing, Tampering, Elevation of Privilege | **ATT&CK:** `T1656`, `T1649` | **Tests:** TC04, TC26, TC28.

### AT-S-02: Make a Forged Diagnostic Report Verify as Genuine
```mermaid
flowchart TD
  Goal["Goal: Forged PDF report passes verification"]
  Goal --> Path1["OR: Modify signed PDF bytes or append trailing objects"]
  Goal --> Path2["OR: Sign forged report with stolen signing key"]
  Goal --> Path3["OR: Trick nontechnical verifier into accepting unverified PDF"]
  Path1 --> C1["Mitigation: RSA-3072 CMS verification + full-file ByteRange check (TC23, TC24)"]
  Path2 --> C2["Mitigation: Local 0600 key isolation + CRL revocation check (TC25, TC31)"]
  Path3 --> C3["Mitigation: Plain-language verification guide + explicit valid/invalid/indeterminate UI (TC23, TC32)"]
```
- **STRIDE:** Tampering, Spoofing | **ATT&CK:** `T1565.001`, `T1552.004` | **Tests:** TC23–TC25, TC31, TC32.

---

## 3. Prioritized Risk Register

Scoring scale: **Likelihood** (1 Low – 5 High) × **Impact** (1 Low – 5 Critical) = **Inherent Risk (1–25)** → **Residual Risk** after controls.

| Risk ID | Linked Threat | Inherent (L×I) | Rating | Mitigating Controls | Residual Rating | Residual Risk & Owner |
|---|---|---:|---|---|---|---|
| **R-01** | T-08 / AT-S-02 (Forged/tampered PDF report) | 4 × 5 = 20 | Critical | RSA-3072 CMS signing, full-file ByteRange check, CRL check, user verification guide | Low (1×5=5) | Patient/doctor skips verification step; mitigated by one-page guide (A). |
| **R-02** | T-10 / AT-S-01 (Unauthorized/AI-impersonated issuance) | 3 × 5 = 15 | High | Out-of-band approval (CR13), profile enforcement, EX4 transparency alert | Low (1×5=5) | Collusion of dual approvers or offline root compromise (R + A). |
| **R-03** | T-03 / T-04 (Rogue or revoked branch upload) | 4 × 4 = 16 | High | mTLS `clientAuth`, fail-closed CRL, cert-to-branch DB mapping, reject body `branch_id` | Low (1×4=4) | Compromised branch active during ≤15 min CRL propagation window (S + R). |
| **R-04** | T-01 / T-02 (Portal MITM / TLS downgrade) | 3 × 4 = 12 | High | TLS 1.2 AEAD / TLS 1.3 only, HSTS, HTTP→HTTPS redirect, hybrid PQC readiness (EX3) | Low (1×4=4) | Harvest-now-decrypt-later if hybrid PQC unsupported by legacy client (S). |
| **R-05** | T-09 (Signing key theft / Git exposure) | 3 × 5 = 15 | High | Local keygen (`0600`), `.gitignore` `*.key`, secret scan (TC31), rapid revocation | Medium (2×4=8) | Host-level OS compromise (no physical HSM in lab); documented HSM migration (A + R). |
| **R-06** | T-06 (CRL / link outage blocks branch uploads) | 3 × 3 = 9 | Medium | Branch local retry queue, expiry monitoring (TC11), documented failure policy (TC22) | Low (2×2=4) | Delayed lab report upload during extended CRL outage (S + R). |
| **R-07** | T-11 (Issuance log tampering by privileged insider) | 2 × 4 = 8 | Medium | Append-only permissions, hash chaining, periodic external checkpoint | Low (1×4=4) | Local root could rewrite full chain without external witness (R). |
| **R-08** | T-07 (Duplicate/malformed upload corrupts DB) | 3 × 3 = 9 | Medium | Strict JSON validation, `409` duplicate rejection, atomic SQLite transactions | Low (1×3=3) | SQLite concurrency ceiling at high real-world scale; migrate to PostgreSQL in prod (S). |

> **ATT&CK Verification Note:** All MITRE ATT&CK Enterprise techniques cited above (`T1040`, `T1070`, `T1078`, `T1489`, `T1498`, `T1552.004`, `T1557`, `T1565.001`, `T1649`, `T1656`) correspond to standard Enterprise ATT&CK v15/v16 technique IDs.
