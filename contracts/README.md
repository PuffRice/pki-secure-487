# Day 1 integration contracts

R maintains these interfaces. See [Day 1 decisions](../docs/R/decisions.md) and the [certificate policy](../docs/R/certificate-policy.md). The authoritative host is R’s separate integration PC.

## Environment

S records the authoritative integration PC, isolated network, host mappings and service startup order in `deployment/services/`. Each module documents its dependencies and reads local settings from its environment. Suggested settings follow.

| Setting | Example or meaning |
|---|---|
| PORTAL_URL | `https://portal.dhrubotara.test` |
| UPLOAD_URL | `https://api.dhrubotara.test/v1/uploads` |
| TRUST_ROOT | Local path to R’s public root certificate |
| CERT_CHAIN | Local path to the service or client certificate followed by its issuer |
| PRIVATE_KEY | Local path to that identity’s private key |
| CRL_PATH | Local path to the current issuing CA revocation list |

Use separate identities per role. Keep local settings outside Git. Repeat fixture-based checks on the chosen machine with fresh locally generated keys and matching certificates. Keep the offline root separate.

## Certificate exchange

S supplies server and branch requests on Day 1. A supplies the signing request on Day 2. Submit public PEM-encoded CSRs as `deployment/services/<id>.csr` or `deployment/signing/<id>.csr` with the requested role, subject, DNS names or branch identifier and requester in the PR. Use unique IDs such as `branch-01`.

R checks approved profiles and returns public files in `pki/public/` as `root.crt`, `issuing.crt` and `<id>.crt`. R publishes the CRL at `lifecycle/public/issuing.crl`. Consumers confirm identity and chain before integration. Agree on certificate lifetimes, identity fields and revocation failure handling with the team. Never transfer private keys.

## Branch upload

A builds the initial endpoint and S integrates mTLS. Proposed request to `POST /v1/uploads` with `Content-Type: application/json` follows.

```json
{"report_id":"REP-001","patient_id":"SYN-001","results":[{"test":"example","value":"12","unit":"mg/L"}]}
```

Require nonempty string IDs and at least one result with string fields as shown. S derives the branch from the authenticated certificate and stores it with the report. Reject client-supplied branch identity. Return 201 with `{"report_id":"REP-001","status":"accepted"}` after storage, 400 for invalid input, 403 for an authenticated but unauthorized branch and 409 for duplicate report IDs. TLS rejection can occur before HTTP. A documents schema and reset steps for synthetic fixtures.

## PDF signing and verification

A documents the chosen invocation and dependencies in `report-signing/`. S supplies the stored report JSON above to the generator. The signer consumes the resulting PDF and returns a separate signed PDF for the portal. Use the report ID to correlate artifacts. Keep key access inside the signer.

The verifier consumes the signed PDF, public chain and revocation data. Return a status of `valid`, `invalid` or `indeterminate` with a reason. Only publish verified output. Preserve the original on failure and report the error to the caller. Confirm signer identity, timestamp policy and unavailable revocation behavior during D1-A07.

The existing `pki/requests/` files from S are public Day 1 requests for review. S must generate a separate API request and refresh all identities on the authoritative lab machines. Follow [CSR instructions](../deployment/pki/README.md). A uses an organization signer and a lab timestamp authority. A owns TSA details. S must enforce the 15-minute revocation limit before accepting uploads. Keep the API’s simulated header mode restricted to local scaffolding.

## Candidate integration contract

Use [the operator runbook](../deployment/pki/operations.md) for the current filenames. The approved roles are portal, api, branch01 through branch03, document and tsa. Refresh a 15-minute CRL every five minutes. The signer and TSA use independent keys. The signing host provides a matched REPORT.signed.pdf and REPORT.signed.pdf.tsr. The portal looks up the existing report, checks its signed ID, CMS, CRL and timestamp, and returns the database attribution with the verification result. No portal signing key is needed. Approvals and certificates used by tests are disposable.
