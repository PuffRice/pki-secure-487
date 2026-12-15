# Lab Replica Architecture and Decisions

## Lab topology

```mermaid
flowchart LR
  subgraph LAB["Isolated lab network"]
    C[Simulated patient and doctor client]
    P[portal.dhrubotara.test<br/>S: Python portal]
    B[branch-01.dhrubotara.test<br/>S: branch test client]
    A[Head-office upload API<br/>A Day 1 handover]
    DB[(Synthetic database)]
    I[Online issuing CA<br/>R]
    R[(Offline root CA<br/>R, disconnected)]
  end
  C -->|HTTPS| P
  B -->|mTLS, later| A
  A --> DB
  I -->|issues TLS and client certificates| P
  I -->|issues TLS and client certificates| B
  R -->|signs issuing CA| I
```

## Trust boundaries

- Patient/device to portal: internet-equivalent transport and hostname trust.
- Branch PC to upload API: device identity, certificate trust and branch authorization.
- Head-office service to database: service-account and data-access boundary.
- Issuing CA to lab services: authorized certificate issuance boundary.
- Offline root to issuing CA: rare signing and trust-anchor boundary.

## Day 1 decisions

- Portal and API host names remain in `.test`.
- Server and branch keys use ECDSA P-256 in the lab.
- The root remains ECDSA P-384 and disconnected in R's implementation.
- Lab traffic uses Docker host-only/internal networking or VM host-only networking.
- Synthetic patient and report data only.
- The authoritative integration PC and exact validity periods are team-approved D1 decisions;
  these placeholders do not authorize production use.
