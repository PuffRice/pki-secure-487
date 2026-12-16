# S Build Log — Day 1

| Date | Owner | Action | Why |
|---|---|---|---|
| 2026-12-15 | S | Prepared repository ownership directories and lab foundation | CR1/CR16 |
| 2026-12-15 | S | Scaffolded a synthetic-only patient portal | CR5 |
| 2026-12-15 | S | Created A1 asset inventory and A2 stakeholder register | CR1/CR2 |
| 2026-12-15 | S | Generated local P-256 server and branch keys and CSRs | CR4/CR9 |
| 2026-12-15 | S | Drafted portal-misissuance and forged-report attack trees | CR3 |

## Integration requirements

1. R must sign the server CSR and branch CSR without receiving private keys.
2. A owns `report-signing/`; S may use only the documented signing interface and must not edit it.
3. After A merges the API/database work, S owns `upload-api/` and `database/`.
4. Public `.csr` and trust-chain files may be committed; private keys, passphrases, live
   CA databases and runtime databases must not.
5. All lab services use `.test` names and a host-only/internal network.
