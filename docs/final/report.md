# Dhrubotara Diagnostics
## Private PKI and secure communication

CSE487 Track 2 · Fall 2026 · R, A and S · Integration candidate · 19 December 2026

## 1. Executive summary

A branch must prove which device sent a laboratory result. A doctor must be able to check a forwarded report even after it leaves the portal. These are different decisions. Dhrubotara uses a device certificate for the first and an organizational PDF signature with a separate timestamp for the second.

The combined prototype accepted a synthetic branch upload, checked its attribution, produced a signed PDF and returned a verified status over HTTPS. After the branch certificate was revoked, the running API rejected the device. Revoking the timestamp certificate also blocked report verification. The team has yet to repeat this sequence on the designated PC with independently approved identities.

Management should fund replacement of incompatible branch devices, provide a second reviewer for emergencies and obtain a legal opinion on licensed signing before relying on reports outside the lab. The prototype has no production patient-access controls. Keep it isolated and use synthetic records only.

## 2. Organization, assets and data flow

Dhrubotara operates a central laboratory in Dhaka and three collection branches in and around the city. Two IT officers support about 140 staff and 1,200 patient samples a day. Pathologists approve clinical results before publication. Branch staff submit test values with synthetic patient and report identifiers. The head office stores results and issues a PDF. Patients may forward copies to a doctor or employer. Network protection ends when a file leaves a connection, so the file needs independent authentication.

The lab separates the offline root, online issuer, head-office services, branch and simulated patient. It also separates the organizational signer and timestamp authority. The issuer receives public requests. A named IT officer handles routine device operations. The managing director authorizes sensitive requests independently. The service host receives public certificates and current revocation information.

| Flow | Sender and receiver | Evidence or control |
|---|---|---|
| Enrollment | Role host to issuer | Public CSR, verified digest and role |
| Clinical upload | Branch to API | mTLS plus active-device lookup |
| Storage | API to SQLite | Report, attributed device, result rows and audit entry |
| Publication | Signer to TSA and portal | Digest request, signed PDF and detached receipt |
| Verification | Doctor to portal | HTTPS lookup and current signature status |

The [architecture drawing](../A/System%20Architecture%20design.pdf), [data-flow diagrams](../A/real-system-architecture-dfd.md), [lab topology](../S/lab-architecture.md) and [A1 inventory](../S/asset-inventory-a1.csv) define the system boundaries. The inventory includes the CA hierarchy, service and reviewer credentials, signing identities, trust material and checkpoint storage.

## 3. Stakeholders and conflicts

The [A2 register](../S/stakeholder-register-a2.csv) identifies ten groups. A doctor wants to verify a report without a device enrollment ceremony. A branch PC, in contrast, must authenticate before adding clinical data. The design therefore assigns client certificates to uploading devices and offers a separate HTTPS status lookup.

Rural branch staff value continuity when a link fails. Patients also depend on the integrity of their results. A cached, signed list permits a short interruption. Once it expires, staff must preserve the pending record and escalate delays. The lab has no durable offline queue. Front-desk procedures and outage staffing remain operational requirements.

Management wants predictable costs. The private CA avoids public enrollment for lab devices, but places key custody, recovery and renewal duties on two officers. The managing director’s approval for sensitive actions reduces the risk of impersonation while increasing the cost of an urgent replacement.

## 4. Threat model and risk register

[A’s STRIDE analysis](../A/threat-model-a3.md) follows six trust boundaries. The [attack trees](../S/attack-trees.md) trace portal misissuance and forged report acceptance. The principal consequences are false attribution, incorrect clinical decisions and loss of access.

| Exposure | Control and test | Remaining risk |
|---|---|---|
| An untrusted server intercepts a branch connection | Pin the lab root and verify the DNS identity, TC02–03 | A compromised endpoint may trust an unauthorized anchor |
| A certificate is issued for the wrong role | Validate the exact CSR and purpose, TC04–06 | An issuer administrator can bypass the regular workflow |
| A branch retains a revoked key | Refresh the signed list and reject stale status, TC08, TC20 and TC22 | A current cached list may predate the incident |
| A connection falls back to weak TLS | Restrict versions and suites, TC13–14 | A client-side negotiation failure alone cannot prove server policy |
| A report is altered after signing | Verify full-file coverage and the detached receipt, TC23–25 | A valid signature cannot establish clinical correctness |

## 5. AI-assisted impersonation

An urgent written message may falsely claim that a doctor needs immediate replacement credentials. If the same message supplies a callback number and the operator trusts it, urgency defeats the identity check. The [attack analysis](../A/ai-impersonation-cr13.md) describes the social path. For sensitive requests the issuer requires the director’s signed decision bound to the issuer, action, role, CSR digest, serial and reason. The reviewer confirms identity through a previously registered channel. Signatures expire after 15 minutes.

In TC26 an unverified revocation request generated a denial and left the credential unchanged. A separate test rejected an unregistered signing key and a changed CSR. A machine can check authenticity of a recorded decision. It cannot determine whether a human actually called the registered contact. The team must perform the [written exercise](../../presentation/R/walkthrough.md) without generating a voice or video imitation. Isolate affected devices while awaiting confirmation. Never release a private key.

## 6. Security architecture and controls

The root signs only the issuing CA and remains disconnected between ceremonies. Its five-year lifetime reduces disruptive trust redistribution. The two-year issuer has zero subordinate CA depth. P-384 keys sign CA operations with SHA-384. The [certificate policy](../R/certificate-policy.md) limits branch and service identities to separate P-256 keys for 90 days. Role checks supplement path validation [1].

TLS 1.3 is preferred. Compatible legacy clients may use TLS 1.2 with ephemeral key exchange and authenticated encryption [2], [3]. The portal redirects HTTP and supplies HSTS [4]. The upload API derives a branch identity from the verified certificate and looks up its active registration. Application payloads cannot assign their own branch.

The organization uses a one-year RSA-3072 document key with a dedicated signing purpose [5]. The lab TSA holds a separate key. It signs a digest of the completed PDF [6]. The portal requires the matching receipt, current trust chain, correct report identifier and revocation data. A lab timestamp depends on the TSA clock and provides no independent public assurance.

The [custody plan](../R/key-management.md) separates encryption secrets, backup media and independent audit checkpoints. Every endpoint key remains on its role host.

## 7. Standards mapping and gaps

The [A5 mapping](../R/A5-standards.csv) identifies seven applications of six standards. Three design gaps materially affect the result.

1. A browser can establish a valid path to a device certificate. The service still needs the correct purpose and identity. The issuer selects extensions from fixed profiles and the relying party checks them.
2. A TLS 1.3 preference cannot make an old workstation compatible. Restrict fallback to approved 1.2 configurations and plan device replacement. Obtain actual peer traces during deployment.
3. A signed time inside the PDF comes from the signer’s own clock. The separate TSA signs the final file imprint. The limited assurance of a lab clock remains explicit.

The 15-minute cutoff is a local engineering decision. The X.509 profile supplies signed list fields and validation rules [1]. It does not choose Dhrubotara’s outage budget.

## 8. Design decisions

The [A4 record](../R/decisions.md) links alternatives, criteria, residual risks and tests. A single authoritative PC limits divergence among fixtures but concentrates scheduling and recovery risk. A disconnected root limits exposure but requires a planned ceremony. Short-lived device certificates reduce the duration of failed revocation controls but impose repeated renewal work.

A signed list gives every branch the same decision without a per-request status service. The issuer publishes every five minutes and consumers check for changes every minute. The deadline for rejecting stale data remains 15 minutes. A long outage interrupts uploads. Staff need a documented escalation route.

Organizational signatures support consistent automated publication. They establish institutional origin. Individual clinical accountability must come from separate review records. The detached receipt adds a second file whose loss prevents successful verification.

## 9. Implementation and sanitized configuration

The [ceremony](../../deployment/pki/README.md) creates an encrypted root and issuer with OpenSSL. The [runbook](../../deployment/pki/operations.md) covers the Python issuer, role accounts, approval enrollment, renewal, publication and recovery. The operator signs with a locally unlocked issuing key. An exclusive process lock serializes registry writes and periodic CRL generation.

Each event records a sequence, UTC time and previous digest. Files are created exclusively with read-only permissions. The registry records the IT account and retains the approval with the certificate. Observed leaves are checked against the issuer’s signature, profile and registration. The reviewer retains a separate checkpoint. An operator with full filesystem privileges can replace unpinned history. No claim of immutable storage or public Certificate Transparency is made.

The integrated rehearsal uses disposable keys and no host trust changes. [Day 1 certificate details](../../evidence/R/rehearsal/verify.txt) describe the disconnected VM rehearsal. New certificate serials, fingerprints and the separate PC’s power-off record must be captured during commissioning.

## 10. Testing and validation

The [combined test register](tests.csv) covers TC01 through TC32. The Python suites include 17 R checks, 16 A checks and 13 S checks. Some exercise the same requirement, and several test methods exercise more than one test ID. All 46 checks passed in the combined disposable environment. Evidence is indexed in the [candidate manifest](../../evidence/R/candidate/register.csv).

The first review found that newly generated keys did not match committed requests. Isolated fixture directories now keep matching pairs together. A second failure showed that the portal lost branch attribution when the verifier was present. The combined test checks both attribution and the signed status. A short-lived CRL also caused the earlier 24-hour expiry threshold to warn immediately. The monitor now uses a six-minute warning for lists.

TC28 created an actual disposable 91-day portal leaf against a 90-day policy. The audit emitted an excess-lifetime alert. TC29 detected truncation and alteration when compared with an independent head. TC32 tested upload, signing, timestamping and live revocation on loopback. These observations do not measure inter-machine propagation, real approval behavior or backup custody.

## 11. Legal analysis and authorization

The ICT Division lists the Cyber Protection Act 2026, a 2026 amendment and the Personal Data Protection Act 2026 [7]. Earlier ordinance language in [A’s working paper](../A/legal-compliance-cr14.md) requires review against operative texts. Before submission A must confirm the applicable provisions, commencement dates, reporting duties and retention limits. This report makes no finding of statutory compliance.

An unauthorized login, forged report or altered device registration could expose patients to harm, mislead an employer and undermine the laboratory’s evidence. Preserve the signed original, audit chronology and relevant access records, restrict further disclosure and refer incident classification to the privacy lead. Keep identifiable results out of the journal. Establish lawful processing, access, deletion and breach procedures before using real data. GDPR Articles 9 and 32 provide a comparator for health information and safeguards [8]. Their use here implies no finding of territorial applicability.

A private chain proves a technical relationship to an enrolled key. Counsel should check the amended ICT Act, CA rules and CCA requirements [9] before accepting it for statutory use. Route any lawful-access request through identity, legal-authority and scope review. Record exactly what was released. Confirm current telecommunications provisions and copyright obligations. Retain dependency notices and resolve ownership of student code before redistribution.

R reported instructor approval for isolated synthetic testing. The observed engineering runs were on 16 and 19 December 2026. The scope covers student-controlled lab components only, excluding external systems, public scans and patient records. Confirm the written authorization period, equipment owners and instructor record separately.

## 12. Ethical impact

A clinic with an unreliable connection faces two kinds of harm. Blocking an upload can delay treatment. Accepting a revoked device may place an incorrect result in a patient record without visible warning. [A’s ethical review](../A/ethical-impact-cr15.md) applies the ACM Code and a rights-based approach alongside a calculation of likely harm.

A continuity-first proposal would accept uploads while disconnected. Its advantage is immediate access. Its weakness is that staff may treat unreliable data as verified. The team instead requires current trust, a visible failure notice and a human escalation path. Management should measure delays by location, fund replacement devices and support urgent clinical communication through an independently verified channel. The prototype does not automate that fallback.

## 13. Interactions and innovation

The [A6 matrix](../R/A6-interactions.csv) records seven interactions. The main contribution connects a reviewer’s decision, the actual certificate and the verifier’s observed outcome. A signature on a request alone cannot detect an issuer that later grants an excessive lifetime. Comparing the signed certificate to both policy and the registry exposed the 91-day test case.

TC32 connects device attribution to a separately signed report and timestamp. Staff can distinguish a stored result awaiting verification from a report whose signature and receipt both validate. This improves the original prototype, where a successful database lookup could be mistaken for signature verification.

## 14. Adaptation and reflection

S’s [negotiation evidence](../../evidence/S/pqc-negotiation-evidence.json) records TLS 1.3 and X25519MLKEM768. The combined suite repeated the negotiated-group check. This addresses key agreement only. The CA, signing and reviewer credentials remain classical. Include the TSA and Ed25519 reviewer pins in the [migration inventory](../A/pqc-migration-adaptation-ex3-cr18.md). Test ML-DSA and SLH-DSA support against PDF readers, certificate sizes, verification time and hardware constraints before replacement [10]–[12].

Shorter permitted lifetimes would trigger automated renewal monitoring and a pilot with staged service restarts. More credible impersonation would trigger review of callback enrollment and machine identity authorization. A statutory change would trigger a new retention, disclosure and licensing review. A migration is complete only after its compatibility and rollback checks pass.

[S’s learning record](../S/reflection-and-ai-log.md) accompanies the technical evidence. R and A must supply personal reflections themselves. A recorded test result cannot substitute for a student’s account of what they learned.

## 15. Resources, limitations, contributions and conclusion

[A8](../R/A8-resources.csv) records each tool’s purpose and limits. R supplied architecture decisions and owns CA operations, lifecycle, approval, transparency, integration and assembly. A supplied the real-system analysis, initial API and database, report generation, signing, risk and compliance drafts. S supplied the simulated lab, portal, mTLS integration, monitoring, stakeholder and test records and hybrid negotiation evidence. AI assistance and required individual checks are listed in [R’s Form B input](../R/form-b-input.md).

The lab demonstrates separate control of device identity and document authenticity. Remaining operational risks include a privileged issuer, the accuracy of the TSA clock, unavailable status information, manual publication and missing real-world account authorization. The next decision is whether the independently operated lab reproduces these results. Production use would require a separate assessment.

## 16. References and appendices

[1] IETF, [Internet X.509 Public Key Infrastructure Certificate and CRL Profile, RFC 5280](https://www.rfc-editor.org/rfc/rfc5280.html), 2008.

[2] IETF, [The Transport Layer Security Protocol Version 1.3, RFC 8446](https://www.rfc-editor.org/rfc/rfc8446.html), 2018.

[3] IETF, [Recommendations for Secure Use of TLS and DTLS, RFC 9325](https://www.rfc-editor.org/rfc/rfc9325.html), 2022.

[4] IETF, [HTTP Strict Transport Security, RFC 6797](https://www.rfc-editor.org/rfc/rfc6797.html), 2012.

[5] IETF, [X.509 Extended Key Purpose for Document Signing, RFC 9336](https://www.rfc-editor.org/rfc/rfc9336.html), 2022.

[6] IETF, [Time-Stamp Protocol, RFC 3161](https://www.rfc-editor.org/rfc/rfc3161.html), 2001.

[7] ICT Division, Bangladesh, [Official legislation index](https://ictd.gov.bd/pages/laws?page=1&page_size=100), accessed 19 December 2026.

[8] European Union, [Regulation 2016/679](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng), 2016.

[9] Controller of Certifying Authorities, Bangladesh, [Official portal](https://cca.gov.bd/), accessed 19 December 2026.

[10] NIST, [FIPS 203](https://csrc.nist.gov/pubs/fips/203/final), 2024.

[11] NIST, [FIPS 204](https://csrc.nist.gov/pubs/fips/204/final), 2024.

[12] NIST, [FIPS 205](https://csrc.nist.gov/pubs/fips/205/final), 2024.

The linked A1–A8 files, [technical appendix](../S/sanitized-configs-appendix.md), [coverage review](coverage.md), [build record](../R/build-log.md) and evidence manifests accompany this report. Include completed individual reflections and the consolidated declaration before submission. Confidential peer ratings stay outside the repository.
