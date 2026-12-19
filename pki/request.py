"""Create one host-local service key and matching request in a new directory."""
import argparse
import os
from pathlib import Path
from hashlib import sha256
from profiles import PROFILES, ec, rsa, ser, PEM, hashes, identity, extensions, validate, x

def generate(role, directory):
    directory.mkdir(mode=0o700)
    key = (rsa.generate_private_key(65537,3072) if role in ("document","tsa")
           else ec.generate_private_key(ec.SECP256R1()))
    builder = x.CertificateSigningRequestBuilder().subject_name(identity(role))
    for value, critical in extensions(role):
        builder = builder.add_extension(value,critical)
    csr = builder.sign(key,hashes.SHA384())
    validate(csr,role)
    raw = csr.public_bytes(PEM)
    with (directory/(role+".key")).open("xb") as f:
        os.fchmod(f.fileno(),0o600)
        f.write(key.private_bytes(PEM,ser.PrivateFormat.PKCS8,ser.NoEncryption()))
    (directory/(role+".csr")).write_bytes(raw)
    print(role,sha256(raw).hexdigest())

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("role", choices=PROFILES)
    parser.add_argument("new_directory",type=Path)
    opts = parser.parse_args()
    generate(opts.role,opts.new_directory)
