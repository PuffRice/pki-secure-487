# CSE487 — Final Project Task Plan

**Project:** Dhrubotara Diagnostics — PKI and Secure Communication  
**Team:** R, A, S  
**Scope:** CR1–CR18, EX3 (post-quantum readiness), EX4 (issuance transparency).  
**Excluded:** Recording and editing the video demonstration; testing, evidence and presentation preparation remain included.

## 1. Availability and working rules

| Day | R | A | S | Person-hours |
|---|---:|---:|---:|---:|
| Day 1 (half day) | 4h | 4h | 4h | 12 |
| Day 2 | 8h | 4h AM only | 8h | 20 |
| Day 3 | 8h | 4h PM only | 8h | 20 |
| Day 4 (half day) | 4h | 4h | 4h | 12 |
| Total | 24h | 16h | 24h | 64 |

AI preference: **Preferred** = scaffolding, scripts, formatting; **Assisted** = suggestions/drafts subject to member verification; **Human-led** = team decisions, actual test execution and verification. All AI use must be declared in Form B; never disclose secrets or private keys to AI. Each member must understand, justify and modify their work.

## 2. Architecture baseline

| Component | Selected classical algorithm | Post-quantum migration candidate |
|---|---|---|
| Offline Root CA | ECDSA P-384 | ML-DSA-87 or SLH-DSA |
| Online Issuing CA | ECDSA P-384 | ML-DSA-65 |
| TLS server | ECDSA P-256 | ML-DSA-44 |
| Branch client | ECDSA P-256 | ML-DSA-44 |
| PDF signing | RSA-3072 | ML-DSA, subject to reader support |
| TLS key establishment | X25519 (proposed) | Hybrid X25519 + ML-KEM-768 |
| Symmetric encryption | AES-256-GCM (proposed) | AES-256-GCM |
| Hashing | SHA-384 (CA signatures; other uses per policy) | SHA-384 |

Use an isolated lab network, synthetic data and `.test` names. Separate offline root VM, online issuing CA, head-office portal/API, branch client and simulated patient/doctor client. Root signs issuing CA; issuing CA signs server, branch and document certificates. Branch uploads use mTLS; portal uses HTTPS; PDF reports are digitally signed. Supporting services: CRL, renewal, expiry monitoring, approval workflow and issuance transparency. EX3 requires inventory, hybrid negotiation evidence where supported (or evidenced limitation), and signature migration plan, not a complete PQC CA.

## 3. Day 1 — Foundation and parallel development

### R — PKI foundation (240 min)

| ID | Task | Deliverable | Requirement | Min | AI preference |
|---|---|---|---|---:|---|
| D1-R01 | Joint architecture and security decisions | Approved decisions and architecture | CR1,4,11 | 45 | Human-led |
| D1-R02 | Initialize repository, ownership, branches and contracts | Shared repository and integration instructions | CR16 | 30 | Preferred |
| D1-R03 | Define certificate profiles | Certificate policy draft | CR4 | 30 | Assisted |
| D1-R04 | Configure offline root CA | Working ECDSA P-384 root | CR4 | 45 | Preferred |
| D1-R05 | Configure issuing CA | Root-signed ECDSA P-384 issuing CA | CR4 | 45 | Preferred |
| D1-R06 | Validate chain and publish public trust chain and CSR instructions | Validation evidence and public files | CR4 | 30 | Assisted |
| D1-R07 | Record decisions and evidence | Build log | CR16 | 15 | Assisted |

### A — Analysis and API scaffolding (240 min)

| ID | Task | Deliverable | Requirement | Min | AI preference |
|---|---|---|---|---:|---|
| D1-A01 | Joint architecture and security decisions | Approved design | CR11 | 45 | Human-led |
| D1-A02 | Describe organization and system | System description | CR1 | 15 | Preferred |
| D1-A03 | Draw real-system architecture and DFD | Diagrams | CR1 | 30 | Assisted |
| D1-A04 | Scaffold branch upload API and database | Working endpoint, schema, handover instructions | CR6 | 60 | Preferred |
| D1-A05 | Generate synthetic patient and laboratory records | Sample dataset | CR1 | 15 | Preferred |
| D1-A06 | Draft STRIDE threat model and risk register | Initial threat analysis | CR3 | 45 | Assisted |
| D1-A07 | Decide PDF signing identity and interface | Signing design | CR8,11 | 30 | Human-led |

### S — Lab, portal and analysis (240 min)

| ID | Task | Deliverable | Requirement | Min | AI preference |
|---|---|---|---|---:|---|
| D1-S01 | Joint architecture and security decisions | Approved design | CR11 | 45 | Human-led |
| D1-S02 | Configure isolated service and client environments | Lab replica foundation | CR1 | 45 | Preferred |
| D1-S03 | Scaffold minimal patient portal | Functional portal | CR5 | 30 | Preferred |
| D1-S04 | Prepare asset inventory | At least 15 assets | CR1 | 30 | Assisted |
| D1-S05 | Prepare stakeholder register | At least 8 groups and 3 conflicts | CR2 | 30 | Assisted |
| D1-S06 | Generate server and branch keys locally and create CSRs | Public certificate requests | CR4,9 | 30 | Preferred |
| D1-S07 | Record build steps and integration requirements | Build documentation | CR16 | 15 | Assisted |
| D1-S08 | Draft two required attack trees | Portal misissuance and forged report trees | CR3 | 15 | Assisted |

**Exit gate:** CA chain working, API/DB and portal scaffolded, analysis drafted. A merges API/database work and hands exclusive ownership to S at end of day. A does not edit these directories after handover. S hands attack-tree drafts to A for review without concurrent editing.

## 4. Day 2 — Core security implementation

A is unavailable after midday until Day 3 midday.

### R — Lifecycle and governance (480 min)

| ID | Task | Deliverable | Requirement | Min | AI preference |
|---|---|---|---|---:|---|
| D2-R01 | Issue server, branch and signing certificates as CSRs arrive | Signed certificates | CR4 | 45 | Preferred |
| D2-R02 | Implement issuance and registry scripts | Inventory and workflow | CR4,7 | 60 | Preferred |
| D2-R03 | Implement revocation and CRL generation | Signed CRL | CR7 | 60 | Preferred |
| D2-R04 | Publish CRL and document distribution | Accessible revocation data | CR7 | 45 | Preferred |
| D2-R05 | Implement renewal procedure | Renewal scripts and procedure | CR7 | 45 | Preferred |
| D2-R06 | Implement sensitive request approval workflow | Verified approvals and rejections | CR13 | 60 | Assisted |
| D2-R07 | Implement protected append-only issuance log and hash chaining | Transparency log | EX4 | 60 | Preferred |
| D2-R08 | Detect out-of-policy issuance | Validator and alert | EX4 | 45 | Preferred |
| D2-R09 | Prepare key-management table and compromise playbook | Key procedures | CR9 | 45 | Assisted |
| D2-R10 | Update build and integration notes | Reproducible instructions | CR16 | 15 | Assisted |

### A — PDF signing, AM only (240 min)

| ID | Task | Deliverable | Requirement | Min | AI preference |
|---|---|---|---|---:|---|
| D2-A01 | Generate RSA-3072 signing key and CSR locally; send CSR to R immediately | Signing CSR | CR8,9 | 15 | Preferred |
| D2-A02 | Implement synthetic PDF report generation | Sample reports | CR8 | 30 | Preferred |
| D2-A03 | Implement PDF signing | Signing script/service | CR8 | 60 | Preferred |
| D2-A04 | Implement verification and tampering detection | Verification functionality | CR8 | 45 | Preferred |
| D2-A05 | Integrate trust chain and initial revocation checking | Signing/verification chain | CR8 | 30 | Assisted |
| D2-A06 | Run preliminary genuine and tampered PDF tests | Initial evidence | CR12 | 30 | Human-led |
| D2-A07 | Merge signing module and document interface, dependencies and unresolved work | Handover | CR16 | 30 | Assisted |

### S — Secure communication (480 min)

| ID | Task | Deliverable | Requirement | Min | AI preference |
|---|---|---|---|---:|---|
| D2-S01 | Complete API and database integration after A handover | Synthetic upload flow | CR6 | 45 | Preferred |
| D2-S02 | Configure HTTPS for portal and API | TLS services | CR5 | 60 | Preferred |
| D2-S03 | Restrict TLS, configure HSTS and HTTP redirect | Hardened TLS | CR5 | 45 | Preferred |
| D2-S04 | Configure mTLS | Branch authentication | CR6 | 90 | Preferred |
| D2-S05 | Map certificate identity to authorized branch | Device identity mapping | CR6 | 45 | Preferred |
| D2-S06 | Enforce CRL checking | Revoked certificate rejection | CR7 | 45 | Assisted |
| D2-S07 | Log rejected connections with reasons | Security logs | CR6,12 | 45 | Preferred |
| D2-S08 | Implement expiry monitoring | Advance warning | CR7 | 45 | Preferred |
| D2-S09 | Assess TLS library hybrid PQC support | Compatibility assessment | EX3 | 30 | Assisted |
| D2-S10 | Test initial TLS/mTLS and record configuration | Preliminary evidence | CR12 | 30 | Human-led |

**Exit gate:** Core security modules implemented; signing module merged before A leaves. If signing certificate or CRL is delayed, use documented local fixtures for development and repeat tests with authoritative lab PKI later. Do not transfer private keys.

## 5. Day 3 — Integration, tests and extensions

### R — PKI testing and EX4 (480 min)

| ID | Task | Deliverable | Requirement | Min | AI preference |
|---|---|---|---|---:|---|
| D3-R01 | Integrate PKI, lifecycle and transparency | Integrated CA services | CR4–9 | 60 | Preferred |
| D3-R02 | Test trusted and untrusted chains | Chain evidence | CR4,12 | 45 | Human-led |
| D3-R03 | Test unauthorized issuance and wrong profiles | Misissuance evidence | CR3,4 | 45 | Human-led |
| D3-R04 | Test renewal, revocation and CRL updates | Lifecycle evidence | CR7 | 60 | Human-led |
| D3-R05 | Test unverified urgent impersonation request | Rejection/alert evidence | CR13 | 30 | Human-led |
| D3-R06 | Test compliant and deliberately out-of-policy lab issuance | EX4 alert evidence | EX4 | 45 | Human-led |
| D3-R07 | Test log integrity and limitations | Tamper evidence | EX4 | 30 | Human-led |
| D3-R08 | Inspect permissions, backups and repository secrets | Key protection evidence | CR9 | 30 | Assisted |
| D3-R09 | Finalize certificate policy and PKI standards | Policy and standards contribution | CR4,10 | 45 | Assisted |
| D3-R10 | Document architecture, trade-offs and implementation | Report sections | CR11,16 | 60 | Assisted |
| D3-R11 | Coordinate integration fixes | Release candidate | CR16 | 30 | Assisted |

### A — PDF and analysis, PM only (240 min)

| ID | Task | Deliverable | Requirement | Min | AI preference |
|---|---|---|---|---:|---|
| D3-A01 | Complete PDF tests including revoked signing key; draft user guide | PDF evidence and instructions | CR8,12 | 45 | Human-led |
| D3-A02 | Finalize STRIDE and risk register using S's attack trees | Complete threat model | CR3 | 30 | Assisted |
| D3-A03 | Complete AI impersonation attack tree, risk and controls | Emerging threat analysis | CR13 | 30 | Assisted |
| D3-A04 | Research legal instruments and official sources | Legal analysis draft | CR14 | 60 | Assisted |
| D3-A05 | Analyze ethical dilemma using code and named framework | Ethical analysis | CR15 | 30 | Assisted |
| D3-A06 | Prepare cryptographic inventory and FIPS 204/205 signature migration plan | EX3 and adaptation draft | EX3,CR18 | 45 | Assisted |

### S — Integration, TLS tests and EX3 (480 min)

| ID | Task | Deliverable | Requirement | Min | AI preference |
|---|---|---|---|---:|---|
| D3-S01 | Integrate portal, API and PDF module using documented interface | End-to-end workflow | CR5,6,8 | 45 | Preferred |
| D3-S02 | Run TLS scan and hostname tests | TLS evidence | CR5,12 | 45 | Human-led |
| D3-S03 | Test legacy protocol and weak suite rejection | Downgrade evidence | CR5 | 30 | Human-led |
| D3-S04 | Test valid mTLS and five rejection cases | mTLS evidence | CR6 | 90 | Human-led |
| D3-S05 | Verify rejected uploads do not store records | Database evidence | CR6 | 30 | Human-led |
| D3-S06 | Test expiry warnings and CRL enforcement | Monitoring evidence | CR7 | 30 | Human-led |
| D3-S07 | Simulate branch-link/revocation failure | Trade-off evidence | CR7,11 | 30 | Human-led |
| D3-S08 | Configure hybrid X25519 + ML-KEM-768 where supported | Hybrid TLS config | EX3 | 60 | Preferred |
| D3-S09 | Verify negotiated group or document unsupported functionality with evidence | PQC evidence | EX3 | 30 | Human-led |
| D3-S10 | Complete lab architecture and DFD | Lab diagrams | CR1 | 30 | Assisted |
| D3-S11 | Document implementation, standards and tests; refine A1/A2 and attack trees | Report contributions and final analysis inputs | CR1–3,10,16 | 60 | Assisted |

**Exit gate:** Integrated system tested; EX3 and EX4 attempted with genuine evidence; major defects and residual risks recorded. A can validate the signing integration after returning.

## 6. Day 4 — Finalization and quality assurance

### R — Final integration and report (240 min)

| ID | Task | Deliverable | Requirement | Min | AI preference |
|---|---|---|---|---:|---|
| D4-R01 | Review CR1–18 and EX3/4 coverage | Traceability matrix | All | 30 | Assisted |
| D4-R02 | Resolve PKI and integration defects | Final release | CR4–9 | 45 | Preferred |
| D4-R03 | Assemble 16 report sections | Consolidated report | CR16 | 60 | Preferred |
| D4-R04 | Executive summary, conclusion and innovation statement; prepare own presentation content | Report and slides | CR16,17 | 30 | Assisted |
| D4-R05 | Review standards, decisions and interaction matrix | A4–A6 | CR10,11,16 | 30 | Human-led |
| D4-R06 | Secret scan and release tag | Sanitized release | CR9,16 | 15 | Assisted |
| D4-R07 | Joint technical walkthrough and viva practice | Team readiness | CR17 | 30 | Human-led |

### A — Final analysis and compliance (240 min)

| ID | Task | Deliverable | Requirement | Min | AI preference |
|---|---|---|---|---:|---|
| D4-A01 | Verify legal analysis against official sources and confirm authorization statement | Final legal section | CR14 | 45 | Human-led |
| D4-A02 | Finalize ethics and safeguards | Ethical section | CR15 | 30 | Assisted |
| D4-A03 | Complete migration triggers and adaptation plan | Adaptation section | CR18,EX3 | 30 | Assisted |
| D4-A04 | Cross-review S's asset/stakeholder registers and final threat model | Review findings and final A3 | CR1–3 | 30 | Assisted |
| D4-A05 | Finish PDF verification guide and residual risks | User guide | CR8 | 15 | Assisted |
| D4-A06 | Prepare slides: threats, signing, law and ethics | Presentation contribution | CR17 | 30 | Preferred |
| D4-A07 | Consolidate actual AI declarations (Form B); complete own Form C privately | Forms | Submission | 30 | Human-led |
| D4-A08 | Joint technical walkthrough and viva practice | Team readiness | CR17 | 30 | Human-led |

### S — Final evidence and validation (240 min)

| ID | Task | Deliverable | Requirement | Min | AI preference |
|---|---|---|---|---:|---|
| D4-S01 | Run end-to-end regression and finalize A1/A2 corrections from review | Regression evidence and final registers | CR1,2,12 | 45 | Human-led |
| D4-S02 | Consolidate test results and traceability | A7 | CR12 | 45 | Assisted |
| D4-S03 | Organize sanitized screenshots, logs and evidence hashes | Evidence register | CR12,16 | 45 | Preferred |
| D4-S04 | Verify reproducible deployment instructions | README contribution | CR16 | 30 | Human-led |
| D4-S05 | Prepare technical slides | Presentation contribution | CR17 | 30 | Preferred |
| D4-S06 | Submit sanitized TLS/API/PQC configurations | Appendix | CR16,EX3 | 15 | Assisted |
| D4-S07 | Joint technical walkthrough and viva practice | Team readiness | CR17 | 30 | Human-led |

Each member maintains build, resource, contribution, AI-use and reflection logs throughout the four days; complete own confidential Form C outside shared Git files. Day 4 exit: report, sanitized release, evidence, forms and presentation ready, except video recording.

## 7. Repository ownership and integration

```text
dhrubotara-securetrust/
├── README.md, .gitignore, .github/  # R
├── contracts/                     # R: certificate, API, signing, environment contracts
├── pki/                           # R: root/issuing CA scripts, profiles, public trust files
├── lifecycle/                     # R: renewal, revocation, CRL
├── transparency/                  # R: EX4
├── approval-workflow/             # R
├── report-signing/                # A: generator, signer, verifier, templates
├── portal/                        # S
├── upload-api/                    # A Day 1; S thereafter
├── database/                      # A Day 1; S thereafter
├── tls/                           # S
├── monitoring/                    # S
├── post-quantum/                  # S: EX3 technical work
├── deployment/
│   ├── pki/                       # R
│   ├── signing/                   # A
│   └── services/                  # S
├── tests/{R,A,S}/                 # respective member
├── evidence/{R,A,S}/              # respective member, sanitized only
├── docs/{R,A,S}/                  # respective member
├── docs/final/                    # R only
└── presentation/{R,A,S}/          # respective member
```

| Branch | Owner | Purpose |
|---|---|---|
| main | R | Stable release |
| develop | R | Integration |
| feature/pki-lifecycle | R | PKI and governance |
| feature/transparency | R | EX4 |
| feature/signing-analysis | A | Signing and analysis |
| feature/secure-services | S | Application and TLS |
| feature/post-quantum | S | EX3 |

- Work only in owned paths. Use pull requests to develop; R merges and manages shared files. Pull latest develop at midday/end-of-day checkpoints; never force-push shared branches.
- A owns API/database on Day 1 only; S starts editing after A's PR is merged. A retains signing directory ownership even during absence. S integrates using the agreed signing interface without modifying A's files.
- Separate dependency manifests and documentation files. R assembles the report and final slides from individual contributions; no concurrent editing of a single report.
- GitHub distributes code, sanitized configuration and public certificates/CSRs, not private keys, passphrases, tokens, live CA databases or unsanitized runtime files.
- A and S generate keys locally, submit public CSRs to R, and receive signed certificates and public chain. Choose an authoritative integration PC on Day 1. For final deployment generate fresh keys on the integration machine and issue matching certificates; never copy keys through GitHub or chat. Keep all test traffic within isolated lab networks. Use independent local fixtures if offline collaboration is necessary, but repeat acceptance tests with the authoritative PKI.
- Give every evidence item a unique ID (e.g. E-R-01, E-A-01, E-S-01), hash it and reference it in the test register. Preserve failed runs and retests. Keep Form C confidential and outside the shared repository.

## 8. Validation plan

The 13-test specification minimum is not sufficient by itself to guarantee every acceptance criterion. Target the following 32 tests; add cases for every uncovered risk and control. Actual observed results must be collected, not generated by AI.

| ID | Owner | Test | Expected result | Requirement |
|---|---|---|---|---|
| TC01 | R | Valid chain | Accepted | CR4 |
| TC02 | R | Untrusted CA chain | Rejected | CR3,4 |
| TC03 | S | Hostname mismatch | Rejected | CR5 |
| TC04 | R | Issuance without approval | Rejected | CR4,13 |
| TC05 | R | Branch certificate used as server certificate | Rejected | CR4 |
| TC06 | R | Wrong profile request | Refused or alerted | CR3,4 |
| TC07 | R | Expired certificate | Rejected | CR7 |
| TC08 | R | Revoked certificate | Rejected | CR7 |
| TC09 | R | Renewal | New valid certificate | CR7 |
| TC10 | R | CRL signature and updates | Valid CRL accepted | CR7 |
| TC11 | S | Approaching expiry | Advance warning | CR7 |
| TC12 | S | Valid HTTPS portal | Accepted, policy and HSTS verified | CR5 |
| TC13 | S | Legacy TLS | Rejected | CR5 |
| TC14 | S | Weak suite | Rejected | CR5 |
| TC15 | S | HTTP portal request | Redirected | CR5 |
| TC16 | S | Valid branch upload | Accepted, correct branch mapped | CR6 |
| TC17 | S | Missing client cert | Rejected, reason logged, nothing stored | CR6 |
| TC18 | S | Untrusted client cert | Rejected, reason logged, nothing stored | CR6 |
| TC19 | S | Expired client cert | Rejected, reason logged, nothing stored | CR6 |
| TC20 | S | Revoked client cert | Rejected within stated time, reason logged, nothing stored | CR6,7 |
| TC21 | S | Wrong client profile | Rejected, reason logged, nothing stored | CR6 |
| TC22 | S | Revocation information unavailable / branch link loss | Documented failure policy followed | CR7,11 |
| TC23 | A | Genuine signed PDF | Verified, nontechnical tester follows guide | CR8 |
| TC24 | A | Modified PDF | Verification fails | CR8 |
| TC25 | A | Revoked signing key | Revocation flagged | CR8 |
| TC26 | R | Urgent unverified impersonation request | Blocked by process control | CR13 |
| TC27 | R | Compliant issuance | Logged without violation alert | EX4 |
| TC28 | R | Controlled out-of-policy lab issuance | Violation alert | EX4 |
| TC29 | R | Modify log entry | Integrity violation detected | EX4 |
| TC30 | S | Hybrid PQC TLS | Negotiated group verified or limitation evidenced | EX3 |
| TC31 | R | Key storage and repository inspection | No unauthorized exposure | CR9 |
| TC32 | S | End-to-end upload and report retrieval | Successful secure workflow | CR5,6,8 |

Test counts: R 13, A 3, S 16. Test record fields: test ID, requirement, threat, procedure, expected result, observed result, status, evidence ID/hash, residual risk, retest reference. Verify downgrade failures with actual capable lab clients and inspect negotiated groups rather than assuming configuration proves enforcement.

## 9. Report and deliverables

### 16-section report ownership

| # | Section | Owner |
|---:|---|---|
| 1 | Executive summary | R |
| 2 | System and organization, diagrams, asset inventory | A (real system), S (lab and inventory) |
| 3 | Stakeholder register | S |
| 4 | Threat model and risk register | A, with S's attack trees |
| 5 | Emerging / AI-driven threat analysis | A + R |
| 6 | Security architecture and control design | All, own modules |
| 7 | Standards mapping and gap analysis | All; R consolidates |
| 8 | Design decision record | R |
| 9 | Implementation and sanitized configuration | All |
| 10 | Testing and validation | S consolidates all evidence |
| 11 | Legal compliance | A |
| 12 | Ethical impact | A |
| 13 | Interaction matrix and innovation | R |
| 14 | Adaptation plan and reflection | A with R/S inputs |
| 15 | Resources, limitations, conclusion and individual contributions | R with all inputs |
| 16 | References and appendices | R |

Use IEEE or APA consistently; indicative report length 12–20 pages excluding appendices, subject to governing brief. Legal analysis must verify current official Bangladeshi instruments and distinguish technical PDF signature validity from legal recognition. Include cyber offences, privacy, digital signatures, telecom/lawful access, licensing, international comparator and authorized testing. Ethical analysis applies a professional code and named ethical framework, opposing view, justified safeguards and design link.

### Templates and submission items

| Deliverable | Owner | Due |
|---|---|---|
| A1 asset inventory (15+ assets, location, owner, sensitivity) | S | D4 |
| A2 stakeholder register (8+ groups, 3+ conflicts) | S | D4 |
| A3 STRIDE per boundary, two required attack trees, risk register, applicable verified ATT&CK mappings | A; S provides trees | D3/D4 |
| A4 design decisions (3+ trade-offs, tests, residual risks) | R, input all | D4 |
| A5 standards mapping (5+ standards, 3+ gaps/conflicts) | All; R consolidates | D4 |
| A6 interaction matrix | R | D4 |
| A7 test cases and results | All; S consolidates | D4 |
| A8 resources register | All; R consolidates | D4 |
| A9 reflection and learning log | All individually | Continuous/D4 |
| Form A and proposal with authorization | R + A | Verify approved before testing; if outstanding, resolve D1 |
| Form B actual AI declaration, output checks and responsible member | All; A consolidates | D4 |
| Form C confidential peer assessment | All individually | D4 |
| Certificate policy (maximum 3 pages) | R | D3 |
| Key management table and compromise playbook | R | D2 |
| PDF verification guide, timestamping decision | A | D4 |
| Cryptographic inventory and migration plan | A + S | D4 |
| Sanitized configs, build logs, reproducible setup and evidence | All | D4 |
| Presentation (every member presents) and individual viva preparation | All; R assembles | D4 |
| Recorded demonstration | Excluded from this plan; still required by course | Separate effort |

## 10. Requirements traceability

| Requirement | Owner | Completion target |
|---|---|---|
| CR1 System definition, both architectures/DFDs, assets | A + S | D4 |
| CR2 Stakeholders and conflicts | S | D4 |
| CR3 STRIDE, attack trees, risk register | A + S | D3/D4 |
| CR4 Two-tier CA and policy | R | D3 |
| CR5 TLS | S | D3 |
| CR6 mTLS | S | D3 |
| CR7 Lifecycle | R + S | D3 |
| CR8 Signed reports | A | D3/D4 |
| CR9 Key management | R, all enforce locally | D3 |
| CR10 Standards mapping | All | D4 |
| CR11 Trade-offs | R, team decisions | D4 |
| CR12 Validation | All | D4, excluding recorded video |
| CR13 AI impersonation threat | A analysis, R implementation/test | D3 |
| CR14 Legal compliance | A | D4 |
| CR15 Ethical impact | A | D4 |
| CR16 Technical report | All; R assembles | D4 |
| CR17 Presentation | All | D4 preparation |
| CR18 Adaptation and reflection | All; A consolidates | D4 |
| EX3 PQ readiness | S technical, A documentation | D4 |
| EX4 Issuance transparency | R | D3 |

## 11. Team decisions and acceptance gates

| Decision | Deadline | Participants |
|---|---|---|
| Stack, authoritative integration PC, interfaces and lab isolation | D1 | All |
| Validity periods, KU/EKU, algorithms and issuance approval | D1 | R leads; all approve |
| Legacy device treatment and TLS policy | D1 | All |
| CRL/OCSP, maximum revocation propagation and fail-open/closed behavior | D1 | All |
| Individual vs organization signing, timestamping and verification | D1 | A leads; all approve |
| Key storage, backup, recovery, rotation and compromise response | D1 | R leads; all approve |
| Legal interpretation and ethical safeguards | D3–4 | A leads; all review |
| Migration triggers and residual-risk acceptance | D4 | All |

EX4 acceptance: append-only issuance history with protected access, policy checks and an alert on actual controlled out-of-policy issuance. Hash chaining is optional strengthening, not sufficient protection from privileged rewriting without trusted checkpoints. EX3 acceptance: complete cryptographic inventory; demonstrate actual negotiated hybrid group if supported, otherwise document limitation with evidence; FIPS 204/205 signature migration plan. CR18 must cover at least three change drivers with triggers and design changes, including AI impersonation, shorter certificate lifetimes/automation, legal changes and PQ migration as applicable.

## 12. Constraints, risks and planning notes

- Total capacity is 64 hours, with no explicit contingency. Estimates are aggressive; prioritize working mandatory controls and evidence over UI polish and optional enhancements. If delays occur, document actual limitations and do not fabricate results.
- The selected ECDSA P-256 branch profile supersedes the earlier Ed25519 migration-table entry. Other proposed parameters (TLS key exchange, validity, cipher policy, CRL behavior, hash-chained log) require team approval and testing.
- Day 1 swap is incorporated throughout: A builds initial API/database and synthetic data, S owns A1/A2 and attack trees; S owns API/database from Day 2. R remains integration owner.
- Test counts corrected from earlier plan to match the actual test-owner rows. The allocation is a plan, not evidence that any task or test has been completed.
- The companion Mini Project Brief and Rubric was not supplied; it governs if inconsistent with the track specification. Confirm instructor approval and any outstanding milestone submissions before testing. The extension count for three-person groups is provisional; the team chose to attempt both EX3 and EX4 voluntarily.
- Keep root VM disconnected/off during routine operations, trust root only inside lab VMs, use synthetic data, capture traffic only on lab network, and destroy lab CA keys/remove lab trust at semester end as required. Do not generate synthetic voice/video of real people for CR13; written role-play suffices.
- Recorded video is excluded by request, not waived by the course. CR12 remains partially outstanding until video is produced; presentation/viva delivery also occurs separately from preparation.

## Source documents

- CSE487_Track2_PKI_Mini_Project_Specification_Fall2026.pdf, especially sections 3–8, 9–14 and templates A1–A9.
- Form A B C.docx.
- Team decisions and revised Day 1 assignment agreed in the project conversation.
