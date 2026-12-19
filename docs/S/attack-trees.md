# Draft Attack Trees — S

These drafts are intended for A's review. No concurrent editing after handover.

## AT-S-01: Obtain a certificate trusted for the portal

```mermaid
flowchart TD
  Goal[Trusted server certificate for portal.dhrubotara.test]
  Goal --> Path1[Wrong or unauthorized issuance]
  Goal --> Path2[Trust-store compromise]
  Path1 --> P1A[Social-engineer approval]
  Path1 --> P1B[Misuse issuing-CA operator access]
  P1A --> P1C[Unknown approval channel or urgent request]
  P1B --> P1D[Weak role separation]
  P1C --> C1[Block without pre-registered out-of-band verification]
  P1D --> C2[Separate roles; protected issuance workflow]
  Path2 --> P2A[Install rogue root]
  P2A --> C3[Lab-only trust store; inventory and no public trust]
```

**Affected assets:** issuing-CA key, approval process, lab trust anchors, portal private key.

**STRIDE classes:** spoofing and tampering.

**Likely ATT&CK mapping:** T1656 (Impersonation), verify against the local ATT&CK release at finalization.

**Risk:** High if an issuing key or approval workflow is compromised.

**Controls:** dual approval for sensitive issuance, profile validation, pre-registered verification,
protected issuance log and alerting.

**Test:** TC04, TC26 and TC28 from the project test register.

## AT-S-02: Make a forged report verify as genuine

```mermaid
flowchart TD
  Goal[Forged report passes verification]
  Goal --> Path1[Forge the signature]
  Goal --> Path2[Use a compromised signing key]
  Goal --> Path3[Convince verifier to accept invalid status]
  Path1 --> P1A[Modify signed report bytes]
  P1A --> C1[Cryptographic signature verification]
  P1A --> C2[Hash and signed metadata]
  Path2 --> P2A[Steal signing key]
  P2A --> C3[Local protected key; least privilege]
  P2A --> C4[Revoke and publish CRL]
  Path3 --> P3A[Display-only or untrusted instructions]
  P3A --> C5[Nontechnical verification guide]
  P3A --> C6[Chain and revocation checks]
```

**Affected assets:** report signing key, report data, portal and doctor verification process.

**STRIDE classes:** tampering and spoofing.

**Likely ATT&CK mapping:** T1565.001 (Stored Data Manipulation), verify against the local ATT&CK release.

**Risk:** High because false normal results can affect employment and medical decisions.

**Controls:** RSA-3072 or approved signing profile, tamper-evident verification, revocation, protected
distribution and explicit verification instructions.

**Test:** Genuine, modified and revoked-key report tests (TC23–TC25; portal integration verified in TC32).

## Refinement Notes (D3-S11)

- **AT-S-01:** Portal and Upload API enforce TLS 1.2+/1.3, `serverAuth`/`clientAuth` EKU separation, hostname verification (TC03), and fail-closed CRL checking (TC20, TC22).
- **AT-S-02:** Portal verification (`POST /verify`, `GET /api/reports/<id>`) integrates with `database/` and Member A's `report-signing/verifier.py` interface, returning `indeterminate` when signing module is absent rather than claiming `valid`.
