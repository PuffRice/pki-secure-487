# Member S — Resources, Reflection, and AI-Use Log (A8 / A9 / Form B Input)

## 1. Resource Register Input (A8)
- **Compute / OS:** Local Linux workstation (`x86_64`), Python 3.15.0 (stdlib only), OpenSSL 4.0.3 (`29 Sep 2026`).
- **Network / Isolation:** Loopback `127.0.0.1` + `.test` SNI hostnames; `lab_internal` (`internal: true`) Docker Compose topology.
- **Data:** Strictly synthetic fixtures (`SYN-001`..`SYN-015`, `REP-*`) and local dev CA fixtures (`tls/fixtures/`).

## 2. Reflection & Learning Log (A9)
- **What worked well:** Using OpenSSL 4.0.3 + Python 3.15 stdlib enabled real `X25519MLKEM768` hybrid TLS 1.3 negotiation, `VERIFY_CRL_CHECK_LEAF` enforcement, and zero external dependencies.
- **Key technical lesson:** `ssl.SSLContext.load_verify_locations(cadata=...)` does not load CRLs for `VERIFY_CRL_CHECK_LEAF`; a PEM file path (`cafile=`) containing CA + CRL is required, and `set_ecdh_curve()` must not be pinned to a classical curve if hybrid PQ groups are desired.
- **Limitation & next step:** Tests currently run against local dev CA fixtures (`tls/setup_local_fixtures.sh`) and a read-only `report-signing/` adapter; final acceptance requires re-running `TC16`, `TC20`, and `TC32` against R's authoritative PKI and A's merged `report-signing/verifier.py`.

## 3. AI-Use Declaration Input (Form B)
- **AI-assisted / preferred tasks:** Scaffolding `tls/tls_config.py`, `monitoring/expiry_monitor.py`, `post-quantum/pqc_tls_assessment.py`, `tests/S/test_secure_communication.py`, and documentation formatting.
- **Human-led verification:** Executed all unit/integration tests (`tests/S`, `tests/A`), `openssl s_client` downgrade/PQC probes, `expiry_monitor.py`, and verified zero private keys or `.db` files in `git status`.
- **Key hygiene:** No private keys, passphrases, or real PII/PHI were ever shared with AI or committed to Git.

*(Note: Confidential Form C peer assessment is completed outside shared Git files.)*
