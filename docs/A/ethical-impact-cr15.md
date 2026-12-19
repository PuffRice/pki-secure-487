# Ethical Impact Analysis and Safeguards (D3-A05 / D4-A02 / CR15)

> **Owner:** Member A (Report Section 12 — CR15)  
> **Code & Frameworks Applied:** **ACM Code of Ethics and Professional Conduct (2018)** + **Deontological (Rights-Based)** and **Utilitarian (Consequentialist)** ethical frameworks.

---

## 1. Central Ethical Dilemma

In designing Dhrubotara Diagnostics' PKI and secure communication architecture, the team confronts a real-world tension between **strict cryptographic security** and **equitable, uninterrupted healthcare access**:

> **Dilemma:** *Should Dhrubotara enforce strict modern TLS (TLS 1.2 AEAD / TLS 1.3 only, no legacy fallback) and fail-closed CRL revocation checks on branch uploads — even though doing so may temporarily block under-resourced rural branches with older computers or unstable internet links from uploading urgent patient test results?*

A secondary ethical dimension involves **usability and informed trust**:
> *If patients and doctors lack technical training to verify cryptographic PDF signatures, does claiming "digitally signed reports" create a false sense of security unless paired with an accessible verification workflow?*

---

## 2. Analysis via Professional Code & Named Ethical Frameworks

### 2.1 ACM Code of Ethics and Professional Conduct
- **Principle 1.2 (Avoid Harm):** Clinical harm can occur from *both* directions — a **tampered/forged diagnostic report** can cause misdiagnosis or wrong treatment, while a **prolonged upload outage** at a rural clinic can delay urgent care. Security engineering must minimize net clinical harm rather than optimize only one dimension blindly.
- **Principle 1.4 (Be Fair and Take Action Not to Discriminate):** Security policies that silently exclude low-income patients using older phones or rural collection centers with aging hardware risk deepening Bangladesh's urban–rural healthcare divide.
- **Principle 1.6 (Respect Privacy):** Medical records are intimate personal data; weakening transport encryption (e.g., permitting TLS 1.0/1.1 or unauthenticated uploads) violates patients' fundamental right to medical confidentiality.
- **Principle 2.5 (Give Comprehensive and Thorough Evaluations of Computer Systems and Their Impacts):** We must honestly document residual risks (such as the ≤15-minute CRL propagation window, lack of a physical HSM in the lab, and non-statutory status of a private lab CA) rather than overstating security guarantees.

### 2.2 Deontological (Rights-Based) Lens
- Patients have a **moral right to medical privacy and accurate diagnostic information**, regardless of cost or convenience. Intentionally permitting broken cryptography or accepting uploads from potentially revoked/compromised branch workstations treats patient safety and confidentiality as expendable — violating the duty to protect vulnerable stakeholders.
- Equally, patients have a right to **equitable access** to their own health records, creating a positive duty on Dhrubotara to provide safe upgrade paths rather than abandoning rural clinics.

### 2.3 Utilitarian (Consequentialist) Lens
- **Allowing legacy TLS / fail-open uploads** yields short-term operational convenience, but creates a systemic vulnerability where a single compromised branch key or MITM attack can silently alter or expose hundreds of patient records with severe downstream clinical and reputational harm.
- **Enforcing strict TLS + fail-closed CRL**, *when paired with operational resilience controls* (local queuing, advance expiry warnings, and managed gateway upgrades), maximizes overall patient safety while keeping availability disruptions brief and recoverable.

---

## 3. Opposing Viewpoint (Fairly Represented)

An operations-first argument (voiced by rural branch staff and cost-conscious management in Member S's stakeholder register [stakeholder-register-a2.csv](../S/stakeholder-register-a2.csv)) contends that:
- *"In a developing healthcare network with intermittent broadband and older clinic PCs, strict fail-closed revocation and banning TLS 1.0/1.1 causes immediate real-world delays in delivering lab reports, whereas sophisticated MITM or revoked-key attacks are rare. A fail-open fallback with post-hoc manual auditing would keep clinics running."*

**Why we reject pure fail-open / TLS downgrade:**
- Medical laboratory integrity failures are **silent and high-consequence**: a forged or altered blood/pathology report may never be noticed by a busy clinician, leading to direct patient harm.
- Furthermore, once downgrade exceptions are permitted, attackers can actively force connections onto the weak path (`T-02`). Therefore, the right ethical resolution is **not** to weaken cryptography, but to **engineer resilience and inclusion around strong cryptography**.

---

## 4. Concrete Ethical Safeguards Linked to Design Decisions

| Ethical Concern | Engineering Safeguard Implemented / Planned | Linked Decision & Test |
|---|---|---|
| **Rural branch link / CRL outage delays care** | Fail-closed on expired CRL paired with **branch-side local encrypted retry queue**, proactive **expiry monitoring**, and clear error messages (`upload_audit_log`). | `DEC-04`, `TC11`, `TC22` |
| **Exclusion of clinics with legacy PCs** | No TLS downgrade exceptions; instead provide a **documented upgrade path / managed local TLS gateway** for legacy analyzers so old hardware never touches the public network unencrypted. | `DEC-03`, `TC13`, `TC14` |
| **Non-technical patients cannot verify PDFs** | Provide a plain-language **one-page PDF verification guide** (`docs/A/pdf-verification-guide.md`) and explicit `valid` / `invalid` / `indeterminate` portal responses (never silently claiming `valid`). | `DEC-05`, `TC23`, `TC32` |
| **Research & testing harm (CR13 & lab hygiene)** | Strictly **100% synthetic data** (`SYN-*`), **written role-play only** for AI impersonation (`CR13`, zero real-person deepfakes), isolated `.test` lab network, and mandatory **destruction of lab CA keys** at semester end. | `CR13`, `TC26`, `TC31` |
| **Overclaiming legal authority** | Explicitly disclose the distinction between **technical PDF integrity** and **CCA-licensed statutory digital signatures** in reports and user guidance. | `CR14`, `D4-A05` |
