# Offline root and issuer ceremony

[Hyper-V, CachyOS and Tailscale deployment and acceptance tests](../../DEPLOYMENT.md)

Use the separate integration PC. The files in `evidence/R/rehearsal/` are disposable public examples. Never install them. The real trust directory `pki/public/` is created only after the ceremony.

## Prepare the lab

Use Linux VMs with OpenSSL 3 or 4, POSIX sh, GNU coreutils and grep. Start with correct clocks and clean snapshots. Use separate non-admin accounts with private home directories on each VM. Copy the reviewed project into `~/project` on each machine before disconnecting the root. Run commands from there. Keep `~/ca-state` outside the checkout and shared folders. The root has no network adapter. Connect the issuer and client only to the internal lab.

Transfer only named public files using separate removable media. The paths below assume read-only inputs under `/media/in`. Enter distinct passphrases at OpenSSL console prompts only. Store them separately from encrypted offline backups. Do not use command arguments, chat or terminal recordings. Each initial setup refuses existing state. If interrupted, preserve logs, investigate and recover from a known snapshot before retrying. Never roll back an active CA over issued records.

## 1. Issuing VM

```sh
./pki/day1.sh request
openssl req -in ~/ca-state/public/issuing.csr -noout -verify -subject -text
```

Send only `issuing.csr` to the root. The operating IT officer and managing director independently compare the printed file SHA-256 with the approved request over a pre-registered channel. Record the officer account, director confirmation, UTC time, channel and hash. First [enroll the director](operations.md#roles-and-enrollment) and independently pin the public verification key at ~/managing-director.pub on the root VM. On the director’s separate approval device run `python approval-workflow/review.py managing-director root --file issuing.csr --out ceremony.sig`. The signature authorizes this exact enrollment. Transfer ceremony.sig via the public input medium and retire the signed request after this single ceremony. The director never handles CA keys. Stop if the signature, P-384 key, subject or approval is wrong.

## 2. Offline root VM

Log VM startup, reason and network disconnection. Set the digest variable at the console using the actual confirmation. These values are public. The command creates a new root and signs one issuer.

```sh
read -r approved_csr_sha256
./pki/day1.sh root /media/in/issuing.csr "$approved_csr_sha256" /media/in/ceremony.sig
```

Record the root **file** SHA-256 from the console independently of the media. Export only `~/ca-state/public/root.crt` and `issuing.crt`. Preserve an encrypted offline backup of the CA state and confirm its custody. Shut down the root, record the time and leave it disconnected. Preserve the local operations log. Do not export the VM disk.

## 3. Issuing VM and separate client

Read the confirmed root file hash from the independent record. On the issuer run

```sh
read -r root_sha256
./pki/day1.sh install /media/in "$root_sha256"
./tests/R/check-chain.sh "$HOME/ca-state/public" "$root_sha256"
```

Back up the issuer state offline under separate protection. The CA configuration uses paths relative to the CA state directory. Keep the issuer on the lab network only. Transfer the two public certificates to a clean lab client. From its project checkout run

```sh
read -r root_sha256
./pki/publish.sh /media/in "$root_sha256"
./tests/R/check-chain.sh pki/public "$root_sha256"
```

Record output, command, time, client and SHA-256 hashes under fresh evidence IDs. Review and publish only `root.crt`, `issuing.crt` and `chain.crt` in `pki/public/` via the reviewed lab publication workflow. The bundle is issuer first, root last. Trust only the verified root inside lab VMs. TLS endpoints send the leaf and issuer. Never modify everyday trust stores. Repeat acceptance checks with real lab endpoints after Day 2 issuance.

For current leaf operations use the [integration runbook](operations.md). The examples below describe the original Day 1 manual process. Use the managed request helper for the current unattended service configuration.

## Endpoint requests

The service administrator generates separate requests on the portal, API and branch machines. Use one fresh working directory per identity outside Git. The example creates the missing API request. For the portal change the name to `portal.dhrubotara.test`. For the branch use `branch-01.dhrubotara.test` and `clientAuth`. Run each block in a fresh shell. Avoid rerunning the original batch key generator over existing keys.

```sh
set -eu
umask 077
name=api.dhrubotara.test
purpose=serverAuth
mkdir "$HOME/$name"
cd "$HOME/$name"
openssl genpkey -algorithm EC -pkeyopt ec_paramgen_curve:prime256v1 -out service.key
openssl req -new -sha384 -key service.key -out "$name.csr" \
  -subj "/C=BD/O=Dhrubotara Diagnostics Lab/CN=$name" \
  -addext "subjectAltName=DNS:$name" -addext "keyUsage=critical,digitalSignature" \
  -addext "extendedKeyUsage=$purpose"
openssl req -verify -noout -text -in "$name.csr"
sha256sum "$name.csr"
```

The signing host administrator generates the report request on the signing host. Use a distinct TSA role account.

```sh
set -eu
umask 077
mkdir "$HOME/report-signer"
cd "$HOME/report-signer"
openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:3072 -aes-256-cbc -out signing.key
openssl req -new -sha384 -key signing.key -out report.csr \
  -subj "/C=BD/O=Dhrubotara Diagnostics Lab/CN=Dhrubotara Diagnostics Report Signing" \
  -addext "keyUsage=critical,digitalSignature" -addext "extendedKeyUsage=1.3.6.1.5.5.7.3.36"
openssl req -verify -noout -text -in report.csr
sha256sum report.csr
```

Submit only the CSR, owner, device ID, purpose and digest through the [contract](../../contracts/README.md). The issuing officer compares each against the [policy](../../docs/R/certificate-policy.md) before Day 2 issuance.
