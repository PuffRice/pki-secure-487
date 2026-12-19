# Dhrubotara Diagnostics

[Hyper-V, CachyOS and Tailscale deployment and acceptance tests](DEPLOYMENT.md)

CSE487 lab for PKI, branch uploads, patient access and signed reports. This initial scaffold defines where to work and how to integrate. See the [task plan](final-task-plan.md) for milestones and test assignments.

## Where to work

R maintains the stable release on `main` and integrates pull requests on `develop`.

| Owner | Branch | Paths |
|---|---|---|
| R | `feature/pki-lifecycle` | `pki/`, `lifecycle/`, `approval-workflow/`, `deployment/pki/`, `contracts/`, `.github/`, root files and `docs/final/` |
| R | `feature/transparency` | `transparency/` |
| A | `feature/signing-analysis` | `report-signing/`, `deployment/signing/`, Day 1 API and database |
| S | `feature/secure-services` | `portal/`, `tls/`, `monitoring/`, `deployment/services/`, API and database after handover |
| S | `feature/post-quantum` | `post-quantum/` |

Each member owns their letter under `tests/`, `evidence/`, `docs/` and `presentation/`. Keep dependency manifests with each module. Replace empty directory markers as files arrive.

## First checkout and daily integration

From a clone, substitute your branch for the example below. Use `git switch feature/secure-services` if it already exists locally.

```sh
git fetch origin
git switch --track origin/feature/secure-services
git merge origin/develop
```

1. Review the [integration contracts](contracts/README.md). Record team decisions in the PR and ask R to update shared files.
2. At midday and end of day, commit owned changes, fetch origin and merge `origin/develop` into your branch. Resolve conflicts with the owner. Never force-push shared branches.
3. Check `git diff --cached` before each commit. Push with `git push origin HEAD` and open a PR targeting **develop**. Include task IDs, setup commands, checks run, evidence IDs and unresolved issues. R reviews and merges.
4. On Day 1 A includes schema setup, synthetic fixtures and an upload example in the handover PR. After R merges it, S syncs and takes exclusive ownership of `upload-api/` and `database/`. A retains signing. S calls the signing interface without editing A’s module.

## Lab records

Use synthetic data and isolated lab hosts only. Keep private keys, credentials, live CA state, raw captures and confidential Form C outside Git. Review file contents even when Git allows the extension.

Save sanitized evidence under your letter with unique IDs such as `E-R-01`. Record the SHA-256 digest, path, observed result and test ID in your test register. Preserve failed runs and retests. Maintain individual build, resource, contribution and reflection logs and declare AI assistance in Form B.

## Day 1 integration

See [R’s decision record](docs/R/decisions.md), [certificate policy](docs/R/certificate-policy.md),
[CA setup](deployment/pki/README.md) and [API handover](upload-api/HANDOVER.md).
The lab uses synthetic records and isolated networking. The current HTTP endpoints
are scaffolds. Keep them on loopback until TLS and branch authentication are ready.

Run these commands in a fresh checkout with Python 3.12+ for the Day 1 portal and API checks.

```sh
python3 scripts/setup_lab.py
python3 -m unittest discover -s tests/S -v
python3 -m unittest discover -s tests/A -v
python3 portal/server.py --host 127.0.0.1 --port 8080
```

Open http://127.0.0.1:8080/ inside the lab. See [S’s build log](docs/S/build-log.md)
for the inventory, stakeholder and attack-tree work. S’s evidence register hashes the
original README at commit 9fa9d95. Use that revision when checking its first entry.

## Release candidate

Start with the [CA ceremony](deployment/pki/README.md) and [operator runbook](deployment/pki/operations.md).
Read the [16-section report](docs/final/report.md), [coverage review](docs/final/coverage.md) and [rehearsal results](evidence/R/candidate).
This candidate is for synthetic lab testing. Authoritative VM commissioning and witnessed acceptance remain open.

For local regression in a clean disposable checkout, install the pinned dependency in a virtual environment and run each suite separately.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r pki/requirements.txt
python tests/R/rehearse.py
python -m unittest discover -s tests/A -v
bash tls/setup_local_fixtures.sh
python -m unittest discover -s tests/S -v
python tests/R/scan.py
```

Never use these temporary fixtures for deployment. Regenerate them before a run if the 15-minute list has expired.
