# Document-Signing Certificate Request (D2-A01)

Submit this public CSR to **Member R** (Online Issuing CA) via PR to `develop`.

| Field | Value |
|---|---|
| **Requester** | Member A |
| **Requested Role** | PDF Document Signing (`report-signer`) |
| **CSR Path** | `deployment/signing/report-signer.csr` |
| **CSR SHA-256** | `185952ca7ae3daedc65305f8c792fc32ea329e7238a922ae612f48d4af32f99e` |
| **Subject** | `C=BD, ST=Dhaka, L=Dhaka, O=Dhrubotara Diagnostics, OU=Report Signing Service, CN=report-signer.dhrubotara.test` |
| **SANs** | `email:signing@dhrubotara.test`, `DNS:report-signer.dhrubotara.test` |
| **Key Algorithm / Size** | RSA-3072 (generated locally; private key is **never** committed or transferred) |
| **Signature Hash** | SHA-384 |
| **Requested Key Usage** | `critical, digitalSignature, nonRepudiation` |
| **Requested EKU** | `emailProtection`, Adobe Authentic Documents (`1.2.840.113583.1.1.5`) — strictly **no** `serverAuth` or `clientAuth` |
| **Expected Output from R** | `pki/public/report-signer.crt` (plus `pki/public/root.crt`, `pki/public/issuing.crt`, and `lifecycle/public/issuing.crl`) |
