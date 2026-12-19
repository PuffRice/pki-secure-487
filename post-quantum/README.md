# Post-Quantum Cryptography (EX3) — TLS Library Assessment & Hybrid Configuration

**Owner:** Member S (Technical EX3: D2-S09, D3-S08, D3-S09 / TC30)  
**Environment:** Python 3.15.0 linked against OpenSSL 4.0.3 (`29 Sep 2026`)

## 1. Compatibility Assessment (D2-S09)

| Component | Version / Status | Hybrid `X25519MLKEM768` Support | Notes |
|---|---|---|---|
| OpenSSL CLI & `libssl` | `OpenSSL 4.0.3` | Supported | `ML-KEM-512/768/1024`, `X25519MLKEM768`, `SecP256r1MLKEM768`, `SecP384r1MLKEM1024` built into `default` provider |
| Python `ssl.SSLContext` | `Python 3.15.0` | Supported via TLS 1.3 defaults | `SSLContext.set_ecdh_curve("X25519MLKEM768")` raises `ValueError` because `set_ecdh_curve` only accepts classical EC NIDs; leaving `set_ecdh_curve()` unset preserves OpenSSL 4.0.3's default TLS 1.3 group list including `X25519MLKEM768` |
| Nginx / HAProxy / Docker | Not installed on host | N/A in local Python lab | TLS/mTLS is terminated directly in Python `HardenedTLSHTTPServer` (`tls/tls_config.py`) |

## 2. Hybrid TLS Configuration (D3-S08)

In `tls/tls_config.py` (`build_server_ssl_context`):
- `minimum_version = ssl.TLSVersion.TLSv1_2`, `maximum_version = ssl.TLSVersion.TLSv1_3`
- Legacy protocols (`SSLv2`, `SSLv3`, `TLSv1.0`, `TLSv1.1`) and compression disabled
- TLS 1.2 restricted to AEAD ECDHE suites (`HARDENED_TLS12_CIPHERS`)
- `set_ecdh_curve()` is intentionally **not** pinned to a single classical curve so OpenSSL 4.0.3 advertises and negotiates `X25519MLKEM768` for TLS 1.3 clients that support it, while falling back cleanly to `X25519` / `P-256` for classical TLS 1.3/1.2 clients.

## 3. Verification (D3-S09 / TC30)

Run:
```bash
python3 post-quantum/pqc_tls_assessment.py
```
Observed negotiated parameters against `portal.dhrubotara.test` (`server-portal.pem`):
- Protocol version: `TLSv1.3`
- Ciphersuite: `TLS_AES_256_GCM_SHA384`
- Negotiated TLS 1.3 group: `X25519MLKEM768`

## 4. Limitation & Scope Note

- **Key establishment** uses hybrid `X25519MLKEM768` today.
- **Certificate signatures** remain classical `ECDSA P-256` / `ECDSA P-384` in the lab PKI; migration to `ML-DSA-44` / `ML-DSA-65` / `ML-DSA-87` (FIPS 204) is covered in Member A's cryptographic inventory and migration plan.
