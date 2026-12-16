# R’s Day 1 build and evidence log

## 15 December 2026

D1-R02. R used Codex to initialize the shared scaffold, branch workflow and draft integration contracts. PR #1 established develop. The later work on main diverged before that scaffold.

## 16 December 2026

- D1-R01. R reported instructor approval and team agreement on the [six decisions](decisions.md). A retains the detailed lab TSA design. R’s separate PC has no remote connection to this workspace.
- D1-R02. Integrated main through 5a8a7bf into R’s branch. Reconciled the README and ignore patterns. After the PR merges, S owns the API and database. Python 3.14.10 unittest discovery in tests/A and tests/S passed 9 and 3 tests respectively. These are scaffold checks.
- D1-R03. Drafted [profiles](certificate-policy.md) and OpenSSL configuration. Reviewed S’s two requests. The portal request does not cover the separate API. No endpoint was signed.
- D1-R04–06. Codex ran a disposable rehearsal using QEMU 11.1.4, KVM, Linux 6.18 and OpenSSL 4.1.0. No VM had a network adapter. Fixture passphrases were generated inside guests for this rehearsal only. The A confirmation input was simulated. No teammate approval of a real CSR is implied.
- The first request boot stopped before key generation because the project was mounted directly at the filesystem root. The corrected guest used /opt/project. The issuer generated its request at 04:08:59 UTC. Repeat initialization was refused. Only public material went to the disconnected root.
- Root use, 04:09:03 UTC. The disposable offline VM rejected the wrong approval digest, initialized one P-384 root, signed one P-384 issuer, verified it and powered down. At 04:09:07 UTC the issuer rejected an incorrect root pin, matched the approved chain to its key and powered down. The root lived in guest RAM and the temporary issuer volume was removed.
- D1-R06. A separate OpenSSL process checked the exported public files against the pinned root with no system trust changes. It accepted the chain and rejected the issuer without a trust anchor. A temporary publication directory reproduced the bundle and refused replacement. The [rehearsal evidence](../../evidence/R/register.csv) is for engineering review only. Never deploy these certificates.
- D1-R07. Captured sanitized output and file hashes. For repeat checks run `sha256sum -c evidence/R/SHA256SUMS` from the repository root. Follow [the ceremony](../../deployment/pki/README.md) on the authoritative PC with fresh keys and private prompts. Record each root use, actual backup custody, client output and new evidence IDs. TC01 and TC02 still require human verification on that lab.

## Resources and AI declaration input

R supplied scope, host selection and team decisions. Codex assisted with the scaffold, Git integration, policy draft, shell scripts, VM rehearsal, tests, A4 entries and build record. Automated checks covered signature validation, matching keys, file permissions, chain constraints, rejection paths, hash consistency and scaffold tests. R must independently review the work and record actual checks for A’s Form B consolidation. No personal reflection is asserted.

Sources include the project specification §§6.3–6.4 and CR4, task plan §§3 and 7, A’s architecture proposal, S’s public requests, RFC 5280 and RFC 9336. OpenSSL verification covers the test hierarchy only. It does not establish PDF reader compatibility or deployed TLS behavior.
