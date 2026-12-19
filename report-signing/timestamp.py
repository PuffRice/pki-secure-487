"""Detached lab timestamp for a completed PDF. Only the TSA host runs respond."""
import argparse
from pathlib import Path
import subprocess
import tempfile
import os
import fcntl


def openssl(*args):
    return subprocess.run(["openssl", *map(str, args)], capture_output=True, check=True).stdout


def query(pdf, request):
    openssl("ts", "-query", "-data", pdf, "-sha384", "-cert", "-out", request)


def respond(request, response, state):
    state = state.resolve()
    config = state / "tsa.cnf"
    with (state / "lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        serial = state / "serial"
        if not serial.exists():
            serial.write_text(os.urandom(12).hex() + "\n")
        config.write_text(f"""[tsa]
default_tsa = lab
[lab]
serial = {serial}
signer_cert = {state}/tsa.crt
signer_key = {state}/tsa.key
signer_digest = sha384
default_policy = 1.3.6.1.4.1.32473.487.1
digests = sha384
ordering = no
tsa_name = yes
ess_cert_id_chain = no
ess_cert_id_alg = sha256
""")
        openssl("ts", "-reply", "-config", config, "-queryfile", request, "-out", response)


def verify_timestamp(pdf, chain, crl):
    response = Path(str(pdf) + ".tsr")
    if not response.is_file() or not chain or not crl:
        return "indeterminate"
    try:
        with tempfile.TemporaryDirectory() as tmp:
            token, signer = Path(tmp)/"token", Path(tmp)/"signer"
            openssl("ts", "-verify", "-data", pdf, "-in", response, "-CAfile", chain)
            openssl("ts", "-reply", "-in", response, "-token_out", "-out", token)
            openssl("cms", "-verify", "-inform", "DER", "-in", token, "-noverify",
                    "-signer", signer, "-out", os.devnull)
            openssl("verify", "-purpose", "timestampsign", "-crl_check", "-CRLfile", crl,
                    "-CAfile", chain, signer)
            name = openssl("x509", "-in", signer, "-noout", "-subject", "-nameopt", "RFC2253")
            if b"CN=Dhrubotara Lab Timestamp Authority," not in name:
                return "invalid"
    except (subprocess.CalledProcessError, OSError):
        return "invalid"
    return "valid"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["query", "respond"])
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--state", type=Path, default=Path.home()/"tsa-state")
    args = parser.parse_args()
    if args.output.exists():
        parser.error("Use a new output path")
    if args.action == "respond":
        respond(args.source, args.output, args.state)
    else:
        query(args.source, args.output)
