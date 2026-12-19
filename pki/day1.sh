#!/bin/sh
# Run each role on its own VM. No key or passphrase arguments.
set -eu
umask 077
base=$(CDPATH='' cd "$(dirname "$0")" && pwd -P)
config=$base/ca.cnf
state=$HOME/ca-state
org='/C=BD/O=Dhrubotara Diagnostics Lab'
issuer='Dhrubotara Lab Issuing CA'
die() { echo "$*" >&2; exit 1; }
digest() { sha256sum "$1" | cut -d ' ' -f1; }
audit() { printf '%s %s %s\n' "$(date -u +%FT%TZ)" "$(id -un)" "$*" >> "$state/operations.txt"; }

initialize() {
    case "$state/" in "${base%/*}/"*) die 'Use a dedicated VM account' ;; esac
    mkdir "$state" || die 'Existing CA state. Stop and review before any retry.'
    cd "$state"
    mkdir private newcerts public
    : > index.txt
    echo 1000 > serial
    echo 1000 > crlnumber
    echo "$1" > role
    audit "begin $1 initialization"
    openssl genpkey -algorithm EC -pkeyopt ec_paramgen_curve:secp384r1 \
        -aes-256-cbc -out private/ca.key
    chmod 600 private/ca.key
}
check_csr() {
    [ "$(digest "$1")" = "$2" ] || die 'CSR hash differs from approved request'
    openssl req -in "$1" -verify -noout > verify.txt 2>&1 || die 'Invalid CSR'
    grep -qi 'verify OK' verify.txt || die 'Invalid CSR signature'
    openssl req -in "$1" -subject -nameopt RFC2253 -noout > subject.txt
    [ "$(sed 's/^subject= *//' subject.txt)" = "CN=$issuer,O=Dhrubotara Diagnostics Lab,C=BD" ] || die 'Unexpected issuing identity'
    openssl req -in "$1" -pubkey -noout > requested.pub
    openssl pkey -pubin -in requested.pub -text -noout > curve.txt
    grep -qx 'ASN1 OID: secp384r1' curve.txt || die 'Issuer must use P-384'
}
case "${1:-}" in
request)
    initialize issuing
    openssl req -config "$config" -new -sha384 -key private/ca.key \
        -subj "$org/CN=$issuer" -out public/issuing.csr
    audit "created issuing request $(digest public/issuing.csr)"
    sha256sum public/issuing.csr
    ;;
root)
    [ "$#" = 4 ] || die 'root ABSOLUTE_CSR_PATH APPROVED_SHA256 ABSOLUTE_SIGNATURE_PATH'
    case "$2" in /*) ;; *) die 'Use an absolute CSR path' ;; esac
    case "$4" in /*) ;; *) die 'Absolute authorization signature path required' ;; esac
    [ ! -e "$state" ] || die 'CA already initialized'
    work=$(mktemp -d)
    trap 'rm -rf "$work"' EXIT
    cp "$2" "$work/issuing.csr"
    cd "$work"
    check_csr issuing.csr "$3"
    printf 'Dhrubotara CA ceremony v1 %s' "$3" > ceremony
    openssl pkeyutl -verify -pubin -inkey "$HOME/managing-director.pub" -rawin -in ceremony -sigfile "$4" || die 'Director authorization required'
    cp "$4" director.sig
    initialize root
    cp "$work/director.sig" "$work/issuing.csr" .
    audit "issuer request $3 confirmed by managing director"
    openssl req -config "$config" -new -x509 -sha384 -days 1825 -extensions root \
        -key private/ca.key -subj "$org/CN=Dhrubotara Lab Offline Root CA" -out ca.crt
    openssl ca -config "$config" -batch -notext -extensions issuing -days 730 \
        -in "$work/issuing.csr" -out public/issuing.crt
    openssl verify -x509_strict -check_ss_sig -trusted ca.crt public/issuing.crt
    cp ca.crt public/root.crt
    audit "issued intermediate $(digest public/issuing.crt)"
    sha256sum public/root.crt public/issuing.crt
    ;;
install)
    [ "$#" = 3 ] || die 'install ABSOLUTE_PUBLIC_DIRECTORY CONFIRMED_ROOT_FILE_SHA256'
    case "$2" in /*) ;; *) die 'Use an absolute directory' ;; esac
    cd "$state"
    [ "$(cat role)" = issuing ] && [ ! -e ca.crt ] || die 'Need an unprovisioned issuer'
    cp "$2/root.crt" incoming-root.crt
    cp "$2/issuing.crt" incoming-issuer.crt
    [ "$(digest incoming-root.crt)" = "$3" ] || die 'Root hash mismatch'
    openssl verify -x509_strict -check_ss_sig -trusted incoming-root.crt incoming-issuer.crt
    openssl pkey -in private/ca.key -pubout > local.pub
    openssl x509 -in incoming-issuer.crt -pubkey -noout > signed.pub
    cmp local.pub signed.pub || die 'Certificate does not match issuing key'
    openssl x509 -in incoming-issuer.crt -noout -ext basicConstraints | grep -q 'CA:TRUE, pathlen:0' || die 'Invalid issuer constraints'
    mv incoming-root.crt public/root.crt
    mv incoming-issuer.crt ca.crt
    cp ca.crt public/issuing.crt
    cat ca.crt public/root.crt > public/chain.crt
    audit "installed issuer $(digest ca.crt) with root $3"
    sha256sum public/*.crt
    ;;
*) die 'Choose request, root or install. See deployment/pki/README.md' ;;
esac
