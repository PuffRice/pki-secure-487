# S Implementation, Standards Mapping, and Validation Summary

**Owner:** Member S (Days 2–3: `D2-S01`–`D2-S10`, `D3-S01`–`D3-S11`)

## 1. Implemented Components

- **Shared TLS / mTLS / CRL / HSTS Module (`tls/tls_config.py`):**
  - Enforces TLS 1.2+ and TLS 1.3 (`minimum_version = TLSv1_2`, `maximum_version = TLSv1_3`, `OP_NO_COMPRESSION`, `OP_CIPHER_SERVER_PREFERENCE`).
  - Restricts TLS 1.2 to AEAD ECDHE suites (`HARDENED_TLS12_CIPHERS`), rejecting CBC, RC4, 3DES, and RSA key exchange.
  - Adds HSTS (`max-age=31536000; includeSubDomains`), `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, and `Cache-Control: no-store`.
  - Enforces mTLS (`ssl.CERT_REQUIRED`, `clientAuth` EKU, `ssl.VERIFY_CRL_CHECK_LEAF`) with **fail-closed** behavior when the CRL is missing or expired.
  - Logs all rejected TLS/mTLS handshakes to structured JSONL logs (`tls/logs/*.jsonl`) and `upload_audit_log`.
- **Patient Portal (`portal/server.py`):**
  - HTTPS listener (`--tls`) + HTTP→HTTPS `308` redirect listener (`--redirect-port`).
  - Integrates with `database/` (`GET /api/reports/<id>`, `POST /verify`) and Member A's `report-signing/verifier.py` interface without modifying `report-signing/`.
- **Branch Upload API (`upload-api/server.py`):**
  - Taken over from Member A after Day 1 handover (`D2-S01`).
  - Extracts verified branch CN/SAN from `self.connection.getpeercert()` in `--mtls` mode and maps it to `branches` (`active` required; `suspended`/`revoked`/`unknown` rejected with `403`, nothing stored).
- **Expiry & CRL Monitor (`monitoring/expiry_monitor.py`):**
  - Inspects X.509 `notAfter` (`WARNING` ≤ 30d, `CRITICAL` ≤ 7d, `EXPIRED` ≤ 0d) and CRL `nextUpdate` (`WARNING` ≤ 24h, `EXPIRED` ≤ 0h).
- **Post-Quantum Readiness (`post-quantum/pqc_tls_assessment.py`, `post-quantum/README.md`):**
  - Verified OpenSSL 4.0.3 + Python 3.15.0 support for `X25519MLKEM768` and `ML-KEM-768`.
  - Documented Python `SSLContext.set_ecdh_curve()` classical-only limitation and verified actual `X25519MLKEM768` negotiation in TLS 1.3 (`TLS_AES_256_GCM_SHA384`).
- **Local Dev PKI Fixtures (`tls/setup_local_fixtures.sh`):**
  - Generates isolated ECDSA P-384 Root/Issuing CA and ECDSA P-256 leaf certs/CRLs per Day 2 exit gate until R's authoritative PKI is merged. All private keys and PEMs are gitignored.

## 2. Standards Mapping (CR10 / Input to A5)

| Standard / Specification | Control / Requirement | S Implementation |
|---|---|---|
| **RFC 8446 (TLS 1.3) & NIST SP 800-52r2** | TLS 1.2 AEAD / TLS 1.3 only, no legacy protocols | `tls/tls_config.py` (`TLSv1_2`..`TLSv1_3`, `HARDENED_TLS12_CIPHERS`) |
| **RFC 6797 (HSTS)** | Strict HTTPS enforcement & redirect | `Strict-Transport-Security: max-age=31536000; includeSubDomains` + `308` redirect |
| **RFC 5280 (X.509 PKI & CRL)** | `clientAuth` EKU, chain validation, CRL checking | `ssl.CERT_REQUIRED` + `VERIFY_CRL_CHECK_LEAF` (fail-closed) |
| **NIST FIPS 203 (ML-KEM)** | Hybrid PQ key establishment readiness (EX3) | `X25519MLKEM768` negotiated in TLS 1.3 (`pqc_tls_assessment.py`) |
| **ISO/IEC 27001 (A.8.15 / A.8.24)** | Security event logging & cryptographic controls | Structured JSONL logs + `upload_audit_log` + key permissions `0700`/`0600` |

## 3. Validation Test Coverage (CR12)

All 13 tests in `tests/S/` and 9 tests in `tests/A/` pass after final edits:
- `TC03`: Hostname mismatch rejected
- `TC11`: Approaching expiry (`CRITICAL` 5d) and expired cert/CRL (`EXPIRED`) detected
- `TC12`: Valid HTTPS portal & HSTS verified
- `TC13`: Legacy TLS 1.0 / 1.1 rejected
- `TC14`: Weak cipher suites rejected
- `TC15`: HTTP→HTTPS `308` redirect verified
- `TC16`: Valid mTLS branch upload accepted and mapped to `branch-01`
- `TC17`–`TC21`: Missing, untrusted, expired, revoked, wrong-EKU, and suspended-branch requests rejected, logged, and not stored in DB
- `TC22`: Fail-closed rejection on expired or missing CRL
- `TC30`: Hybrid `X25519MLKEM768` TLS 1.3 group negotiation verified
- `TC32`: End-to-end mTLS upload → SQLite → HTTPS portal retrieval verified
