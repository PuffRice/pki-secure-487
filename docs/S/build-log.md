# S Build Log — Day 1

| Date | Owner | Action | Why |
|---|---|---|---|
| 2026-12-15 | S | Prepared repository ownership directories and lab foundation | CR1/CR16 |
| 2026-12-15 | S | Scaffolded a synthetic-only patient portal | CR5 |
| 2026-12-15 | S | Created A1 asset inventory and A2 stakeholder register | CR1/CR2 |
| 2026-12-15 | S | Generated local P-256 server and branch keys and CSRs | CR4/CR9 |
| 2026-12-15 | S | Drafted portal-misissuance and forged-report attack trees | CR3 |
| 2026-12-16 | S | Took ownership of `upload-api/` and `database/` after A handover; added `api-upload.csr` | CR6 |
| 2026-12-16 | S | Created `tls/setup_local_fixtures.sh` for documented local dev CA/CRL fixtures | CR4/CR7 |
| 2026-12-16 | S | Implemented `tls/tls_config.py` (TLS 1.2+/1.3, HSTS, redirect, mTLS, CRL, logging) | CR5/CR6/CR7 |
| 2026-12-16 | S | Updated `portal/server.py` and `upload-api/server.py` for HTTPS, mTLS, and DB/signing integration | CR5/CR6/CR8 |
| 2026-12-17 | S | Implemented `monitoring/expiry_monitor.py` and `post-quantum/pqc_tls_assessment.py` | CR7/EX3 |
| 2026-12-17 | S | Added `tests/S/test_secure_communication.py` covering TC03, TC11–TC22, TC30, TC32 | CR12/EX3 |
| 2026-12-17 | S | Completed lab DFD, standards mapping, A1/A2 refinements, and evidence hashes | CR1–3/CR10/CR16 |
| 2026-12-19 | S | Fixed test ResourceWarnings; ran full Day 4 regression and saved sanitized logs | CR12 |
| 2026-12-19 | S | Consolidated A7 test register, deployment guide, sanitized appendix, slides, viva notes, and A8/A9/Form B log | CR12/CR16/CR17/EX3 |

## Integration requirements

1. R must sign the server CSR and branch CSR without receiving private keys.
2. A owns `report-signing/`; S may use only the documented signing interface and must not edit it.
3. After A merges the API/database work, S owns `upload-api/` and `database/`.
4. Public `.csr` and trust-chain files may be committed; private keys, passphrases, live
   CA databases and runtime databases must not.
5. All lab services use `.test` names and a host-only/internal network.
