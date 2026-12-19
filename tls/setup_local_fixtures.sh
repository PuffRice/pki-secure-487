#!/usr/bin/env bash
# Generate documented local lab PKI fixtures for S's Day 2/3 TLS, mTLS, CRL,
# and expiry-monitoring development and testing when R's authoritative PKI
# is not yet merged. All private keys and PEM artifacts are gitignored.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
FIX_DIR="$ROOT/tls/fixtures"
KEY_DIR="$FIX_DIR/private"
CA_DIR="$KEY_DIR/ca"

mkdir -p "$FIX_DIR" "$CA_DIR/newcerts" "$KEY_DIR"
chmod 700 "$CA_DIR" "$KEY_DIR"

rm -f "$CA_DIR/index.txt" "$CA_DIR/index.txt.attr" "$CA_DIR/serial" "$CA_DIR/crlnumber"
touch "$CA_DIR/index.txt"
echo "unique_subject = no" > "$CA_DIR/index.txt.attr"
echo "1000" > "$CA_DIR/serial"
echo "1000" > "$CA_DIR/crlnumber"

# 1. Offline-style Root CA (ECDSA P-384, SHA-384)
openssl ecparam -name secp384r1 -genkey -noout -out "$CA_DIR/root-ca.key"
chmod 600 "$CA_DIR/root-ca.key"
openssl req -x509 -new -sha384 -days 3650 \
  -key "$CA_DIR/root-ca.key" \
  -out "$FIX_DIR/root-ca.pem" \
  -subj "/C=BD/O=Dhrubotara Diagnostics Lab/CN=Dhrubotara Lab Root CA (Dev Fixture)" \
  -addext "basicConstraints=critical,CA:TRUE" \
  -addext "keyUsage=critical,keyCertSign,cRLSign" \
  -addext "subjectKeyIdentifier=hash"

# 2. Online Issuing CA (ECDSA P-384, SHA-384, pathlen:0)
openssl ecparam -name secp384r1 -genkey -noout -out "$CA_DIR/issuing-ca.key"
chmod 600 "$CA_DIR/issuing-ca.key"
openssl req -new -sha384 \
  -key "$CA_DIR/issuing-ca.key" \
  -out "$CA_DIR/issuing-ca.csr" \
  -subj "/C=BD/O=Dhrubotara Diagnostics Lab/CN=Dhrubotara Lab Issuing CA (Dev Fixture)"

cat > "$CA_DIR/issuing-ext.cnf" <<'EOF'
basicConstraints=critical,CA:TRUE,pathlen:0
keyUsage=critical,keyCertSign,cRLSign
subjectKeyIdentifier=hash
authorityKeyIdentifier=keyid:always,issuer
EOF

openssl x509 -req -sha384 -days 1095 \
  -in "$CA_DIR/issuing-ca.csr" \
  -CA "$FIX_DIR/root-ca.pem" \
  -CAkey "$CA_DIR/root-ca.key" \
  -CAcreateserial \
  -out "$FIX_DIR/issuing-ca.pem" \
  -extfile "$CA_DIR/issuing-ext.cnf"

cat "$FIX_DIR/issuing-ca.pem" "$FIX_DIR/root-ca.pem" > "$FIX_DIR/ca-chain.pem"

# OpenSSL CA config for issuing + revoking + CRL generation
cat > "$CA_DIR/openssl-ca.cnf" <<EOF
[ ca ]
default_ca = CA_default

[ CA_default ]
dir               = $CA_DIR
certs             = \$dir
crl_dir           = \$dir
new_certs_dir     = \$dir/newcerts
database          = \$dir/index.txt
serial            = \$dir/serial
crlnumber         = \$dir/crlnumber
certificate       = $FIX_DIR/issuing-ca.pem
private_key       = $CA_DIR/issuing-ca.key
default_md        = sha384
preserve          = no
policy            = policy_loose
default_days      = 90
default_crl_days  = 7
unique_subject    = no
copy_extensions   = copy

[ policy_loose ]
countryName             = optional
stateOrProvinceName     = optional
localityName            = optional
organizationName        = optional
organizationalUnitName  = optional
commonName              = supplied

[ server_ext ]
basicConstraints = critical,CA:FALSE
keyUsage = critical,digitalSignature
extendedKeyUsage = serverAuth
subjectKeyIdentifier = hash
authorityKeyIdentifier = keyid,issuer

[ client_ext ]
basicConstraints = critical,CA:FALSE
keyUsage = critical,digitalSignature
extendedKeyUsage = clientAuth
subjectKeyIdentifier = hash
authorityKeyIdentifier = keyid,issuer
EOF

# Ensure Day 1 + api-upload keys & CSRs exist
CSR_DIR="$FIX_DIR/requests" PRIVATE_DIR="$KEY_DIR" bash "$ROOT/scripts/generate_service_csrs.sh" >/dev/null

sign_csr() {
  local csr="$1"
  local out="$2"
  local ext="$3"
  local days="${4:-90}"
  openssl ca -batch -config "$CA_DIR/openssl-ca.cnf" \
    -extensions "$ext" -days "$days" \
    -in "$csr" -out "$out" >/dev/null 2>&1
}

# 3. Sign portal.dhrubotara.test and api.dhrubotara.test
sign_csr "$FIX_DIR/requests/server-portal.csr" "$FIX_DIR/server-portal.pem" "server_ext" 90
sign_csr "$FIX_DIR/requests/api-upload.csr" "$FIX_DIR/api-upload.pem" "server_ext" 90

# 4. Sign branch-01.dhrubotara.test
sign_csr "$FIX_DIR/requests/branch-01.csr" "$FIX_DIR/branch-01.pem" "client_ext" 90

# Helper to create extra client certs for testing
make_client_cert() {
  local name="$1"
  local cn="$2"
  local ext="${3:-client_ext}"
  local days="${4:-90}"
  openssl ecparam -name prime256v1 -genkey -noout -out "$KEY_DIR/$name.key"
  chmod 600 "$KEY_DIR/$name.key"
  openssl req -new -sha256 \
    -key "$KEY_DIR/$name.key" \
    -out "$CA_DIR/$name.csr" \
    -subj "/C=BD/O=Dhrubotara Diagnostics Lab/OU=Branch Collection/CN=$cn" \
    -addext "subjectAltName=DNS:$cn"
  sign_csr "$CA_DIR/$name.csr" "$FIX_DIR/$name.pem" "$ext" "$days"
}

make_client_cert "branch-02" "branch-02.dhrubotara.test" "client_ext" 90
make_client_cert "branch-99" "branch-99.dhrubotara.test" "client_ext" 90
make_client_cert "branch-revoked" "branch-03.dhrubotara.test" "client_ext" 90
make_client_cert "branch-wrong-profile" "branch-04.dhrubotara.test" "server_ext" 90
make_client_cert "expiring-soon" "expiring-soon.dhrubotara.test" "client_ext" 5

# 5. Expired branch client cert (backdated)
openssl ecparam -name prime256v1 -genkey -noout -out "$KEY_DIR/branch-expired.key"
chmod 600 "$KEY_DIR/branch-expired.key"
openssl req -new -sha256 \
  -key "$KEY_DIR/branch-expired.key" \
  -out "$CA_DIR/branch-expired.csr" \
  -subj "/C=BD/O=Dhrubotara Diagnostics Lab/OU=Branch Collection/CN=branch-01.dhrubotara.test" \
  -addext "subjectAltName=DNS:branch-01.dhrubotara.test"
openssl ca -batch -config "$CA_DIR/openssl-ca.cnf" \
  -extensions client_ext \
  -startdate 20250101000000Z -enddate 20250201000000Z \
  -in "$CA_DIR/branch-expired.csr" -out "$FIX_DIR/branch-expired.pem" >/dev/null 2>&1

# 6. Untrusted Rogue CA + Rogue client cert (TC18)
openssl ecparam -name prime256v1 -genkey -noout -out "$CA_DIR/rogue-ca.key"
chmod 600 "$CA_DIR/rogue-ca.key"
openssl req -x509 -new -sha256 -days 365 \
  -key "$CA_DIR/rogue-ca.key" \
  -out "$FIX_DIR/rogue-ca.pem" \
  -subj "/C=BD/O=Untrusted Rogue CA/CN=Rogue Test CA" \
  -addext "basicConstraints=critical,CA:TRUE" \
  -addext "keyUsage=critical,keyCertSign,cRLSign"

openssl ecparam -name prime256v1 -genkey -noout -out "$KEY_DIR/branch-untrusted.key"
chmod 600 "$KEY_DIR/branch-untrusted.key"
openssl req -new -sha256 \
  -key "$KEY_DIR/branch-untrusted.key" \
  -out "$CA_DIR/branch-untrusted.csr" \
  -subj "/C=BD/O=Untrusted Rogue/CN=branch-01.dhrubotara.test" \
  -addext "subjectAltName=DNS:branch-01.dhrubotara.test" \
  -addext "extendedKeyUsage=clientAuth"
openssl x509 -req -sha256 -days 30 \
  -in "$CA_DIR/branch-untrusted.csr" \
  -CA "$FIX_DIR/rogue-ca.pem" \
  -CAkey "$CA_DIR/rogue-ca.key" \
  -CAcreateserial \
  -out "$FIX_DIR/branch-untrusted.pem" \
  -copy_extensions copy >/dev/null 2>&1

# 7. Revoke branch-revoked and generate valid CRL + expired CRL
openssl ca -batch -config "$CA_DIR/openssl-ca.cnf" \
  -revoke "$FIX_DIR/branch-revoked.pem" -crl_reason keyCompromise >/dev/null 2>&1

openssl ca -batch -config "$CA_DIR/openssl-ca.cnf" \
  -gencrl -crlsec 900 -out "$FIX_DIR/issuing.crl.pem" >/dev/null 2>&1

openssl ca -batch -config "$CA_DIR/openssl-ca.cnf" \
  -gencrl -crlsec 1 -out "$FIX_DIR/expired.crl.pem" >/dev/null 2>&1
sleep 2

echo "Local dev PKI fixtures generated in $FIX_DIR"
echo "Private keys stored in $KEY_DIR and $CA_DIR (both gitignored)."
