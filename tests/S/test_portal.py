import subprocess
import threading
import time
import unittest
import urllib.request
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


class PortalTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.process = subprocess.Popen(
            ["python3", str(ROOT / "portal" / "server.py"),
             "--host", "127.0.0.1", "--port", "18080"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        for _ in range(30):
            try:
                urllib.request.urlopen("http://127.0.0.1:18080/health", timeout=0.2)
                return
            except Exception:
                time.sleep(0.1)
        raise RuntimeError("portal did not start")

    @classmethod
    def tearDownClass(cls):
        cls.process.terminate()
        cls.process.wait(timeout=5)

    def test_health_is_synthetic_lab(self):
        with urllib.request.urlopen("http://127.0.0.1:18080/health", timeout=2) as response:
            body = response.read().decode("utf-8")
            self.assertEqual(response.status, 200)
            self.assertIn('"environment":"lab"', body)

    def test_portal_page_renders(self):
        with urllib.request.urlopen("http://127.0.0.1:18080/", timeout=2) as response:
            body = response.read().decode("utf-8")
            self.assertEqual(response.status, 200)
            self.assertIn("Dhrubotara Diagnostics", body)
            self.assertIn("Synthetic lab only", body)

    def test_report_verification_scaffold_accepts_synthetic_id(self):
        request = urllib.request.Request(
            "http://127.0.0.1:18080/verify",
            data=b"report_id=SYN-001",
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            method="POST",
        )
        with urllib.request.urlopen(request, timeout=2) as response:
            body = response.read().decode("utf-8")
            self.assertEqual(response.status, 200)
            self.assertIn("SYN-001", body)


if __name__ == "__main__":
    unittest.main()
