# Member S — Technical Presentation Slides (D4-S05 / CR17)

---

## Slide 1: Lab Replica & Trust Boundaries (CR1)
- **Isolated `.test` lab:** `portal.dhrubotara.test` (`:8443` HTTPS, `:8080` redirect), `api.dhrubotara.test` (`:8444` mTLS), `branch-01..04.dhrubotara.test`, SQLite synthetic DB.
- **Strict key hygiene:** Local ECDSA P-256 key generation (`0600`), public CSRs only in Git, no real PII/PHI.
- **Handover & ownership:** Took over `upload-api/` and `database/` from Member A on Day 2; integrated with `report-signing/` via read-only interface.

---

## Slide 2: Hardened Portal HTTPS & Downgrade Resistance (CR5)
- **TLS 1.2+ / TLS 1.3 only:** SSLv2/SSLv3/TLS 1.0/TLS 1.1 and compression disabled.
- **AEAD-only TLS 1.2 ciphers:** ECDHE + AES-GCM / ChaCha20-Poly1305 (no CBC, RC4, 3DES, or static RSA).
- **HSTS & Redirect:** `Strict-Transport-Security: max-age=31536000; includeSubDomains` + HTTP `308` redirect.
- **Verified:** `TC03` (hostname mismatch rejected), `TC12` (valid HTTPS+HSTS), `TC13` (legacy TLS rejected), `TC14` (weak cipher rejected), `TC15` (HTTP redirect).

---

## Slide 3: Branch mTLS, Identity Mapping & Fail-Closed CRL (CR6, CR7, CR11)
- **mTLS enforcement:** `ssl.CERT_REQUIRED`, `clientAuth` EKU, and `VERIFY_CRL_CHECK_LEAF`.
- **Identity mapping:** `CN`/`SAN` extracted from verified peer cert (`getpeercert()`) and checked against `branches.status == 'active'`; client-supplied branch fields rejected (`400`).
- **Fail-closed revocation trade-off:** Expired or missing CRL rejects connections rather than failing open; paired with `monitoring/expiry_monitor.py` advance warnings (`TC11`, `TC22`).
- **Zero-storage guarantee:** `TC17`–`TC21` verify 0 DB `reports` rows added on any rejection, with structured JSONL + `upload_audit_log` records.

---

## Slide 4: Post-Quantum Readiness — Hybrid `X25519MLKEM768` (EX3)
- **Environment:** Python 3.15.0 + OpenSSL 4.0.3 (`ML-KEM-768` & `X25519MLKEM768` built-in).
- **Key finding:** `SSLContext.set_ecdh_curve()` only accepts classical EC NIDs; leaving it unpinned preserves OpenSSL 4.0.3's hybrid TLS 1.3 group list.
- **Verified (`TC30`):** Live handshake negotiated `TLSv1.3`, `TLS_AES_256_GCM_SHA384`, `Negotiated TLS1.3 group: X25519MLKEM768`.
- **Scope:** Hybrid PQ key exchange active today; certificate signatures remain ECDSA P-256/P-384 until FIPS 204 migration.

---

## Slide 5: Consolidated Validation Summary (CR12)
- **13/13 S tests** (`tests/S/`) and **9/9 A API tests** (`tests/A/`) pass.
- **All 15 S-assigned test cases** (`TC03`, `TC11`–`TC22`, `TC30`, `TC32`) verified with SHA-256 hashed evidence in `evidence/S/evidence-register.csv`.
- **Remaining integration step:** Swap local dev fixtures (`tls/fixtures/`) with R's authoritative Issuing CA/CRL and re-verify `TC32` with A's `report-signing/verifier.py`.
