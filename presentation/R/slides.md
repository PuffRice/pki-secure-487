---
title: "Who can issue a trusted lab report?"
subtitle: "Dhrubotara Diagnostics"
author: "Member R • CSE487"
---

# A report crosses two trust boundaries

- A branch device sends the result to head office. Its certificate identifies the device.
- A doctor receives a forwarded PDF. The organization’s signature authenticates the document.
- The lab timestamp authority signs a digest of the final file.

::: notes
Ask what remains after the browser closes. Explain why the PDF needs its own signature. A separate receipt accompanies the final bytes.
:::

# Who controls issuance?

| Role | Responsibility |
|---|---|
| Offline root | Signs the issuer and powers down. |
| Managing director | Confirms sensitive requests through a registered channel. |
| Two IT officers | Operate the CA and manage routine credentials. |
| Auditor | Compares issued certificates with policy and a saved checkpoint. |

# What happens when a key is lost?

- Staff isolate the device and confirm its serial.
- The issuer revokes the certificate and publishes a signed list.
- The API checks the list at each new connection. Uploads stop if it becomes stale.

::: notes
The issuer refreshes every five minutes. The list is valid for 15 minutes. Explain why link failure can delay an upload and how clinical staff escalate urgent cases.
:::

# The audit caught an extra day

The portal policy allows 90 days.

A disposable issuer signed a 91-day certificate. The auditor flagged the excess lifetime even though the issuer’s signature was valid.

::: notes
Show TC27 and TC28. Explain the importance of independent checkpoints for detecting a truncated journal in TC29. A privileged administrator can rewrite history after the latest retained checkpoint.
:::

# What the rehearsal demonstrated

- A synthetic upload reached the right branch record.
- The portal verified its PDF and timestamp.
- The API rejected the revoked branch on the next connection.
- The portal rejected a receipt from the revoked timestamp authority.

::: notes
Show TC32 from the rehearsal output. These are disposable results. The final lab still needs witnessed evidence.
:::

# Decisions before clinical use

- Repeat the checks on the designated machines.
- Verify recovery from an offline backup.
- Confirm patient access controls and legal requirements for external signatures.

::: notes
Invite questions about operational cost and how rural branches handle a prolonged outage. Hand over to the next speaker.
:::
