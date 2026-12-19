"""Closed identity registry. CSR extensions are checked, never copied."""
from datetime import datetime, timezone, timedelta
from hashlib import sha256
from cryptography import x509 as x
from cryptography.hazmat.primitives import hashes, serialization as ser
from cryptography.hazmat.primitives.asymmetric import ec, rsa
from cryptography.x509.oid import NameOID as N, ExtendedKeyUsageOID as E

PEM = ser.Encoding.PEM
DOC = x.ObjectIdentifier("1.3.6.1.5.5.7.3.36")
PROFILES = {
    "portal": ("portal.dhrubotara.test", E.SERVER_AUTH, 90),
    "api": ("api.dhrubotara.test", E.SERVER_AUTH, 90),
    "branch01": ("branch-01.dhrubotara.test", E.CLIENT_AUTH, 90),
    "branch02": ("branch-02.dhrubotara.test", E.CLIENT_AUTH, 90),
    "branch03": ("branch-03.dhrubotara.test", E.CLIENT_AUTH, 90),
    "document": ("Dhrubotara Diagnostics Report Signing", DOC, 365),
    "tsa": ("Dhrubotara Lab Timestamp Authority", E.TIME_STAMPING, 365),
}

def now():
    return datetime.now(timezone.utc).replace(microsecond=0)

def require(ok, message):
    if not ok:
        raise ValueError(message)

def key_id(key):
    return sha256(key.public_bytes(ser.Encoding.DER, ser.PublicFormat.SubjectPublicKeyInfo)).hexdigest()

def identity(role):
    return x.Name([x.NameAttribute(N.COUNTRY_NAME, "BD"),
                   x.NameAttribute(N.ORGANIZATION_NAME, "Dhrubotara Diagnostics Lab"),
                   x.NameAttribute(N.COMMON_NAME, PROFILES[role][0])])

def extensions(role):
    name, purpose, days = PROFILES[role]
    items = [(x.BasicConstraints(False, None), True),
             (x.KeyUsage(True, False, False, False, False, False, False, False, False), True),
             (x.ExtendedKeyUsage([purpose]), role == "tsa")]
    if days == 90:
        items.append((x.SubjectAlternativeName([x.DNSName(name)]), False))
    return items

def validate(obj, role):
    csr = isinstance(obj, x.CertificateSigningRequest)
    if csr:
        require(obj.is_signature_valid, "invalid CSR signature")
    require(obj.signature_hash_algorithm.name in ("sha256", "sha384", "sha512"), "digest")
    attrs = list(obj.subject)
    if csr and role.startswith("branch"):
        extra = x.NameAttribute(N.ORGANIZATIONAL_UNIT_NAME, "Branch Collection")
        if extra in attrs:
            attrs.remove(extra)
    require(attrs == list(identity(role)), "unregistered subject")
    pub = obj.public_key()
    days = PROFILES[role][2]
    if days == 90:
        require(isinstance(pub, ec.EllipticCurvePublicKey) and pub.curve.name == "secp256r1", "P-256 required")
    else:
        require(isinstance(pub, rsa.RSAPublicKey) and pub.key_size == 3072 and pub.public_numbers().e == 65537, "RSA-3072 required")
    expected = extensions(role)
    if not csr:
        require(obj.not_valid_after_utc - obj.not_valid_before_utc <= timedelta(days=days), "excess lifetime")
        require(obj.signature_hash_algorithm.name == "sha384", "CA digest")
    allowed = {value.oid for value, _ in expected}
    if not csr:
        allowed.update([x.ExtensionOID.SUBJECT_KEY_IDENTIFIER, x.ExtensionOID.AUTHORITY_KEY_IDENTIFIER])
    require(all(ext.oid in allowed for ext in obj.extensions), "unexpected extension")
    for value, critical in expected:
        try:
            ext = obj.extensions.get_extension_for_oid(value.oid)
        except x.ExtensionNotFound:
            if csr and isinstance(value, x.BasicConstraints):
                continue
            raise ValueError("missing " + value.oid.dotted_string)
        require(ext.value == value and ext.critical == critical, "wrong profile " + value.oid.dotted_string)

def issue(ca, key, csr, role):
    validate(csr, role)
    start = now()
    end = start + timedelta(days=PROFILES[role][2])
    require(ca.not_valid_before_utc <= start < end <= ca.not_valid_after_utc, "renew issuer first")
    builder = (x.CertificateBuilder().subject_name(identity(role)).issuer_name(ca.subject)
               .public_key(csr.public_key()).serial_number(x.random_serial_number())
               .not_valid_before(start).not_valid_after(end))
    for ext, critical in extensions(role):
        builder = builder.add_extension(ext, critical)
    cert = (builder.add_extension(x.SubjectKeyIdentifier.from_public_key(csr.public_key()), False)
            .add_extension(x.AuthorityKeyIdentifier.from_issuer_public_key(ca.public_key()), False)
            .sign(key, hashes.SHA384()))
    cert.verify_directly_issued_by(ca)
    validate(cert, role)
    return cert
