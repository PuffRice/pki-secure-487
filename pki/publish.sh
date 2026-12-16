#!/bin/sh
# Run from a clean lab client after the real ceremony, never on a rehearsal chain.
set -eu
[ "$#" = 2 ] || { echo 'Usage: publish.sh PUBLIC_DIR CONFIRMED_ROOT_FILE_SHA256' >&2; exit 2; }
base=$(CDPATH='' cd "$(dirname "$0")" && pwd -P)
[ ! -e "$base/public" ] || { echo 'Refusing to replace existing public files' >&2; exit 1; }
stage=$(mktemp -d "$base/.publish.XXXXXX")
trap 'rm -rf "$stage"' EXIT
for cert in root issuing; do
    openssl x509 -in "$1/$cert.crt" -out "$stage/$cert.crt"
done
cat "$stage/issuing.crt" "$stage/root.crt" > "$stage/chain.crt"
"$base/../tests/R/check-chain.sh" "$stage" "$2"
mv -T "$stage" "$base/public"
