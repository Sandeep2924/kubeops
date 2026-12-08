import json
import threading
import time
import urllib.request
from http.server import HTTPServer
import unittest

from main import KubeOpsHandler


class TestKubeOpsApp(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = HTTPServer(("127.0.0.1", 0), KubeOpsHandler)
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        time.sleep(0.1)

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def test_dashboard_html(self):
        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/") as resp:
            self.assertEqual(resp.status, 200)
            html = resp.read().decode()
            self.assertIn("KubeOps Control Plane", html)

    def test_overview_and_deploy(self):
        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/api/overview") as resp:
            self.assertEqual(resp.status, 200)
            data = json.loads(resp.read().decode())
            self.assertEqual(len(data["namespaces"]), 10)
            self.assertIn("prod", data["environments"])

        req = urllib.request.Request(
            f"http://127.0.0.1:{self.port}/api/deploy",
            data=json.dumps({"environment": "staging", "version": "1.2.0"}).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req) as resp:
            self.assertEqual(resp.status, 200)
            body = json.loads(resp.read().decode())
            self.assertEqual(body["state"]["version"], "1.2.0")

    def test_healthz(self):
        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/healthz") as resp:
            self.assertEqual(resp.status, 200)
            data = json.loads(resp.read().decode())
            self.assertEqual(data["status"], "healthy")

    def test_metrics(self):
        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/metrics") as resp:
            self.assertEqual(resp.status, 200)
            body = resp.read().decode()
            self.assertIn("kubeops_http_requests_total", body)
            self.assertIn("kubeops_uptime_seconds", body)


if __name__ == "__main__":
    unittest.main()
