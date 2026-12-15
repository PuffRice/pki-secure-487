# Real-System Architecture and Data Flow Diagrams (D1-A03 / CR1)

> **Owner:** Member A (Day 1 — Task `D1-A03`)  
> **Scope:** Real-world target system architecture and Data Flow Diagrams (DFDs) for Dhrubotara Diagnostics (Report Section 2, CR1).  
> **Companion Document:** See [lab-architecture.md](../../docs/S/lab-architecture.md) for Member S's isolated lab replica architecture.  
> **Note:** All hostnames use `.test` and all data is synthetic per project rules.

---

## 1. Real-System Architecture Diagram

```mermaid
flowchart TB
    subgraph EXT["External Users (Public Internet)"]
        PAT["Patients & Referring Doctors<br/>(Web Browser + PDF Reader)"]
    end

    subgraph BRANCHES["Regional & Collection Branches"]
        B1["Branch Workstations<br/>branch-01..04.dhrubotara.test<br/>(ECDSA P-256 Client Key + Cert)"]
    end

    subgraph HO["Dhrubotara Head Office Network"]
        subgraph DMZ["Web / Edge Tier"]
            PORTAL["Patient & Doctor Portal<br/>portal.dhrubotara.test<br/>(HTTPS TLS 1.2+/1.3, HSTS,<br/>ECDSA P-256 Server Cert)"]
            API["Branch Upload API<br/>api.dhrubotara.test/v1/uploads<br/>(mTLS + CRL Check + Branch Authz)"]
        end

        subgraph APP["Core Application & Signing Tier"]
            GEN["PDF Report Generator"]
            SIGN["Isolated PDF Signing Service<br/>(RSA-3072 Document Signing Key)"]
            MON["Expiry & Security Monitoring<br/>(Cert Expiry Alerts + Audit Logs)"]
        end

        subgraph DATA["Data Tier"]
            DB[("Diagnostic Database<br/>(Patients, Reports, Audit Log)")]
            STORE[("Signed PDF Report Store")]
        end

        subgraph PKI_ON["Online PKI & Governance Tier"]
            ICA["Online Issuing CA<br/>(ECDSA P-384 / SHA-384)"]
            CRL["CRL Distribution Point<br/>(Signed Issuing CRL)"]
            APPR["Sensitive Request<br/>Approval Workflow (CR13)"]
            TLOG[("Append-Only Issuance<br/>Transparency Log (EX4)")]
        end
    end

    subgraph AIRGAP["Air-Gapped Offline Environment"]
        RCA[("Offline Root CA<br/>(ECDSA P-384 / SHA-384)<br/>Powered Off During Routine Ops")]
    end

    PAT <-->|"TB-1: HTTPS (TLS 1.2+/1.3 + HSTS)<br/>Download Signed PDF & Trust Chain"| PORTAL
    B1 -->|"TB-2: mTLS (ECDSA P-256 clientAuth)<br/>POST /v1/uploads JSON"| API
    API -->|"TB-3: Validated Write + Audit"| DB
    PORTAL -->|"TB-3: Read Published Reports"| STORE
    DB --> GEN
    GEN -->|"TB-4: Unsigned PDF"| SIGN
    SIGN -->|"Signed PDF"| STORE
    API -.->|"CRL Revocation Check"| CRL
    SIGN -.->|"Trust Chain / CRL Ref"| CRL
    MON -.->|"Check Cert Expiry & Logs"| PORTAL
    MON -.->|"Check Cert Expiry & Logs"| API
    APPR -->|"Approved CSR"| ICA
    ICA -->|"TB-5: Issue Server/Branch/Signing Certs"| PORTAL
    ICA -->|"TB-5: Issue Client Certs"| B1
    ICA -->|"TB-5: Issue Signing Cert"| SIGN
    ICA -->|"Publish Signed CRL"| CRL
    ICA -->|"Record Issuance + Policy Check"| TLOG
    RCA -.->|"TB-6: Rare Offline Signing Ceremony<br/>(Sign Issuing CA Cert)"| ICA
```

---

## 2. Data Flow Diagram — Level 0 (Context Diagram)

```mermaid
flowchart LR
    PAT["Patient / Physician<br/>(External Entity)"]
    BR["Regional Branch Workstation<br/>(External Entity)"]
    ADMIN["PKI & Security Operator<br/>(External Entity)"]

    SYS(("0.0<br/>Dhrubotara Secure<br/>Diagnostics & PKI System"))

    BR -->|"Lab Result JSON (over mTLS)"| SYS
    SYS -->|"Upload Receipt (201/4xx)"| BR

    PAT -->|"Report Request (over HTTPS)"| SYS
    SYS -->|"Digitally Signed PDF Report +<br/>Public Trust Chain & Guide"| PAT

    ADMIN -->|"Approved CSRs, Revocations,<br/>Policy Updates"| SYS
    SYS -->|"Audit Logs, Expiry Alerts,<br/>Transparency Alerts (EX4)"| ADMIN
```

---

## 3. Data Flow Diagram — Level 1 (Trust Boundaries & Processes)

```mermaid
flowchart TB
    %% External Entities
    E_PAT["E1: Patient / Doctor"]
    E_BR["E2: Branch Workstation"]
    E_OP["E3: CA / Security Operator"]

    %% Processes & Data Stores
    subgraph TB1["Trust Boundary TB-1: Public Internet → Web Edge"]
        P3(("P3: Serve Portal &<br/>Signed Reports<br/>(HTTPS / HSTS)"))
    end

    subgraph TB2["Trust Boundary TB-2: Branch Network → Upload Edge"]
        P1(("P1: Authenticate mTLS,<br/>Check CRL & Validate<br/>Branch Upload"))
    end

    subgraph TB3["Trust Boundary TB-3: Application → Data Tier"]
        D1[("D1: Diagnostic DB<br/>(Branches, Patients, Reports)")]
        D2[("D2: Upload Audit &<br/>Rejection Log")]
        D3[("D3: Signed PDF<br/>Report Store")]
    end

    subgraph TB4["Trust Boundary TB-4: Report Generation → Signing Isolation"]
        P2(("P2: Generate PDF &<br/>Apply RSA-3072<br/>Digital Signature"))
        K_SIGN[("D4: Isolated Signing Key<br/>(RSA-3072 Private Key)")]
    end

    subgraph TB5["Trust Boundary TB-5: PKI Issuance, Revocation & Transparency"]
        P4(("P4: Approve CSR, Issue Certs<br/>& Publish CRL"))
        D5[("D5: Issuing CA DB &<br/>Signed CRL")]
        D6[("D6: Append-Only Issuance<br/>Transparency Log (EX4)")]
    end

    subgraph TB6["Trust Boundary TB-6: Air-Gapped Root Ceremony"]
        P5(("P5: Offline Root CA<br/>Signing Ceremony"))
    end

    %% Flows
    E_BR -->|"F1: Lab Result JSON + Client Cert (mTLS)"| P1
    P1 -->|"F2: HTTP 201 Accepted / 4xx Rejected"| E_BR
    P1 -->|"F3: Lookup Branch Status & Store Valid Report"| D1
    P1 -->|"F4: Log Accepted/Rejected Attempt + Reason"| D2
    D5 -.->|"F5: Signed CRL for Client Revocation Check"| P1

    D1 -->|"F6: Validated Report JSON"| P2
    K_SIGN -.->|"F7: Internal Signing Operation (Key Never Exported)"| P2
    P2 -->|"F8: Digitally Signed PDF"| D3

    E_PAT -->|"F9: Report Retrieval Request (HTTPS)"| P3
    D3 -->|"F10: Signed PDF Report"| P3
    P3 -->|"F11: Signed PDF + Verification Guide"| E_PAT

    E_OP -->|"F12: Verified Approval / Revocation Command"| P4
    P4 -->|"F13: Signed Certs & Updated CRL"| D5
    P4 -->|"F14: Immutable Issuance Entry + Policy Check"| D6
    P5 -.->|"F15: Root-Signed Issuing CA Certificate"| P4
```

---

## 4. Trust Boundary Reference Table (Feeds STRIDE in `D1-A06`)

| Boundary ID | Boundary Crossing | Primary Assets at Risk | Primary Controls | Requirements |
|---|---|---|---|---|
| **TB-1** | External User ↔ Patient Portal | Patient reports, portal credentials/sessions, portal server key | Hardened HTTPS (TLS 1.2+/1.3), HSTS, HTTP→HTTPS redirect, `serverAuth` ECDSA P-256 cert | CR5, EX3 |
| **TB-2** | Branch Workstation ↔ Upload API | Lab result integrity, branch identity, upload availability | mTLS (`clientAuth`), CRL enforcement, cert-to-branch mapping, reject client-supplied branch ID, log rejections | CR6, CR7 |
| **TB-3** | Head-Office Services ↔ Database & Logs | Diagnostic DB, synthetic patient records, audit trail | Parameterized SQL, atomic transactions, no writes on rejected uploads, least-privilege DB access | CR6, CR12 |
| **TB-4** | Report Generator ↔ PDF Signing Service | RSA-3072 signing key, PDF report integrity/authenticity | Key isolation inside signing service, signed PDF verification (`valid`/`invalid`/`indeterminate`), revocation check | CR8, CR9 |
| **TB-5** | Services / Operators ↔ Online Issuing CA | Issuing CA key, certificate profiles, CRL, transparency log | Strict KU/EKU profiles, out-of-band approval for sensitive CSRs (CR13), append-only transparency log + policy alerts (EX4) | CR4, CR7, CR13, EX4 |
| **TB-6** | Online Issuing CA ↔ Offline Root CA | Root CA private key (ECDSA P-384), root trust anchor | Air-gapped/offline VM kept powered off, rare audited signing ceremonies, `pathlen:0` constraint on Issuing CA | CR4, CR9 |
