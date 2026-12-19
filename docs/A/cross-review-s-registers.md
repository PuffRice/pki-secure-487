# Cross-Review of Member S's Asset Inventory, Stakeholder Register & Attack Trees (D4-A04 / CR1–CR3)

> **Reviewer:** Member A (`D4-A04`)  
> **Reviewed Artifacts (Read-Only):**  
> - [docs/S/asset-inventory-a1.csv](../S/asset-inventory-a1.csv) (Template A1)  
> - [docs/S/stakeholder-register-a2.csv](../S/stakeholder-register-a2.csv) (Template A2)  
> - [docs/S/attack-trees.md](../S/attack-trees.md) (Draft Attack Trees `AT-S-01`, `AT-S-02`)  
> **Ownership Note:** Per repository boundaries, Member A did not edit `docs/S/`. Member S can apply these minor polish items during `D4-S01`.

---

## 1. Asset Inventory (`docs/S/asset-inventory-a1.csv` — Template A1)

**Overall Assessment:** **Meets & exceeds CR1 requirements** — 18 distinct assets (`A-S-01`–`A-S-18`, exceeding the 15-asset minimum), clear location, owner, CIA sensitivity, and protection controls.

### Findings & Suggested Refinements for S (`D4-S01`)
1. **Update `A-S-01` protection text:** Currently reads `"Hardened listener; synthetic data; HTTPS planned"`. Since Day 2/3 HTTPS + HSTS is now implemented in `portal/server.py`, update `"HTTPS planned"` to `"HTTPS TLS 1.2+/1.3 + HSTS enforced"`.
2. **Add EX4 Issuance Transparency Log & Approval Workflow records (optional completeness):** `A-S-11`–`A-S-14` cover the CA DB, CA keys, and CRL, while R's EX4 append-only transparency log and CR13 approval records are key integrity assets in `TB-5`. Adding `A-S-19` (Issuance transparency log) and `A-S-20` (Approval workflow records) would make A1 100% aligned with A3 (`T-10`, `T-11`).
3. **Upload API private key & certificate (`api.dhrubotara.test`):** `A-S-02`/`A-S-03` cover the portal key/cert and `A-S-04`/`A-S-05` cover `branch-01`, while `pki/requests/api-upload.csr` exists for the Upload API server cert. Confirm whether `A-S-02`/`A-S-03` cover both server endpoints or split `api-upload` into its own row.

---

## 2. Stakeholder Register (`docs/S/stakeholder-register-a2.csv` — Template A2)

**Overall Assessment:** **Meets & exceeds CR2 requirements** — 10 stakeholder groups (exceeding the 8-group minimum) and 10 explicit conflicts (exceeding the 3-conflict minimum), each mapped to a concrete design response.

### Findings & Suggested Refinements for S (`D4-S01`)
1. **Align `Branch staff` conflict wording with finalized fail-closed decision:** Row 6 says `"Documented retry queue and fail-closed/fail-open decision"`. Recommend updating to `"Documented retry queue with fail-closed revocation enforcement (DEC-04 / TC22)"` so A2 matches A3, A4, and CR15 consistently.
2. **Minor punctuation readability:** Adding commas or semicolons in multi-item `Needs` cells (e.g., `"Privacy; easy phone access; confidence in reports"`) will improve readability when imported into the final report table.

---

## 3. Attack Trees (`docs/S/attack-trees.md` — Template A3 Input)

**Overall Assessment:** **Strong and well-structured** — both required trees (`AT-S-01` portal certificate misissuance and `AT-S-02` forged report passing verification) are clear, map to STRIDE, assets, controls, and test cases (`TC04`, `TC23`–`TC26`, `TC28`, `TC32`), and include helpful `D3-S11` refinement notes.

### Integration & Alignment Notes
1. **Verified ATT&CK IDs:** Both `T1656` (Impersonation) and `T1565.001` (Stored Data Manipulation) were verified and incorporated into Member A's finalized [threat-model-a3.md](threat-model-a3.md), supplemented with `T1649` (Steal or Forge Authentication Certificates) and `T1552.004` (Private Keys).
2. **Portal Verifier Integration Confirmed:** S's `D3-S11` note references `report-signing/verifier.py`; Member A has implemented `report-signing/verifier.py` exposing `verify_report(report_id)` returning both `status` and `signature_status` (`valid` | `invalid` | `indeterminate`) so `portal/server.py` integrates cleanly with zero changes to S's code.
