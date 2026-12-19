# Reproducible Lab Deployment & Verification Guide (S Contribution — D4-S04)

This guide documents the exact, verified commands to reproduce Member S's isolated lab services (`portal`, `upload-api`, `database`, `tls`, `monitoring`, and `post-quantum`).

## Prerequisites

- Python 3.12+ (verified on Python 3.15.0) with standard library only (no external `pip` packages required).
- OpenSSL CLI (verified on OpenSSL 4.0.3).
- Isolated host-only or internal Docker network (`lab_internal`), `.test` hostnames only, and synthetic data only.

## 1. Prepare Lab Directories and Local Dev PKI Fixtures

```bash
python3 scripts/setup_lab.py
bash tls/setup_local_fixtures.sh
```

- `setup_local_fixtures.sh` generates ECDSA P-384 Root/Issuing CA fixtures, ECDSA P-256 server/branch certificates, and valid/expired CRLs in `tls/fixtures/` (private keys in `deployment/services/keys/`, both gitignored).
- When R's authoritative PKI is merged, replace `--cert`, `--key`, `--ca`, and `--crl` paths with R's issued certificates and `lifecycle/public/issuing.crl`.

## 2. Initialize Synthetic Database

```bash
python3 database/seed_synthetic.py --reset
```

## 3. Start Hardened Services

### Portal (HTTPS + HSTS + HTTP→HTTPS 308 Redirect)
```bash
python3 portal/server.py \
  --host 127.0.0.1 --port 8443 --tls --redirect-port 8080 \
  --https-host portal.dhrubotara.test \
  --cert tls/fixtures/server-portal.pem \
  --key deployment/services/keys/server-portal.key
```

### Upload API (mTLS + Fail-Closed CRL + Branch Identity Mapping)
```bash
python3 upload-api/server.py \
  --host 127.0.0.1 --port 8444 --mtls \
  --cert tls/fixtures/api-upload.pem \
  --key deployment/services/keys/api-upload.key \
  --ca tls/fixtures/ca-chain.pem \
  --crl tls/fixtures/issuing.crl.pem
```

## 4. Run Verification & Monitoring Tools

```bash
# Automated unit & integration tests (S + A)
python3 -m unittest discover -s tests/S -v
python3 -m unittest discover -s tests/A -v

# Certificate & CRL expiry monitor (exits 1 when WARNING/CRITICAL/EXPIRED found)
python3 monitoring/expiry_monitor.py --dir tls/fixtures

# Hybrid PQC TLS 1.3 (X25519MLKEM768) capability & negotiation check
python3 post-quantum/pqc_tls_assessment.py
```

## 5. Containerized Deployment (Optional)

For Docker environments, use [deployment/services/docker-compose.yml](../../deployment/services/docker-compose.yml) on the `lab_internal` (`internal: true`) network:
```bash
docker compose -f deployment/services/docker-compose.yml up -d
```
