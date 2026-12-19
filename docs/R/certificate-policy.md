# Dhrubotara lab certificate policy

Integration policy for CR4, 19 December 2026. Applies only to synthetic services in the isolated lab on R’s integration PC. R reported team agreement on the profiles below. This is a private hierarchy with no public trust.

| Profile | Key | Lifetime | Critical constraints and key usage | Extended key usage and identity |
|---|---|---|---|---|
| Offline root | EC P-384 | 1,825 days | CA, path length 1, keyCertSign and cRLSign | No EKU. Dhrubotara Lab Offline Root CA |
| Online issuer | EC P-384 | 730 days | CA, path length 0, keyCertSign and cRLSign | No EKU. Dhrubotara Lab Issuing CA |
| Portal and API | Separate EC P-256 keys | 90 days | Non-CA, digitalSignature | serverAuth only. One exact DNS SAN per service, portal.dhrubotara.test or api.dhrubotara.test |
| Branch device | EC P-256 per device | 90 days | Non-CA, digitalSignature | clientAuth only. Exact DNS SAN and CN from branch-01.dhrubotara.test through branch-03.dhrubotara.test |
| Report signer | RSA-3072 | 365 days | Non-CA, digitalSignature | documentSigning only (1.3.6.1.5.5.7.3.36). Dhrubotara Diagnostics Report Signing |
| Timestamp authority | RSA-3072 | 365 days | Non-CA, digitalSignature | Critical timeStamping only. Dhrubotara Lab Timestamp Authority |

## Why these limits

The disconnected root anchors one intermediate tier. A five-year window reduces disruptive trust redistribution. The more exposed issuer rotates sooner and cannot create another valid intermediate tier. P-384 and ECDSA with SHA-384 protect the longer-lived CA signatures. CA keys never authenticate a web service or sign a report.

P-256 reduces endpoint signing cost. TLS ephemeral key agreement needs a signing key, with no static key transport. Short device and service lifetimes limit stale credentials while keeping renewal practical for two operators. Separate keys and purposes limit cross-service impact. A verifier must check role, chain, time, revocation and exact identity. S maps the certificate identity to an active registered device independently of submitted JSON.

RSA-3072 supports the planned PDF toolchain. A yearly rotation reduces signing-service changes while leaving a defined replacement point. The organization attests to a report. Individual clinician attribution needs separate records. IT operates a separate timestamp authority. The TSA signs a digest of the final PDF with a restricted timeStamping key. The lab clock and key remain local trust dependencies. Reader interoperability needs human confirmation. No email or TLS purpose is granted to the PDF key.

## Approval and custody

The issuing IT officer checks the request signature, key parameters, approved name, asset owner, role, request hash and requested lifetime. Reject unknown names, extra identities, CA requests from endpoints, incompatible purposes or requests exceeding the parent's remaining validity. Use `pki/ca.cnf` for the CA pair and `pki/profiles.py` for leaf issuance. Never copy requester extensions. The root signs only the approved issuer. Only that issuer signs endpoints.

The two IT officers administer the system. A named officer confirms routine registered service and branch actions. The managing director independently approves CA enrollment, signer and TSA actions, urgent requests and registry changes. For sensitive decisions the director confirms the requester, role and SHA-256 request hash through a pre-registered independent channel. Log the confirmation, time and outcome before proceeding. Refuse unverifiable requests even under pressure. The Day 1 script checks recorded inputs. Human verification remains necessary.

Keep keys local to the role account. Use separate encrypted CA keys, private directories at 0700 and key files at 0600. Protect offline CA backups and their unlock material separately. Recover state only after checking the latest serial and revocation history. Renew with fresh keys. On compromise stop affected use, log, revoke where possible, notify, replace and retest. Replace a compromised root in each lab trust store. Remove lab trust and destroy keys at project end.

Profile references are [RFC 5280 §§4.2 and 6](https://www.rfc-editor.org/rfc/rfc5280) and [RFC 9336 §3](https://www.rfc-editor.org/rfc/rfc9336#section-3). Lifetimes are local risk decisions.

## Revocation authority

The candidate classifies revocation as sensitive because taking a device out of service can interrupt clinical work. The IT officer can isolate a suspect device immediately while seeking the director’s authorization. An urgent message alone never authorizes CA action. Management should confirm this classification at commissioning.
