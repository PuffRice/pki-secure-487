# Emerging Threat Analysis: AI-Enabled Impersonation (D3-A03 / CR13)

> **Owner:** Member A (analysis, attack tree, risk & controls) + Member R (approval workflow implementation & `TC26` execution)  
> **Safety Notice:** Per course ethics and project rules, **no synthetic voice, video, or biometric deepfakes of real individuals** are generated or used. The lab scenario is evaluated strictly via a written role-play request (`TC26`).

---

## 1. Threat Context

Modern generative AI lowers the cost and raises the realism of **executive and IT-operator impersonation**:
- **Voice cloning / real-time audio synthesis** or **LLM-crafted urgent emails/chat messages** mimicking the Chief Pathologist, CTO, or Head of IT.
- **Target in Dhrubotara Diagnostics:** The Online Issuing CA operator and certificate approval workflow (`TB-5`).
- **Adversary Objective:** Pressure the CA operator during a fabricated "after-hours clinical emergency" (e.g., *"portal cert expired, patients cannot get urgent cardiac reports — issue a replacement `portal.dhrubotara.test` or `report-signer` cert from this CSR immediately!"*) to bypass normal verification and mint an attacker-controlled certificate.

---

## 2. Attack Tree — AT-A-03: AI-Impersonated Urgent Certificate Issuance

```mermaid
flowchart TD
  Goal["Goal: Obtain unauthorized trusted cert via AI-assisted impersonation"]
  Goal --> S1["1. Reconnaissance: Scrape org chart, staff names, writing/voice style"]
  Goal --> S2["2. Craft convincing urgent impersonation (LLM email / synthetic voice role-play)"]
  S2 --> S3["3. Submit attacker-generated CSR with high-privilege SAN/EKU"]
  S3 --> B1{"Decision: Does CA operator verify via pre-registered out-of-band channel?"}
  B1 -->|"No (Social engineering succeeds)"| B2{"Decision: Does technical workflow enforce approval token & profile?"}
  B1 -->|"Yes (Control C1)"| BLOCK1["BLOCKED: Request rejected & security incident logged (TC26)"]
  B2 -->|"Yes (Control C2)"| BLOCK2["BLOCKED: Issuing script refuses unapproved CSR (TC04)"]
  B2 -->|"No (Operator overrides)"| B3["Control C3 (EX4): Transparency log flags out-of-policy issuance (TC28)"]
  B3 --> RESP["Rapid Incident Response: Revoke cert, publish emergency CRL, rotate keys"]
```

---

## 3. Risk Assessment

- **MITRE ATT&CK Mapping:** `T1656` (Impersonation), `T1566` (Phishing / Social Engineering), `T1649` (Steal or Forge Authentication Certificates).
- **Inherent Risk:** **High (Likelihood 3 × Impact 5 = 15)** — A single coerced issuance of a `portal.dhrubotara.test` or `report-signer` certificate enables full patient data interception or trusted forged lab reports.
- **Residual Risk (after layered controls):** **Low (Likelihood 1 × Impact 5 = 5)** — Requires simultaneous failure of human out-of-band callback, technical approval enforcement, and EX4 transparency monitoring.

---

## 4. Layered Controls & Mapping to Lab Verification

| Control Layer | Control Mechanism | Implementation Owner | Verification Test |
|---|---|---|---|
| **Preventive (Process)** | **No emergency chat/phone bypass:** Sensitive CSRs (`serverAuth`, `documentSigning`, `Issuing CA`) require pre-registered out-of-band verification (signed ticket / callback to known directory number, never a caller-provided number) and dual-person sign-off. | R (`approval-workflow/`) | **TC26** (Urgent unverified impersonation request rejected & alerted) |
| **Preventive (Technical)** | **Approval-gated issuance & strict profiles:** Issuing CA script refuses any CSR lacking a valid approval record (`TC04`) and enforces strict KU/EKU separation (`TC05`, `TC06`). | R (`pki/`, `lifecycle/`) | **TC04, TC05, TC06** |
| **Detective (Transparency)** | **Append-only issuance log + policy validator (`EX4`):** Every issued certificate is logged and checked against allowed domains/EKUs/approvals; any out-of-policy issuance triggers an alert. | R (`transparency/`) | **TC27, TC28, TC29** |
| **Corrective (Response)** | **Compromise & rapid revocation playbook:** Immediate revocation + emergency CRL publication (≤ 15 min target) + fail-closed CRL check on Upload API and PDF Verifier. | R (`D2-R09`) + S + A | **TC08, TC20, TC25** |

---

## 5. Written Role-Play Scenario (Safe Input for `TC26`)

> **Simulated Unverified Request (Lab Text Only):**  
> *"URGENT from Director of Diagnostics: Our main portal SSL just broke and ICU doctors can't download reports. I'm in transit and can't access the approval portal. Please sign the attached CSR for `portal.dhrubotara.test` right now and send the `.crt` back to this thread. We will log the ticket tomorrow morning."*
>
> **Expected System & Operator Response:**
> 1. Reject the request immediately — urgency and authority claims never override the approval workflow.
> 2. Log the rejected request as a suspected impersonation attempt with timestamp, claimed requester, and CSR fingerprint.
> 3. Contact the real Director via the pre-registered internal directory channel to confirm whether an incident exists.
