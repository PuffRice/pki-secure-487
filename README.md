# Dhrubotara Diagnostics — PKI and Secure Communication

This lab repository implements a private PKI and secure branch-upload prototype for the
fictional Dhrubotara Diagnostics network. All host names use `.test`, all patient records
are synthetic, and all test traffic stays on an isolated lab network.

## Day 1 S scope

- Lab and client foundation
- Minimal patient portal
- S-owned A1 and A2 analysis documents
- Server and branch ECDSA P-256 key pairs and public CSRs
- Build and integration instructions
- Portal and forged-report attack trees

## Quick start

```bash
python3 --version
python3 scripts/setup_lab.py
python3 portal/server.py --host 127.0.0.1 --port 8080
python3 -m unittest discover -s tests/S -v
```

Open `http://127.0.0.1:8080/` in a lab-only browser. This HTTP listener is intentionally
for Day 1 scaffolding; Day 2 replaces it with HTTPS and HSTS.

## Repository boundaries

R owns PKI and lifecycle work, A owns signing and the initial API/database handover, and S
owns `portal/`, `tls/`, `monitoring/`, `post-quantum/`, `deployment/services/`, `docs/S/`,
`evidence/S/`, and `tests/S/`. Private keys must never be committed.
