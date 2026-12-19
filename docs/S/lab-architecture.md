# Lab Replica Architecture and Data Flow Diagram (DFD)

## 1. Lab Topology (CR1 / D3-S10)

```mermaid
flowchart LR
  subgraph LAB["Isolated lab network (lab_internal / .test only)"]
    C["Simulated patient & doctor client"]
    P["portal.dhrubotara.test<br/>S: HTTPS :8443 + HTTP->HTTPS :8080<br/>(TLS 1.2+/1.3, HSTS, X25519MLKEM768)"]
    B["branch-01..04.dhrubotara.test<br/>S: Branch mTLS client"]
    A["api.dhrubotara.test<br/>S: Upload API :8444<br/>(mTLS + CRL + branch mapping)"]
    DB[("SQLite synthetic DB<br/>database/dhrubotara_lab.db")]
    LOG[("Security & audit logs<br/>tls/logs/*.jsonl + upload_audit_log")]
    MON["monitoring/expiry_monitor.py<br/>Cert & CRL advance warnings"]
    SIG["report-signing/verifier.py<br/>A: PDF signing/verification interface"]
    I["Online issuing CA + CRL<br/>R (local dev fixtures in tls/fixtures/)"]
    R[("Offline root CA<br/>R, disconnected")]
  end
  C -->|"1. HTTP :8080 -> 308 redirect"| P
  C -->|"2. HTTPS :8443 + HSTS"| P
  B -->|"3. mTLS :8444 (clientAuth + CRL)"| A
  A -->|"4. Store validated reports & audit events"| DB
  A -->|"5. Log TLS/mTLS & auth rejections"| LOG
  P -->|"6. Query report status"| DB
  P -->|"7. Verify signature via interface"| SIG
  MON -->|"8. Inspect notAfter & CRL nextUpdate"| I
  I -->|"Issues serverAuth & clientAuth certs + CRL"| P
  I -->|"Issues serverAuth & clientAuth certs + CRL"| A
  I -->|"Issues clientAuth certs"| B
  R -->|"Signs issuing CA"| I
```

## 2. Lab Data Flow Diagram (Level-1 DFD)

```mermaid
flowchart TB
  E1(["External Entity: Patient / Doctor"])
  E2(["External Entity: Branch Workstation"])
  E3(["External Entity: Issuing CA / CRL (R)"])

  P1(("1.0<br/>HTTP Redirect &<br/>HTTPS Portal"))
  P2(("2.0<br/>mTLS Terminator &<br/>CRL Validator"))
  P3(("3.0<br/>Upload API &<br/>Branch Mapper"))
  P4(("4.0<br/>Report Verification<br/>Adapter"))
  P5(("5.0<br/>Expiry & CRL<br/>Monitor"))

  D1[("D1: Synthetic DB<br/>branches, patients, reports")]
  D2[("D2: Security & Audit Logs")]
  D3[("D3: Trust Store & CRL")]

  E1 -->|"report_id query (HTTPS)"| P1
  E2 -->|"JSON lab payload + client cert (mTLS)"| P2
  E3 -->|"CA chain + signed CRL"| D3
  D3 -->|"CA + CRL (fail-closed)"| P2
  P2 -->|"Verified CN/SAN"| P3
  P2 -->|"Rejected handshake reason"| D2
  P3 -->|"Authorized report rows"| D1
  P3 -->|"Accepted/rejected audit"| D2
  P1 -->|"Verify request"| P4
  D1 -->|"Report metadata"| P4
  D3 -->|"Certs & CRLs"| P5
```

## 3. Trust Boundaries

1. **Patient/doctor client to portal (`portal.dhrubotara.test:8443`):** Transport confidentiality, server authentication, HSTS (`max-age=31536000; includeSubDomains`), and HTTP→HTTPS redirect (`:8080`).
2. **Branch PC to upload API (`api.dhrubotara.test:8444`):** Mutual TLS (`clientAuth` EKU required), Issuing CA chain validation, CRL revocation enforcement (fail-closed), and CN/SAN-to-`branches` identity mapping.
3. **Upload API / Portal to SQLite database:** Parameterized queries, strict rejection of client-supplied branch fields (`400`), no DB writes on rejected uploads, and full audit logging.
4. **Portal to `report-signing/`:** Interface-only integration (`verify_report_via_signing_interface`), preserving Member A's exclusive ownership of `report-signing/`.
5. **Issuing CA / Offline Root CA:** Air-gapped Root CA (`ECDSA P-384`), online Issuing CA (`pathlen:0`); local dev fixtures in `tls/fixtures/` used until R's authoritative PKI is merged.
