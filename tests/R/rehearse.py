"""Synthetic, local-only acceptance rehearsal. No production state or reviewer keys."""
import os
import sys
import ssl
import json
import threading
import tempfile
import subprocess
import unittest
from contextlib import ExitStack
from datetime import timedelta
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / p) for p in ("", "pki", "report-signing", "tests/S")]
import test_secure_communication as lab
from hashlib import sha256
from journal import encode
from manage import Authority, approval, decision, ed25519
from profiles import PEM, PROFILES, identity, now, ser, extensions, x, hashes, rsa, ec
from generate_report import generate_pdf_file
from sign_report import sign_pdf_file
from timestamp import query, respond
from verifier import verify_report
from db import get_report, get_connection


def write_key(path, key, password=None):
    protection = ser.BestAvailableEncryption(password) if password else ser.NoEncryption()
    path.write_bytes(key.private_bytes(PEM, ser.PrivateFormat.PKCS8, protection))
    path.chmod(0o600)


def fixture_ca(key, name, issuer=None, parent=None):
    subject = x.Name([x.NameAttribute(x.NameOID.COMMON_NAME, name)])
    return (x.CertificateBuilder().subject_name(subject).issuer_name(issuer.subject if issuer else subject)
            .public_key(key.public_key()).serial_number(x.random_serial_number())
            .not_valid_before(now()-timedelta(days=1)).not_valid_after(now()+timedelta(days=730))
            .add_extension(x.BasicConstraints(True, 0 if issuer else 1), True)
            .add_extension(x.KeyUsage(False,False,False,False,False,True,True,False,False),True)
            .add_extension(x.SubjectKeyIdentifier.from_public_key(key.public_key()),False)
            .add_extension(x.AuthorityKeyIdentifier.from_issuer_public_key((parent or key).public_key()), False)
            .sign(parent or key, hashes.SHA384()))


class Rehearsal(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls.tmp.cleanup)
        cls.state = s = Path(cls.tmp.name)
        cls.public = out = s/"public"
        for d in (out,s/"private",s/"reviewers"):
            d.mkdir(mode=0o700)
        (s/"role").write_text("issuing")
        root = ec.generate_private_key(ec.SECP384R1())
        rc = fixture_ca(root, "Disposable root")
        ik = ec.generate_private_key(ec.SECP384R1())
        ic = fixture_ca(ik, "Disposable issuer",rc,root)
        (out/"root.crt").write_bytes(rc.public_bytes(PEM))
        (s/"ca.crt").write_bytes(ic.public_bytes(PEM))
        (out/"chain.crt").write_bytes(ic.public_bytes(PEM)+rc.public_bytes(PEM))
        secret = os.urandom(32)
        write_key(s/"private/ca.key",ik,secret)
        cls.reviewer = ed25519.Ed25519PrivateKey.generate()
        (s/"reviewers/managing-director.pub").write_bytes(cls.reviewer.public_key().public_bytes(PEM,ser.PublicFormat.SubjectPublicKeyInfo))
        cls.ca = Authority(s)
        cls.ca.unlock(secret)
        cls.serials = {}
        cls.keys = {}
        for role in PROFILES:
            key, data = cls.csr(role)
            cls.keys[role] = key
            write_key(s/(role+".key"),key)
            cls.serials[role] = cls.act("issue",role,data)
        cls.ca.publish()

    @staticmethod
    def csr(role):
        key = (rsa.generate_private_key(65537,3072) if role in ("document","tsa")
               else ec.generate_private_key(ec.SECP256R1()))
        builder = x.CertificateSigningRequestBuilder().subject_name(identity(role))
        for ext,critical in extensions(role):
            builder = builder.add_extension(ext, critical)
        return key, builder.sign(key,hashes.SHA384()).public_bytes(PEM)

    @classmethod
    def act(cls, action, role, data=b"", serial="", reason=""):
        req = decision(cls.ca.ca,action,role,data,serial,reason)
        if action != "revoke" and role in ("portal","api","branch01","branch02","branch03"):
            return cls.ca.process(req,data,None,sha256(encode(req)).hexdigest())
        return cls.ca.process(req,data,approval(req,"managing-director",cls.reviewer))

    def verify(self, *opts):
        return subprocess.run(["openssl","verify",*opts],capture_output=True,text=True)

    def test_TC01_chain(self):
        r = self.verify("-trusted",self.public/"root.crt","-untrusted",self.state/"ca.crt",self.public/"portal.crt")
        self.assertEqual(r.returncode,0,r.stderr)

    def test_TC02_untrusted(self):
        r = self.verify("-no-CAfile","-no-CApath","-no-CAstore",self.public/"portal.crt")
        self.assertIn("unable to get local issuer",r.stderr)

    def test_TC04_no_approval(self):
        req = decision(self.ca.ca,"issue","api",b"","","")
        with self.assertRaisesRegex(ValueError,"approval"):
            self.ca.process(req,b"",None)

    def test_sensitive_role_requires_reviewer(self):
        req = decision(self.ca.ca,"issue","document",b"","","")
        with self.assertRaisesRegex(ValueError,"independent approval"):
            self.ca.process(req,b"",None,sha256(encode(req)).hexdigest())

    def test_reviewer_binding(self):
        from cryptography.exceptions import InvalidSignature
        data = self.csr("portal")[1]
        req = decision(self.ca.ca,"renew","portal",data,self.serials["portal"],"")
        proof = approval(req,"managing-director",ed25519.Ed25519PrivateKey.generate())
        with self.assertRaises(InvalidSignature):
            self.ca.process(req,data,proof)
        proof = approval(req,"managing-director",self.reviewer)
        with self.assertRaisesRegex(ValueError,"wrong request"):
            self.ca.process(req,b"substitution",proof)

    def test_TC05_branch_as_server(self):
        r = self.verify("-purpose","sslserver","-CAfile",self.public/"chain.crt",self.public/"branch01.crt")
        self.assertIn("unsuitable certificate purpose",r.stderr)

    def test_TC06_wrong_profile(self):
        with self.assertRaisesRegex(ValueError,"subject"):
            self.act("renew","api",self.csr("portal")[1],self.serials["api"])

    def test_TC07_expiry(self):
        r = self.verify("-attime",str(int((now()+timedelta(days=91)).timestamp())),"-CAfile",self.public/"chain.crt",self.public/"api.crt")
        self.assertIn("expired",r.stderr)

    def test_TC08_revoked(self):
        # Replace the revoked credential before the end-to-end case.
        old = self.public/"old.crt"
        old.write_bytes((self.public/"branch01.crt").read_bytes())
        self.act("revoke","branch01",serial=self.serials["branch01"],reason="key_compromise")
        r = self.verify("-CAfile",self.public/"chain.crt","-CRLfile",self.public/"issuing.crl","-crl_check",old)
        self.assertIn("certificate revoked",r.stderr)
        key, data = self.csr("branch01")
        write_key(self.state/"branch01.key",key)
        self.serials["branch01"] = self.act("issue","branch01",data)

    def test_TC09_renew(self):
        old = self.serials["api"]
        key, data = self.csr("api")
        new = self.act("renew","api",data,old)
        self.assertNotEqual(new,old)
        self.assertIn(old,self.ca.revoked)
        write_key(self.state/"api.key",key)
        self.serials["api"] = new

    def test_TC10_crl(self):
        crl = self.public/"issuing.crl"
        before = crl.read_bytes()
        self.ca.publish()
        updated = x.load_pem_x509_crl(crl.read_bytes())
        self.assertNotEqual(before,crl.read_bytes())
        self.assertTrue(updated.is_signature_valid(self.ca.ca.public_key()))
        self.assertEqual(updated.next_update_utc-updated.last_update_utc,timedelta(minutes=15))
        from lifecycle.distribute import sync
        dest = self.state/"service.crl"
        sync(crl,self.state/"ca.crt",dest)
        old = self.state/"earlier.crl"
        old.write_bytes(before)
        with self.assertRaisesRegex(ValueError,"rollback"):
            sync(old,self.state/"ca.crt",dest)

    def test_TC26_urgent_unverified(self):
        req = decision(self.ca.ca,"revoke","api",b"",self.serials["api"],"key_compromise",True)
        with self.assertRaisesRegex(ValueError,"approval"):
            self.ca.process(req,b"",None,sha256(encode(req)).hexdigest())
        self.assertNotIn(self.serials["api"],self.ca.revoked)
        self.assertEqual(self.ca.log.events[-1]["kind"],"denied")

    def test_TC27_compliant(self):
        self.ca.audit("portal",x.load_pem_x509_certificate((self.public/"portal.crt").read_bytes()))
        self.assertEqual(self.ca.log.events[-1]["kind"],"compliant")

    def test_TC28_disposable_policy_alert(self):
        # The CA and endpoint exist in this temporary test only. Never export this certificate.
        b = (x.CertificateBuilder().subject_name(identity("portal")).issuer_name(self.ca.ca.subject)
             .serial_number(x.random_serial_number()).public_key(self.csr("portal")[0].public_key())
             .not_valid_before(now()).not_valid_after(now()+timedelta(days=91)))
        for ext,critical in extensions("portal"):
            b = b.add_extension(ext,critical)
        with self.assertRaisesRegex(ValueError,"ALERT.*excess lifetime"):
            self.ca.audit("portal",b.sign(self.ca.key,hashes.SHA384()))
        self.assertEqual(self.ca.log.events[-1]["kind"],"ALERT")

    def test_TC29_tamper(self):
        from journal import Journal
        log = Journal(self.state/"tamper")
        log.append("one")
        log.append("two")
        pin = log.head
        tail = log.directory/"000000002.json"
        tail.unlink()
        with self.assertRaisesRegex(ValueError,"checkpoint"):
            Journal(log.directory,pin)
        first = log.directory/"000000001.json"
        first.chmod(0o600)
        first.write_bytes(first.read_bytes().replace(b"one",b"bad"))
        with self.assertRaises(ValueError):
            Journal(log.directory,pin)

    def test_TC31_permissions(self):
        self.assertEqual((self.state/"private/ca.key").stat().st_mode & 0o777,0o600)
        self.assertEqual((self.state/"registry").stat().st_mode & 0o777,0o700)
        Authority(self.state,self.ca.log.head)

    def test_TC32_full_lab_path(self):
        s, out = self.state, self.public
        db = s/"lab.db"
        lab.init_db(db,reset=True)
        lab.load_synthetic_fixtures(db)
        chain, crl = out/"chain.crt", out/"issuing.crl"
        for role in ("api","portal","branch01"):
            (s/(role+".crt")).write_bytes((out/(role+".crt")).read_bytes()+(s/"ca.crt").read_bytes())
        with ExitStack() as stack:
            stack.enter_context(patch.dict(os.environ,REPORT_SIGNED_DIR=str(s),CERT_CHAIN=str(chain),CRL_PATH=str(crl)))
            api = lab.create_upload_server(host="127.0.0.1",port=0,db_path=db,quiet=True,mtls=True,tls=True,
                certfile=s/"api.crt",keyfile=s/"api.key",cafile=chain,crlfile=crl)
            portal = lab.create_portal_server(host="127.0.0.1",port=0,tls=True,db_path=db,
                certfile=s/"portal.crt",keyfile=s/"portal.key",security_log_path=s/"portal.log")
            for srv in (api,portal):
                threading.Thread(target=srv.serve_forever,daemon=True).start()
                stack.callback(srv.server_close)
                stack.callback(srv.shutdown)

            def connect(srv,name,client=False):
                ctx = ssl.create_default_context(cafile=str(out/"root.crt"))
                if client:
                    ctx.load_cert_chain(s/"branch01.crt",s/"branch01.key")
                return lab._FixedHostHTTPSConnection("127.0.0.1",srv.server_port,
                    sni_hostname=name+".dhrubotara.test",context=ctx)

            rid = "REP-R32"
            conn = connect(api,"api",True)
            conn.request("POST","/v1/uploads",json.dumps(dict(report_id=rid,patient_id="SYN-001",
                results=[dict(test="Hemoglobin",value="14",unit="g/dL")])),{"Content-Type":"application/json"})
            self.assertEqual(conn.getresponse().status,201)
            conn.close()
            with get_connection(db) as dbconn:
                report = get_report(dbconn,rid)
            self.assertEqual(report["branch_id"],"branch-01")
            unsigned, signed = s/"draft.pdf",s/(rid+".signed.pdf")
            generate_pdf_file(report,unsigned)
            sign_pdf_file(unsigned,signed,cert_path=out/"document.crt",key_path=s/"document.key",chain_path=s/"ca.crt")
            self.assertEqual(verify_report(rid)["status"],"indeterminate")
            (s/"tsa.crt").write_bytes((out/"tsa.crt").read_bytes())
            query(signed,s/"request.tsq")
            respond(s/"request.tsq",Path(str(signed)+".tsr"),s)
            conn = connect(portal,"portal")
            conn.request("GET","/api/reports/"+rid)
            data = json.loads(conn.getresponse().read())
            conn.close()
            self.assertEqual(data["signature_status"],"valid",data)
            self.assertEqual(data["branch_id"],"branch-01")
            self.act("revoke","branch01",serial=self.serials["branch01"],reason="key_compromise")
            conn = connect(api,"api",True)
            with self.assertRaises((ssl.SSLError,ConnectionError)):
                conn.request("GET","/health")
                conn.getresponse()
            conn.close()
            self.act("revoke","tsa",serial=self.serials["tsa"],reason="key_compromise")
            self.assertEqual(verify_report(rid)["status"],"invalid")

if __name__ == "__main__":
    os.umask(0o077)
    unittest.main(verbosity=2)
