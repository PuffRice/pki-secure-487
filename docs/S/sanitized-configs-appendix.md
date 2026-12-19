# Appendix: Sanitized TLS, Upload API, and PQC Configurations (D4-S06)

All configurations below are sanitized (no private keys, passphrases, tokens, or live CA databases).

## 1. TLS / mTLS / HSTS Policy (`tls/tls_config.py`)

- **Protocol Range:** `TLSv1_2` to `TLSv1_3` (SSLv2, SSLv3, TLS 1.0, TLS 1.1, and TLS compression disabled).
- **TLS 1.2 Cipher Suites (AEAD + ECDHE only):**
  - `ECDHE-ECDSA-AES256-GCM-SHA384`
  - `ECDHE-ECDSA-CHACHA20-POLY1305`
  - `ECDHE-ECDSA-AES128-GCM-SHA256`
  - `ECDHE-RSA-AES256-GCM-SHA384`
  - `ECDHE-RSA-CHACHA20-POLY1305`
  - `ECDHE-RSA-AES128-GCM-SHA256`
- **Security Headers:**
  - `Strict-Transport-Security: max-age=31536000; includeSubDomains`
  - `X-Content-Type-Options: nosniff`
  - `X-Frame-Options: DENY`
  - `Cache-Control: no-store`
- **HTTP→HTTPS Redirect:** `308 Permanent Redirect` to `https://portal.dhrubotara.test:<port><path>`.
- **mTLS & CRL Enforcement:**
  - `ssl.CERT_REQUIRED` against Issuing CA + Root CA chain (`ca-chain.pem`).
  - `clientAuth` EKU enforced by `ssl.PROTOCOL_TLS_SERVER`.
  - `ssl.VERIFY_CRL_CHECK_LEAF` enabled; missing or expired CRL fails closed.

## 2. Upload API Identity & Authorization (`upload-api/server.py`)

- Extracts verified client `commonName` (fallback `DNS` SAN) directly from `ssl.SSLSocket.getpeercert()`.
- Maps identity against `branches` (`branch_id` or `cert_cn`); requires `status == 'active'`.
- Rejects any client-supplied branch field (`branch_id`, `branch`, `branch_code`, `branch_cn`, `client_branch`, `source_branch`) with `400`.
- Logs all TLS/mTLS handshake rejections (`495`) and HTTP rejections (`400`/`401`/`403`/`409`) to `tls/logs/upload-api-security.jsonl` and `upload_audit_log` with zero writes to `reports`.

## 3. Hybrid Post-Quantum TLS 1.3 (`post-quantum/pqc_tls_assessment.py`)

- **Runtime:** Python 3.15.0 + OpenSSL 4.0.3.
- **Configuration:** `SSLContext.set_ecdh_curve()` is intentionally not pinned to a classical curve so OpenSSL 4.0.3's default TLS 1.3 group list (`X25519MLKEM768` first, classical `X25519`/`P-256` fallback) remains active.
- **Observed Negotiation:** `Protocol version: TLSv1.3`, `Ciphersuite: TLS_AES_256_GCM_SHA384`, `Negotiated TLS1.3 group: X25519MLKEM768`.

## 4. Service Topology (`deployment/services/docker-compose.yml`)

- `portal` (`portal.dhrubotara.test`): ports `8080` (redirect) and `8443` (HTTPS).
- `upload-api` (`api.dhrubotara.test`): port `8444` (mTLS + CRL).
- Network: `lab_internal` (`internal: true`).
