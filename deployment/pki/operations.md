# Integration PC runbook

[Hyper-V, CachyOS and Tailscale deployment and acceptance tests](../../DEPLOYMENT.md)

The demonstration uses synthetic records on an internal or host-only network. Never bridge the lab, import a root onto the host, transfer private keys between roles, or use the disposable rehearsal chain. Keep UTC clocks aligned. Take clean snapshots before initialization. Commands assume a Linux checkout at ~/project, Python 3.12 or newer, OpenSSL 3 or 4 and a private role account. Run commands at the repository root.

## Setup and custody

Stage dependencies on a connected machine matching the target Python and CPU before isolation. Run `python3 -m pip download --only-binary=:all: -r pki/requirements.txt -d wheels` outside the submission tree and transfer the reviewed wheels to /media/wheels. On the issuer, endpoint and reviewer hosts use

```sh
umask 077
python3 -m venv .venv
. .venv/bin/activate
python -m pip install --no-index --find-links /media/wheels -r pki/requirements.txt
```

Complete the [Day 1 ceremony](README.md) first. Keep the root off after issuing the intermediate. The online issuer uses the same encrypted key and certificate under ~/ca-state. The leaf registry is independent of the root’s OpenSSL database. Use the Python issuer exclusively for leaves. Running OpenSSL CA directly would leave the leaf registry and CRL incomplete.

## Roles and enrollment

On each separate role host run exactly one corresponding command. Every command requires a new directory. For renewal choose a fresh directory name. The machine running the service retains its own key under a 0700 directory, with file mode 0600. Use an encrypted guest volume. The helper leaves service keys available to their own account for unattended use.

```sh
python pki/request.py portal ~/portal-state
python pki/request.py api ~/api-state
python pki/request.py branch01 ~/branch-state
python pki/request.py document ~/document-state
python pki/request.py tsa ~/tsa-state
```

Before the root ceremony the managing director generates an encrypted approval key on a separate device with `python approval-workflow/review.py managing-director enroll --out managing-director.pub`. Only the two IT officers administer services and operate the CA. Use separate named operating-system accounts. Management confirms sensitive actions without access to the issuer credentials. Confirm each public file SHA-256 and identity in person or by callback to an existing registered number. The issuing officer creates `~/ca-state/reviewers` at mode 0700 and installs only the confirmed managing-director.pub with mode 0400. Restrict changes to enrollment and preserve a separate record of each pin. Use a reviewer independent of the requester. R must never hold the reviewer private keys.

## Issuance and renewal

The example uses the managing director as the independent approver for the organization’s document service. The reviewer independently checks the owner, role, ticket, issuer fingerprint and CSR file hash with the requester over the registered channel. Compare the digest on both machines. Only a CSR, public certificates, signed decision and request metadata cross this boundary. Use fresh file names for each decision. The reviewer runs

```sh
python approval-workflow/review.py managing-director issue --issuer issuing.crt --role document --file document.csr --out decision.json
```

The IT officer checks the requester and the printed digest again, then runs within 15 minutes

```sh
python pki/manage.py issue --role document --file document.csr --approval decision.json
python pki/manage.py audit --role document --file ~/ca-state/public/document.crt
python pki/manage.py status
```

For routine registered TLS or branch issue and renewal use `python pki/manage.py issue --role portal --file portal.csr --operator` and confirm the printed details. For urgent actions add `--urgent` on both the director’s and IT officer’s commands. Document and TSA actions always require director authorization. An identity outside the closed registry is refused. Approve a registry change separately before enrollment. The director approves a sensitive operation, never a patient result.

Use the role names above. For other enrolled branch devices substitute branch02 or branch03 on their own hosts. The extra fixture identities are for tests only. Replace document in both commands and use the correct independent reviewer. The new certificate appears at ~/ca-state/public/ROLE.crt. Check the serial, public key, lifetime, usage and purpose on the destination. Build the TLS full chain using `cat portal.crt issuing.crt > portal-chain.crt`, repeating for API and branch. Do not send the root in the TLS handshake. The lab trust bundle chain.crt contains issuer and root. Only the verified root is the trust anchor.

For renewal replace `issue` by `renew` on both machines and add `--serial HEX` using the exact registry serial. Supply the new CSR. Renewal changes the key, revokes the old serial and updates the CRL immediately. Schedule the service restart and replacement in one maintenance window. A gap can cause temporary rejection. Never restore the old certificate to bypass revocation.

## Revocation and distribution

For an urgent call isolate the suspect host and preserve the ticket immediately. Do not approve based on a message or voice alone. The director and IT officer use the same serial and reason. Example for an urgent branch incident

```sh
python approval-workflow/review.py managing-director revoke --urgent --issuer issuing.crt --role branch01 --serial HEX --reason key_compromise --out revoke.json
python pki/manage.py revoke --urgent --role branch01 --serial HEX --reason key_compromise --approval revoke.json
```

Use `cessation_of_operation` for decommissioning. A revoked file can still be present in public output. Always check the signed list. On the issuer run `python pki/manage.py watch` in a supervised, locked console. Enter the passphrase privately. It writes a fresh signed list immediately and every 300 seconds. Stop the process before key maintenance. The process retains unlock material in memory. Never save it in an environment file.

Expose only ~/ca-state/public on a read-only internal share at /media/ca-public. Never share its parent. On API and portal hosts pin issuing.crt from the ceremony and run

```sh
python lifecycle/distribute.py /media/ca-public/issuing.crl pki/public/issuing.crt lifecycle/public/issuing.crl --watch
```

The client polls once a minute, checks the signature and 15-minute lifetime and rejects rollback. It replaces the cached file atomically. On link loss the last signed list expires within 15 minutes. Alert staff and retain pending synthetic records for controlled resubmission. The API checks for changed lists at each handshake. Use a directory mount for live updates. Compose is for disposable fixtures only.

## Service and signing path

Copy only public role certificates to pki/public on the respective lab servers. On the isolated head-office service host use the same database path for both processes. Use the isolated interface address in place of 127.0.0.1 for separate clients. Configure .test DNS or hosts on the clients. Use the verified API and portal full chains.

```sh
python database/seed_synthetic.py
python upload-api/server.py --host 127.0.0.1 --port 8444 --mtls --cert api-chain.crt --key ~/api-state/api.key --ca pki/public/chain.crt --crl lifecycle/public/issuing.crl
python portal/server.py --host 127.0.0.1 --port 8443 --tls --redirect-port 8080 --cert portal-chain.crt --key ~/portal-state/portal.key --db database/dhrubotara_lab.db
```

Use separate terminals and role accounts with access only to their own keys and authorized shared data. The portal is a lab status lookup. Do not expose the prototype to real patient traffic. After an authenticated upload, export the authorized report JSON from the database to the isolated signing service after the pathologist approves the result in the LIS. For instance, with an actual synthetic report ID

```sh
python -c 'import json,sys;sys.path.insert(0,"database");import db
with db.get_connection() as c: print(json.dumps(db.get_report(c,"REP-001")))' > report.json
python report-signing/generate_report.py --input report.json --output draft.pdf
python report-signing/sign_report.py --input draft.pdf --output REP-001.signed.pdf --cert pki/public/document.crt --key ~/document-state/document.key --chain pki/public/issuing.crt
python report-signing/timestamp.py query REP-001.signed.pdf request.tsq
```

Transfer only request.tsq to the timestamp service. Place its public tsa.crt beside its local tsa.key under ~/tsa-state. Check the lab clock and run `python report-signing/timestamp.py respond request.tsq REP-001.signed.pdf.tsr`. Return the receipt to the signer. With both files in a staging directory, run `python report-signing/verifier.py REP-001 --directory .`. Release both files to report-signing/signed on the portal only on exit 0. Use the report ID actually uploaded. The status route is /api/reports/REP-001. A missing, mismatched or revoked receipt blocks a valid result. The handoff is manual.

## Audit, recovery and handover

Record the latest checkpoint from `python pki/manage.py status` on an independent reviewer machine after each material change. The reviewer copies the head alone into a file named pin.txt. For a read-only audit, transfer a consistent copy of the registry under a 0700 directory and run `python transparency/check.py snapshot pin.txt`. Review every denial and ALERT. Use `python pki/manage.py status --checkpoint pin.txt` before releasing files. Audit every observed leaf against its expected role. Unobserved signing outside this workflow requires independent discovery.

On failure stop issuance. Preserve the original state. Check the sequence of issue, revoke, CRL and publication events against the independent checkpoint. The log and published files are separate writes. Reconcile interrupted renewals and republish the current list before resuming. Never discard a denial, truncate an event, or lower a CRL number. See the [recovery plan](../../docs/R/key-management.md).
