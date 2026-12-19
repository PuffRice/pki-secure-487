# Member S — Technical Walkthrough & Viva Preparation (D4-S07)

## 1. Live Demo / Walkthrough Sequence (5 Minutes)
1. **Show repository hygiene:** `git status -s` (no `.key`, `.pem`, or `.db` tracked).
2. **Run expiry monitor:** `python3 monitoring/expiry_monitor.py --dir tls/fixtures` (highlight `CRITICAL` 5-day cert and `EXPIRED` cert/CRL).
3. **Run PQC verification:** `python3 post-quantum/pqc_tls_assessment.py` (point to `Negotiated TLS1.3 group: X25519MLKEM768`).
4. **Run automated test suite:** `python3 -m unittest discover -s tests/S -v` (highlight `TC03`, `TC11`–`TC22`, `TC30`, `TC32`).

## 2. Anticipated Viva Questions & Answers

- **Q: Why did you choose fail-closed CRL checking instead of fail-open?**
  - *A:* In diagnostic reporting, accepting a revoked branch certificate risks forged lab results entering the database. Fail-closed blocks uploads if the CRL is expired/missing (`TC22`), while `expiry_monitor.py` warns 24h before `nextUpdate` (`TC11`) and branches can queue retries locally.
- **Q: How do you prevent a branch from spoofing another branch's ID in JSON?**
  - *A:* `upload-api/server.py` rejects any client-supplied branch field (`branch_id`, `branch`, `branch_cn`, etc.) with `400`, and in `--mtls` mode derives the branch exclusively from `self.connection.getpeercert()`.
- **Q: Why did `SSLContext.set_ecdh_curve("X25519MLKEM768")` fail in Python 3.15, and how did you still negotiate `X25519MLKEM768`?**
  - *A:* Python's `set_ecdh_curve()` maps names via classical EC NIDs (`OBJ_sn2nid`), which don't cover hybrid PQ KEM groups. By not calling `set_ecdh_curve()`, OpenSSL 4.0.3's default TLS 1.3 groups remain active and negotiate `X25519MLKEM768` (`TC30`).
- **Q: What happens when R's authoritative PKI and A's signing module are merged?**
  - *A:* Only CLI flags (`--cert`, `--key`, `--ca`, `--crl`) change to point to R's files, and `portal/server.py` automatically invokes `report-signing/verifier.py` via `verify_report_via_signing_interface()` without editing A's directory.
