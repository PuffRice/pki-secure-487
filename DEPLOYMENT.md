Let's finalize the deployment using **Windows 11 Pro + Hyper-V, CachyOS + KVM, Ubuntu Server 26.04 and Tailscale.**

No WSL or Docker is required for this deployment.

# 1. Final architecture

```text
          HEAD OFFICE — Windows 11 Pro
          Ryzen 5 7400F / 16 GB RAM
┌──────────────────────────────────────────────┐
│                  Hyper-V                     │
│                                              │
│  ┌──────────────┐                            │
│  │ PKI-ROOT     │  Completely disconnected   │
│  │ Offline CA   │  Normally switched off     │
│  └──────────────┘                            │
│                                              │
│  ┌──────────────┐       ┌─────────────────┐  │
│  │ PKI-ISSUER   │       │ PKI-SERVICES    │  │
│  │ Issuing CA   │       │ Upload API      │  │
│  │ CRL          ├───────┤ Patient Portal  │  │
│  │ Audit Log    │       │ PDF Signing     │  │
│  │ Approval     │       │ TSA + Database  │  │
│  └──────────────┘       └────────┬────────┘  │
│       Private Hyper-V Switch     │           │
└──────────────────────────────────┼───────────┘
                                   │
                          Tailscale + mTLS
                                   │
┌──────────────────────────────────┼───────────┐
│          BRANCH — CachyOS Laptop │           │
│                         ┌────────┴────────┐  │
│          KVM            │ PKI-BRANCH      │  │
│                         │ Client Cert     │  │
│                         │ Report Upload   │  │
│                         └─────────────────┘  │
└──────────────────────────────────────────────┘
```

# 2. VM specifications

Use your existing Ubuntu Server 26.04 ISO for all four VMs.

| VM | CPU | RAM | Disk | Host |
|---|---:|---:|---:|---|
| PKI-ROOT | 1 | 1.5 GB | 16 GB | Windows |
| PKI-ISSUER | 2 | 2 GB | 25 GB | Windows |
| PKI-SERVICES | 2 | 4 GB | 40 GB | Windows |
| PKI-BRANCH | 2 | 2 GB | 20 GB | CachyOS |

The Windows PC will normally use **6 GB of VM memory**, since the root remains switched off.

Use dynamically expanding disks.

# 3. Create the Hyper-V network

On Windows, open **Hyper-V Manager**.

1. Open **Virtual Switch Manager**.
2. Select **Private**.
3. Click **Create Virtual Switch**.
4. Name it `PKI-LAB`.
5. Click Apply.

Alternatively, run PowerShell as administrator.

```powershell
New-VMSwitch -Name "PKI-LAB" -SwitchType Private
```

A private switch allows communication between VMs on the same Hyper-V host. [Microsoft documentation](https://learn.microsoft.com/en-us/windows-server/virtualization/hyper-v/virtual-switch)

### Network assignments

| VM | Adapter 1 | Adapter 2 |
|---|---|---|
| PKI-ROOT | None | None |
| PKI-ISSUER | PKI-LAB | None |
| PKI-SERVICES | PKI-LAB | Default Switch for Tailscale transport |
| PKI-BRANCH | KVM NAT for Tailscale transport | None |

Use temporary NAT connectivity during dependency installation where necessary, before generating any CA keys. Remove temporary adapters afterward.

# 4. Create the Windows VMs

In Hyper-V Manager, select **New → Virtual Machine**.

For each VM use these settings.

- Generation 2
- Memory according to the table
- Virtual hard disk according to the table
- Ubuntu Server 26.04 ISO
- Secure Boot template set to **Microsoft UEFI Certificate Authority**

Create these three VMs.

```text
PKI-ROOT
PKI-ISSUER
PKI-SERVICES
```

Install Ubuntu Server with the following hostnames.

| VM | Hostname |
|---|---|
| PKI-ROOT | `pki-root` |
| PKI-ISSUER | `pki-issuer` |
| PKI-SERVICES | `pki-services` |

During installation:

- Select the standard server installation.
- Use encrypted storage.
- Create a local administrator account.
- Skip optional server applications.
- Keep SSH disabled on the root.
- No desktop environment is necessary.

# 5. Create the branch VM on CachyOS

Install KVM and Virtual Machine Manager.

```bash
sudo pacman -S --needed qemu-desktop virt-manager \
  libvirt dnsmasq edk2-ovmf
```

```bash
sudo systemctl enable --now libvirtd
sudo usermod -aG libvirt "$USER"
```

Log out and log back in.

Open Virtual Machine Manager.

```bash
virt-manager
```

Create a VM using the same Ubuntu Server ISO.

```text
Name       PKI-BRANCH
Hostname   pki-branch
CPU        2
RAM        2048 MB
Disk       20 GB
Network    Default NAT
```

The laptop itself remains your everyday operating system. All branch certificates, keys and testing tools stay inside the VM.

# 6. Prepare the operating systems

Before isolating the machines, install the required dependencies.

```bash
sudo apt update
sudo apt upgrade -y
```

```bash
sudo apt install -y \
  openssl \
  python3 \
  python3-pip \
  python3-venv \
  git \
  curl \
  jq \
  ca-certificates
```

Check the versions and system clock.

```bash
openssl version
python3 --version
timedatectl
```

Stage the reviewed project on every VM under `~/project`. You can use removable media, especially for the root.

For a connected staging machine with repository access:

```bash
git clone https://github.com/PuffRice/pki-secure-487.git ~/project
cd ~/project
```

Prepare the Python environment on the issuer, services, branch and independent approval device.

```bash
cd ~/project
umask 077
python3 -m venv .venv
source .venv/bin/activate
pip install -r pki/requirements.txt
```

For disconnected installation, follow the offline wheel installation instructions in the [deployment runbook](deployment/pki/operations.md).

**Take a clean checkpoint of every VM before creating any keys.**

# 7. Configure the internal network

Use the following private addressing scheme.

| Machine | Private IP |
|---|---|
| PKI-ISSUER | `10.48.7.10/24` |
| PKI-SERVICES | `10.48.7.20/24` |
| PKI-ROOT | Disconnected |
| PKI-BRANCH | Tailscale IP |

Check interface names.

```bash
ip -br address
```

Configure static addresses through Netplan on the private interfaces. Leave the private interfaces without a default gateway.

Confirm connectivity from the issuer.

```bash
ping -c 4 10.48.7.20
```

# 8. Configure Tailscale

Install Tailscale inside **only these two VMs**.

- PKI-SERVICES
- PKI-BRANCH

Follow the [official Linux installation guide](https://tailscale.com/docs/install/linux).

Then run on both machines.

```bash
sudo tailscale up
```

Authenticate both machines and check their addresses.

```bash
tailscale ip -4
tailscale status
```

On the branch VM, test connectivity.

```bash
tailscale ping pki-services
```

Configure restrictive [Tailscale grants](https://tailscale.com/docs/features/access-control/grants) so the branch can reach only the services VM's upload API on TCP 8444. Remove any broader rules covering these lab devices.

Keep subnet routing and exit-node functionality disabled. Restrict direct LAN access with guest firewall rules.

### Configure domain resolution

On PKI-BRANCH:

```bash
sudo nano /etc/hosts
```

Add the actual services VM Tailscale IP.

```text
100.x.x.x    api.dhrubotara.test
```

On the internal head-office machines:

```text
10.48.7.10    issuer.dhrubotara.test
10.48.7.20    portal.dhrubotara.test
10.48.7.20    api.dhrubotara.test
```

The assignment's Section 6.3 specifies host-only or internal networking. Document the restricted overlay and confirm that the instructor accepts this interpretation before formal testing.

# 9. Establish the certificate authority

This is where the actual PKI implementation begins.

### 9.1 Enroll the managing director

Use a separate approval device controlled by the independent reviewer.

```bash
python approval-workflow/review.py \
  managing-director enroll \
  --out managing-director.pub
```

This represents Dhrubotara's management approval process. The development team members are separate from the product's operational roles.

### 9.2 Generate the issuing CA request

On PKI-ISSUER:

```bash
cd ~/project
./pki/day1.sh request
```

Verify the request.

```bash
openssl req \
  -in ~/ca-state/public/issuing.csr \
  -noout -verify -subject -text
```

### 9.3 Perform the offline root ceremony

- Confirm the root has no network adapter.
- Independently verify the CSR fingerprint.
- Obtain the director's signed authorization.
- Transfer the public CSR and authorization using removable media.
- Generate the root CA.
- Sign the issuing CA.
- Export the public certificates.
- Create encrypted offline backups.
- Shut down PKI-ROOT.

Follow the existing [offline root ceremony guide](deployment/pki/README.md) for the exact commands.

### 9.4 Install the issuing CA

On PKI-ISSUER:

```bash
read -r root_sha256
```

Enter the independently verified root certificate hash.

```bash
./pki/day1.sh install /media/in "$root_sha256"
```

```bash
./tests/R/check-chain.sh \
  "$HOME/ca-state/public" "$root_sha256"
```

# 10. Generate service and branch certificates

Generate each private key on its destination machine under its respective role account.

### PKI-SERVICES

```bash
python pki/request.py portal ~/portal-state
```

```bash
python pki/request.py api ~/api-state
```

```bash
python pki/request.py document ~/document-state
```

```bash
python pki/request.py tsa ~/tsa-state
```

### PKI-BRANCH

```bash
python pki/request.py branch01 ~/branch-state
```

Transfer only the CSRs to PKI-ISSUER.

Issue the following certificates using the project's approval workflow.

| Certificate | Purpose | Validity |
|---|---|---|
| Root CA | Trust anchor | 5 years |
| Issuing CA | Certificate issuance | 2 years |
| Portal | HTTPS | 90 days |
| API | HTTPS | 90 days |
| Branch 01 | mTLS authentication | 90 days |
| Document signer | PDF signing | 1 year |
| TSA | Trusted timestamps | 1 year |

Document signing and TSA issuance require independent management authorization.

Return the signed public certificates to their corresponding machines and construct the certificate chains.

# 11. Start certificate revocation services

On PKI-ISSUER:

```bash
python pki/manage.py watch
```

This generates a fresh signed CRL every five minutes.

Configure a read-only internal share containing only the issuer's public directory.

On PKI-SERVICES:

```bash
python lifecycle/distribute.py \
  /media/ca-public/issuing.crl \
  pki/public/issuing.crt \
  lifecycle/public/issuing.crl \
  --watch
```

Uploads must be blocked when the CRL is missing, invalid or older than the allowed 15-minute lifetime.

# 12. Start the head-office services

On PKI-SERVICES, initialize the synthetic database.

```bash
python database/seed_synthetic.py
```

### Start the upload API

```bash
python upload-api/server.py \
  --host "$(tailscale ip -4)" \
  --port 8444 \
  --mtls \
  --cert api-chain.crt \
  --key ~/api-state/api.key \
  --ca pki/public/chain.crt \
  --crl lifecycle/public/issuing.crl
```

### Start the patient portal

In another terminal:

```bash
python portal/server.py \
  --host 10.48.7.20 \
  --port 8443 \
  --tls \
  --redirect-port 8080 \
  --cert portal-chain.crt \
  --key ~/portal-state/portal.key \
  --db database/dhrubotara_lab.db
```

Set up PDF signing and timestamping according to the [integration runbook](deployment/pki/operations.md).

# 13. Perform the remote branch upload

On the CachyOS laptop's PKI-BRANCH VM, prepare the synthetic payload.

```bash
jq '.valid_new_upload' \
  database/synthetic_data/sample_upload_payloads.json \
  > payload.json
```

Upload the report using mutual TLS.

```bash
curl -i \
  --cacert pki/public/root.crt \
  --cert branch01-chain.crt \
  --key ~/branch-state/branch01.key \
  -H "Content-Type: application/json" \
  --data @payload.json \
  https://api.dhrubotara.test:8444/v1/uploads
```

Expected response:

```http
HTTP/1.1 201 Created
```

```json
{
  "report_id": "REP-101",
  "status": "accepted"
}
```

# 14. Perform final acceptance tests

| Test | Expected result |
|---|---|
| Valid remote branch upload | Accepted |
| Missing client certificate | Rejected |
| Untrusted client certificate | Rejected |
| Revoked branch certificate | Rejected |
| Duplicate report | Rejected |
| Forged branch identity in payload | Rejected |
| Stale CRL | Rejected |
| Valid signed PDF and timestamp | Verified |
| Modified PDF | Rejected |
| Missing timestamp | Rejected |
| Unauthorized sensitive issuance | Rejected |
| Modified transparency log | Detected |
| Root CA network connectivity | Unavailable |

Capture screenshots, terminal output, timestamps and certificate fingerprints for the project evidence.

---

## Recommended execution order

| Phase | Work | Estimated time |
|---|---|---:|
| 1 | Hyper-V network and Windows VMs | 40–60 min |
| 2 | CachyOS KVM branch VM | 20–30 min |
| 3 | Dependencies and networking | 20–30 min |
| 4 | Tailscale and isolation | 15–30 min |
| 5 | Root and issuing CA ceremony | 30–45 min |
| 6 | Certificate issuance | 30–45 min |
| 7 | Services and integration | 30–60 min |
| 8 | Testing and evidence | 45–90 min |

**Start with Steps 1–5.** Get all four Ubuntu Server VMs installed first. We can then configure networking and deploy the project incrementally.

These are deployment instructions. The actual machines have yet to be provisioned and tested.
