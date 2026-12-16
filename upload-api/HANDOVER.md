# Upload API & Database Handover (Day 1 → Day 2)

> **From:** Member A (Day 1 scaffold owner)  
> **To:** Member S (exclusive owner of `upload-api/` and `database/` from Day 2 onward)  
> **Contract Reference:** `contracts/README.md` (on `develop`) and `final-task-plan.md` (`D1-A04`, `D2-S01`–`D2-S07`)

---

## 1. Ownership Transfer

Per the Day 1 exit gate in `final-task-plan.md`:
- Member A has scaffolded `upload-api/` and `database/` and generated synthetic fixtures in `database/synthetic_data/`.
- Once this PR is merged into `develop`, **Member S takes exclusive ownership of `upload-api/` and `database/`**.
- Member A will **not** edit `upload-api/` or `database/` after handover.

---

## 2. Architecture & Dependencies

- **Runtime:** Python 3.12+ standard library only (`http.server`, `sqlite3`, `json`, `hashlib`, `unittest`). No external pip packages required; compatible with `python:3.15-slim` in `deployment/services/docker-compose.yml`.
- **Database:** SQLite (`database/dhrubotara_lab.db`, gitignored via `**/*.db`).
- **Schema:** [database/schema.sql](../database/schema.sql) defines 5 tables:
  - `branches` — Authorized branch registry (`branch_id`, `cert_cn`, `status`: `active` | `suspended` | `revoked`).
  - `patients` — Synthetic patient directory (`SYN-001` .. `SYN-015`).
  - `reports` — Uploaded diagnostic reports (`report_id`, `patient_id`, `branch_id`, `status`, `uploaded_at`, `raw_payload_sha256`).
  - `report_results` — Normalized test rows (`test_name`, `result_value`, `unit`, `reference_range`).
  - `upload_audit_log` — Records every accepted and rejected upload attempt with timestamp, branch identity, HTTP status, reason, and remote address (supports CR6 / TC17–TC21).

---

## 3. API Contract (`upload-api/server.py`)

| Method & Path | Purpose | Responses |
|---|---|---|
| `GET /health` | Liveness check | `200` `{"status":"ok","service":"upload-api","environment":"lab","data":"synthetic"}` |
| `POST /v1/uploads` | Branch lab result upload (`Content-Type: application/json`) | `201` `{"report_id":"...","status":"accepted"}`<br>`400` Invalid JSON, missing/non-string fields, empty `results`, or **client-supplied branch field**<br>`401` Missing authenticated branch identity<br>`403` Authenticated branch not registered or not `active`<br>`409` Duplicate `report_id` |
| `GET /v1/uploads/<report_id>` | Retrieve stored report JSON (matches input schema for A's PDF generator) | `200` Report JSON / `404` Not found |
| `GET /v1/uploads` | List stored reports (optional `?patient_id=` or `?branch_id=`) | `200` `{"reports":[...],"count":N}` |

### Request Payload (`POST /v1/uploads`)
```json
{
  "report_id": "REP-100",
  "patient_id": "SYN-001",
  "results": [
    {"test": "Hemoglobin", "value": "13.8", "unit": "g/dL"}
  ]
}
```
- Any client-supplied branch field (`branch_id`, `branch`, `branch_code`, `branch_cn`, `client_branch`, `source_branch`) is rejected with `400`.
- Every rejected upload is logged to `upload_audit_log` and **writes nothing** to `reports` or `report_results`.

---

## 4. Day 2 Integration Guide for Member S (mTLS & CRL)

### Option A — Reverse Proxy (Recommended for Nginx/HAProxy/Caddy)
1. Bind `upload-api/server.py` strictly to localhost / internal container network (`127.0.0.1:8081` or internal Docker service `upload-api:8081`).
2. Configure the TLS terminator (`https://api.dhrubotara.test/v1/uploads`) with:
   - TLS 1.2+/1.3, hardened suites, server certificate (`EKU: serverAuth`).
   - Client certificate verification (`verify_client on`) against R's Root + Issuing CA chain and CRL (`lifecycle/public/issuing.crl`).
   - EKU check (`clientAuth`).
3. Strip any incoming `X-Authenticated-Branch` header from the client and set it from the verified client certificate Common Name (e.g. `branch-01.dhrubotara.test`).
4. `get_branch_by_identity()` automatically matches **either** `branch_id` (`branch-01`) **or** `cert_cn` (`branch-01.dhrubotara.test`).
5. **Do not pass `--dev-branch`** in mTLS mode.

### Option B — Direct Python `ssl.SSLContext`
Wrap `server.socket` with `ssl.SSLContext` (`CERT_REQUIRED`, CA chain, `VERIFY_CRL_CHECK_LEAF`) and override `UploadAPIHandler.resolve_branch_identity()` to extract the CN/SAN from `self.connection.getpeercert()`.

### Pre-seeded Branch Identities for Testing
| `branch_id` | `cert_cn` | `status` | Intended Test Case |
|---|---|---|---|
| `branch-01` | `branch-01.dhrubotara.test` | `active` | Valid mTLS upload (TC16) |
| `branch-02` | `branch-02.dhrubotara.test` | `active` | Valid multi-branch attribution |
| `branch-03` | `branch-03.dhrubotara.test` | `active` | Valid multi-branch attribution |
| `branch-04` | `branch-04.dhrubotara.test` | `active` | Valid multi-branch attribution |
| `branch-99` | `branch-99.dhrubotara.test` | `suspended` | Authenticated but unauthorized (`403`) |

---

## 5. Quick Start & Resetting Synthetic Fixtures

```bash
# 1. Initialize or cleanly reset the SQLite DB with synthetic fixtures
python3 database/seed_synthetic.py --reset

# 2. Start the Upload API (Day 1 local HTTP listener)
python3 upload-api/server.py --host 127.0.0.1 --port 8081

# 3. Run automated unit & contract tests
python3 -m unittest discover -s tests/A -v
```

### Example Smoke Test (simulating proxy-injected branch header)
```bash
curl -i -X POST http://127.0.0.1:8081/v1/uploads \
  -H "Content-Type: application/json" \
  -H "X-Authenticated-Branch: branch-01.dhrubotara.test" \
  -d '{"report_id":"REP-900","patient_id":"SYN-001","results":[{"test":"Glucose Fasting","value":"5.1","unit":"mmol/L"}]}'
```
