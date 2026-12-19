# Dhrubotara lab certificate policy

Day 1 draft for CR4, 16 December 2026. Applies only to synthetic services in the isolated lab on R’s integration PC. R reported team agreement on the profiles below. This is a private hierarchy with no public trust.

| Profile | Key | Lifetime | Critical constraints and key usage | Extended key usage and identity |
|---|---|---|---|---|
| Offline root | EC P-384 | 1,825 days | CA, path length 1, keyCertSign and cRLSign | No EKU. Dhrubotara Lab Offline Root CA |
| Online issuer | EC P-384 | 730 days | CA, path length 0, keyCertSign and cRLSign | No EKU. Dhrubotara Lab Issuing CA |
| Portal and API | Separate EC P-256 keys | 90 days | Non-CA, digitalSignature | serverAuth only. One exact DNS SAN per service, portal.dhrubotara.test or api.dhrubotara.test |
| Branch device | EC P-256 per device | 90 days | Non-CA, digitalSignature | clientAuth only. First registered SAN and CN are branch-01.dhrubotara.test |
| Report signer | RSA-3072 | 365 days | Non-CA, digitalSignature | documentSigning only (1.3.6.1.5.5.7.3.36). Dhrubotara Diagnostics Report Signing |

## Why these limits

The disconnected root anchors one intermediate tier. A five-year window reduces disruptive trust redistribution. The more exposed issuer rotates sooner and cannot create another valid intermediate tier. P-384 and ECDSA with SHA-384 protect the longer-lived CA signatures. CA keys never authenticate a web service or sign a report.

P-256 reduces endpoint signing cost. TLS ephemeral key agreement needs a signing key, with no static key transport. Short device and service lifetimes limit stale credentials while keeping renewal practical for two operators. Separate keys and purposes limit cross-service impact. A verifier must check role, chain, time, revocation and exact identity. S maps the certificate identity to an active registered device independently of submitted JSON.

RSA-3072 supports the planned PDF toolchain. A yearly rotation reduces signing-service changes while leaving a defined replacement point. The organization attests to a report. Individual clinician attribution needs separate records. A verifies reader compatibility and implements lab timestamping with a distinct TSA identity. TSA profile details await A. No email or TLS purpose is granted to the PDF key.

## Approval and custody

R checks the request signature, key parameters, approved name, asset owner, role, request hash and requested lifetime. Reject unknown names, extra identities, CA requests from endpoints, incompatible purposes or requests exceeding the parent's remaining validity. Select extensions from the reviewed profile in `pki/ca.cnf`. Never copy requester extensions. The root signs only the approved issuer. Only that issuer signs endpoints.

R records routine approvals. For CA and signing requests, changes to identity or privileges, urgent reissues and other sensitive actions, a different member confirms the requester, role and SHA-256 request hash through a pre-registered independent channel. Log the confirmation, time and outcome before proceeding. Refuse unverifiable requests even under pressure. The Day 1 script checks recorded inputs. Human verification remains necessary.

Keep keys local to the role account. Use separate encrypted CA keys, private directories at 0700 and key files at 0600. Protect offline CA backups and their unlock material separately. Recover state only after checking the latest serial and revocation history. Renew with fresh keys. On compromise stop affected use, log, revoke where possible, notify, replace and retest. Replace a compromised root in each lab trust store. Remove lab trust and destroy keys at project end.

Profile references are [RFC 5280 §§4.2 and 6](https://www.rfc-editor.org/rfc/rfc5280) and [RFC 9336 §3](https://www.rfc-editor.org/rfc/rfc9336#section-3). Lifetimes are local risk decisions.
