# Day 1 architecture and decisions

R confirmed instructor approval for isolated lab testing and reported team agreement on 16 December 2026. This record resolves the open choices in A’s Day 1 proposal. It does not attest to individual signatures or deployed controls.

R’s separate integration PC is authoritative. Use host-only or internal networking, synthetic records and lab DNS. Python 3.12+ and SQLite implement the services. OpenSSL implements CA operations. The disconnected root VM exchanges public files only. The online issuing VM serves the isolated lab. No lab trust on the host OS.

```mermaid
flowchart LR
  Root[Offline root VM] -. public issuer certificate .-> Issuer[Issuing CA VM]
  Issuer -->|public certificates and signed CRL| Services[Head office services]
  Branch[Branch device] -->|mTLS POST /v1/uploads| API[Upload API]
  API -->|authorized reports| DB[(SQLite)]
  DB --> Signer[Organization signer]
  TSA[Lab timestamp service] --> Signer
  Signer -->|signed reports| Portal[Portal]
  Client[Simulated patient or doctor] -->|HTTPS| Portal
  Services --- API
  Services --- Portal
  Services --- Signer
```

## A4 design decision record

| ID | Decision | Alternatives | Criteria | Choice and justification | Residual risk | Test |
|---|---|---|---|---|---|---|
| D-01 | Integration | Independent machines or single lab | Repeatability and isolation | Use R’s separate PC with distinct VM roles and a common trust anchor so results can be reproduced | Host failure delays acceptance | TC01, TC32 |
| D-02 | CA and endpoint lifetimes | Longer validity or frequent renewal | Exposure and renewal workload | Use the [approved profiles](certificate-policy.md) and dual confirmation for sensitive actions to limit stale identity and impersonation | Missed renewal interrupts work | TC04–06, TC09, TC11 |
| D-03 | Legacy branch support | TLS 1.3 only or limited 1.2 | Compatibility and confidentiality | Prefer 1.3. Allow 1.2 only with ECDHE and AEAD for compatible legacy devices. Upgrade older devices. Redirect HTTP to HTTPS and set portal HSTS | Added TLS 1.2 test burden and upgrade downtime | TC12–15 |
| D-04 | Revocation during link loss | OCSP, cached CRL or fail open | Bound stale trust and retain availability | Publish signed CRLs. Enforce revocation within 15 minutes including cache refresh. Block uploads on missing, invalid or stale lists. A cached list must be current and at most 15 minutes old | New revocations can take 15 minutes. Longer outages stop uploads | TC10, TC20, TC22 |
| D-05 | PDF attribution and timing | Per-doctor or organization key, local time or TSA | Staffing and verifiability | Central organizational signer with lab TSA. Check signature, timestamp, chain and revocation. Release only valid reports | No personal attribution. Lab time depends on TSA operation. IT operates a separate lab TSA | TC23–25 |
| D-06 | Recovery | Regeneration only or encrypted offline CA backup | Recovery time and key exposure | Generate keys locally and rotate with new keys. Protect CA backups offline to recover registry and signing state | Backup theft or stale restoration | TC09, TC31 |
