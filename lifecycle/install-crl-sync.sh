#!/usr/bin/env bash
# Run on PKI-SERVICES as the account that owns the portal checkout.
set -euo pipefail
umask 077
cd "$HOME/project"
test -x .venv/bin/python3
test -r lifecycle/distribute.py
test -r pki/public/issuing.crt
systemctl --user is-active default.target
read -r -p 'PKI-ISSUER username: ' officer
[[ "$officer" =~ ^[a-zA-Z_][a-zA-Z0-9_-]*$ ]] || exit 1
issuer="$officer@10.48.7.10"
key="$HOME/.ssh/dhrubotara-crl"
mkdir -p "$HOME/.ssh" "$HOME/.config/systemd/user"
if [[ ! -e "$key" ]]; then
    ssh-keygen -q -t ed25519 -N '' -C dhrubotara-crl -f "$key"
fi
public=$(ssh-keygen -y -f "$key" | cut -d' ' -f1,2)
# The issuer accepts this key only for reading the signed public CRL.
entry='from="10.48.7.20",restrict,command="/usr/bin/cat ca-state/public/issuing.crl" '"$public dhrubotara-crl"
printf '%s\n' "$entry" | ssh -T -o StrictHostKeyChecking=yes "$issuer" '
    set -eu
    umask 077
    test -s ca-state/public/issuing.crl || { echo "Start manage.py watch on the issuer first"; exit 1; }
    IFS= read -r entry
    mkdir -p .ssh
    exec 9>>.ssh/authorized_keys
    flock 9
    grep -Fxq "$entry" .ssh/authorized_keys || printf "\\n%s\\n" "$entry" >&9
'
syncdir="$HOME/.local/lib/dhrubotara-crl"
mkdir -p "$syncdir"
cat > "$syncdir/refresh" <<'REFRESH'
#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$HOME/project"
incoming=$(mktemp)
trap 'rm -f "$incoming"' EXIT
ssh -nT -o BatchMode=yes -o IdentitiesOnly=yes -o StrictHostKeyChecking=yes \
    -o ConnectTimeout=8 -o ServerAliveInterval=5 -o ServerAliveCountMax=2 \
    -i "$HOME/.ssh/dhrubotara-crl" "$1" /usr/bin/cat ca-state/public/issuing.crl > "$incoming"
.venv/bin/python3 lifecycle/distribute.py "$incoming" pki/public/issuing.crt lifecycle/public/issuing.crl
openssl crl -in lifecycle/public/issuing.crl -noout -crlnumber -nextupdate
REFRESH
units="$HOME/.config/systemd/user"
cat > "$units/dhrubotara-crl.service" <<UNIT
[Unit]
Description=Fetch and validate Dhrubotara issuing CRL

[Service]
Type=oneshot
ExecStart=/usr/bin/bash %h/.local/lib/dhrubotara-crl/refresh $issuer
TimeoutStartSec=45
UNIT
cat > "$units/dhrubotara-crl.timer" <<'UNIT'
[Unit]
Description=Check for a new Dhrubotara CRL every minute

[Timer]
OnStartupSec=5s
OnUnitActiveSec=60s
AccuracySec=1s

[Install]
WantedBy=timers.target
UNIT
systemctl --user daemon-reload
systemctl --user enable --now dhrubotara-crl.timer
if [[ $(loginctl show-user "$USER" -p Linger --value) != yes ]]; then
    sudo loginctl enable-linger "$USER"
fi
if ! systemctl --user start dhrubotara-crl.service; then
    journalctl --user -u dhrubotara-crl.service -n 15 --no-pager
    exit 1
fi
systemctl --user list-timers dhrubotara-crl.timer --no-pager
loginctl --no-pager show-user "$USER" -p Linger
openssl crl -in lifecycle/public/issuing.crl -noout -crlnumber -nextupdate
