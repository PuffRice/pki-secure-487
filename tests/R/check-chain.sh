#!/bin/sh
# Only the nominated lab root is trusted. The OS trust store stays unchanged.
set -eu
[ "$#" = 2 ] || { echo 'Usage: check-chain.sh PUBLIC_DIR VERIFIED_ROOT_FILE_SHA256' >&2; exit 2; }
cd "$1"
[ "$(sha256sum root.crt | cut -d ' ' -f1)" = "$2" ] || { echo 'Unrecognized root'; exit 1; }
for cert in root.crt issuing.crt; do
    openssl x509 -in "$cert" -noout -subject -issuer -serial -dates -sha256 -fingerprint \
        -ext basicConstraints,keyUsage,extendedKeyUsage
    openssl x509 -in "$cert" -text -noout | grep -E 'Signature Algorithm:|ASN1 OID:'
    echo 'CA EKU must be absent'
    if openssl x509 -in "$cert" -noout -text | grep -q 'Extended Key Usage'; then exit 1; fi
    openssl x509 -in "$cert" -noout -text | grep -q 'ASN1 OID: secp384r1'
    openssl x509 -in "$cert" -noout -text | grep -q 'Signature Algorithm: ecdsa-with-SHA384'
    openssl x509 -in "$cert" -noout -ext keyUsage | grep -q 'Certificate Sign, CRL Sign'
done
openssl x509 -in root.crt -noout -ext basicConstraints | grep -q 'CA:TRUE, pathlen:1'
openssl x509 -in issuing.crt -noout -ext basicConstraints | grep -q 'CA:TRUE, pathlen:0'
cat issuing.crt root.crt | cmp - chain.crt
openssl verify -x509_strict -check_ss_sig -show_chain -trusted root.crt root.crt issuing.crt
if result=$(openssl verify -no-CApath -no-CAfile -no-CAstore issuing.crt 2>&1); then
    echo 'Unexpected trust without the lab root' >&2
    exit 1
else
    echo "$result"
    echo "$result" | grep -q 'error 20 at 0 depth'
    echo 'Issuer rejected without trust anchor as expected'
fi
