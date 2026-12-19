# Key custody and compromise response

| Material | Location and authorized reader | Backup and recovery | Rotation or compromise |
|---|---|---|---|
| Offline root P-384 | Disconnected VM, an IT officer during witnessed ceremonies, encrypted key | Encrypted offline state including index and serials. Store passphrase separately. Restore disconnected under dual control. | Five years. On suspected loss of control stop all trust, remove the anchor and rebuild every tier. |
| Issuer P-384 | Online issuing VM, designated issuing officer only, encrypted key | Offline encrypted snapshot of key, certificates, ledger and reviewer pins after changes. Reconcile against independent head. | Two years. Isolate issuer, distrust it in clients, return to the root for replacement and a CA revocation record, redistribute trust and replace leaves. |
| Portal and API P-256 | Distinct service accounts, one local key each | Regenerate on replacement host. No shared backup of service keys. | 90 days. Remove suspect instance, revoke its serial, deploy fresh chain and recheck hostname and TLS. |
| Branch P-256 | One device account per registered branch | Disable mapping and reenroll on replacement hardware. | 90 days. Suspend device immediately, revoke, inspect its uploads and verify old key rejection. |
| PDF RSA-3072 | Organization signing account on the signing host | Regenerate. Preserve signed evidence and public verification data. | One year. Stop releases, flag affected reports, notify relying parties and revalidate before reissuing. |
| Timestamp RSA-3072 | Separate TSA account and local serial state | Protect clock and serial history. Reissue a fresh key after loss. | One year. Quarantine affected receipts and recheck the incident window. A new stamp cannot prove an earlier date. |
| Reviewer Ed25519 | managing director only, encrypted reviewer key | Re-enroll independently after loss. Retain old public pins and approval history. | Replace on role change or suspicion. Remove the old pin immediately and investigate recent approvals. |
| Ledger checkpoints | Reviewer offline storage | Keep dated copies independently of CA state. | Compare after each ceremony and after restore. Investigate any missing prefix. |

## First response

1. Record the UTC time, reporter, affected role, serial, last known good checkpoint and incident owner. Preserve sanitized logs. Keep report contents and secrets out of tickets.
2. Isolate the service or device immediately. Confirm the request through a registered callback. Use the director’s separate authorization for urgent requests. Keep the device isolated if the director cannot be reached.
3. The IT officer revokes the confirmed serial, publishes a signed list and measures time to rejection on a separate client. Escalate if any verifier accepts after 15 minutes. For a compromised CA explicitly remove trust before relying on replacement certificates. The leaf CRL alone cannot revoke the root.
4. Notify branch leads, affected clinicians, management and the privacy lead through known channels. The privacy lead and counsel determine notification duties and preserve evidence. Reissue fresh credentials, verify a known-good operation and record a failed old-credential attempt.
5. Before closure, reconcile the register, signed decisions, CRL, backups and retained heads. A reviewer records the recovery test and any lost transactions. Remove trust and destroy lab keys at term end.

## Backup acceptance

On the actual PC inspect ownership and modes with `stat -c '%a %U %n' ~/ca-state ~/ca-state/private ~/ca-state/private/ca.key`. Expect 700, 700 and 600 under the role owner. Document removable media custody without secrets. Restore to a disconnected clone, compare its issuer fingerprint and external checkpoint, then shut down and remove the clone. No backup custody or restore test is claimed by the automated rehearsal.
