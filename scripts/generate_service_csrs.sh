#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PRIVATE_DIR="${PRIVATE_DIR:-$ROOT/deployment/services/keys}"
CSR_DIR="${CSR_DIR:-$ROOT/pki/requests}"

for name in server-portal api-upload branch-01; do
  if [[ -f "$CSR_DIR/$name.csr" ]]; then
    [[ -f "$PRIVATE_DIR/$name.key" ]] || { echo "Existing public request without local key: $name. Use fresh directories." >&2; exit 1; }
    cmp <(openssl req -in "$CSR_DIR/$name.csr" -noout -pubkey) <(openssl pkey -in "$PRIVATE_DIR/$name.key" -pubout) || exit 1
  fi
done
mkdir -p "$PRIVATE_DIR" "$CSR_DIR"
chmod 700 "$PRIVATE_DIR"

if [ ! -f "$PRIVATE_DIR/server-portal.key" ]; then
  openssl ecparam -name prime256v1 -genkey -noout \
    -out "$PRIVATE_DIR/server-portal.key"
  chmod 600 "$PRIVATE_DIR/server-portal.key"
fi

if [ ! -f "$CSR_DIR/server-portal.csr" ]; then
  openssl req -new -sha256 \
    -key "$PRIVATE_DIR/server-portal.key" \
    -out "$CSR_DIR/server-portal.csr" \
    -subj "/C=BD/O=Dhrubotara Diagnostics Lab/CN=portal.dhrubotara.test" \
    -addext "subjectAltName=DNS:portal.dhrubotara.test" \
    -addext "keyUsage=critical,digitalSignature" \
    -addext "extendedKeyUsage=serverAuth"
fi

if [ ! -f "$PRIVATE_DIR/api-upload.key" ]; then
  openssl ecparam -name prime256v1 -genkey -noout \
    -out "$PRIVATE_DIR/api-upload.key"
  chmod 600 "$PRIVATE_DIR/api-upload.key"
fi

if [ ! -f "$CSR_DIR/api-upload.csr" ]; then
  openssl req -new -sha256 \
    -key "$PRIVATE_DIR/api-upload.key" \
    -out "$CSR_DIR/api-upload.csr" \
    -subj "/C=BD/O=Dhrubotara Diagnostics Lab/CN=api.dhrubotara.test" \
    -addext "subjectAltName=DNS:api.dhrubotara.test" \
    -addext "keyUsage=critical,digitalSignature" \
    -addext "extendedKeyUsage=serverAuth"
fi

if [ ! -f "$PRIVATE_DIR/branch-01.key" ]; then
  openssl ecparam -name prime256v1 -genkey -noout \
    -out "$PRIVATE_DIR/branch-01.key"
  chmod 600 "$PRIVATE_DIR/branch-01.key"
fi

if [ ! -f "$CSR_DIR/branch-01.csr" ]; then
  openssl req -new -sha256 \
    -key "$PRIVATE_DIR/branch-01.key" \
    -out "$CSR_DIR/branch-01.csr" \
    -subj "/C=BD/O=Dhrubotara Diagnostics Lab/OU=Branch Collection/CN=branch-01.dhrubotara.test" \
    -addext "subjectAltName=DNS:branch-01.dhrubotara.test" \
    -addext "keyUsage=critical,digitalSignature" \
    -addext "extendedKeyUsage=clientAuth"
fi

echo "Public CSRs:"
openssl req -in "$CSR_DIR/server-portal.csr" -noout -subject -text | sed -n '1,30p'
openssl req -in "$CSR_DIR/branch-01.csr" -noout -subject -text | sed -n '1,30p'
echo
echo "Private keys remain at:"
echo "  $PRIVATE_DIR"
