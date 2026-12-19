# Signing identity

The archived request in `retired-request.csr` is ineligible for issuance. It requests email protection and a different organization. Its actual file SHA-256 is `ea05d8a69648225f1dcebe9bac8354d1296ce06b5b7833686bd755b826b31855`. Do not approve or reuse it.

On the signing host use `python pki/request.py document ~/document-state`. On the separate timestamp service use `python pki/request.py tsa ~/tsa-state`. Check the printed digest independently. Only the public CSR leaves each host. Request digitalSignature and the single purpose in the [policy](../../docs/R/certificate-policy.md). The [operator procedure](../pki/operations.md) covers issuance and verification.
