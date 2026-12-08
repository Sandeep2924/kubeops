import json
import threading
import time
import urllib.error
import urllib.request
from http.server import HTTPServer
import unittest

import main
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

    def test_dashboard_html_and_security_headers(self):
        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/") as resp:
            self.assertEqual(resp.status, 200)
            self.assertEqual(resp.headers.get("X-Content-Type-Options"), "nosniff")
            self.assertEqual(resp.headers.get("X-Frame-Options"), "DENY")
            self.assertIn("default-src 'self'", resp.headers.get("Content-Security-Policy", ""))
            html = resp.read().decode()
            self.assertIn("KubeOps Control Plane", html)

    def test_overview_and_deploy_validation(self):
        with urllib.request.urlopen(f"http://127.0.0.1:{self.port}/api/overview") as resp:
            self.assertEqual(resp.status, 200)
            data = json.loads(resp.read().decode())
            self.assertEqual(len(data["namespaces"]), 10)
            self.assertIn("prod", data["environments"])

        # Valid semver deploy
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

        # Invalid semver rejected with 400
        bad_req = urllib.request.Request(
            f"http://127.0.0.1:{self.port}/api/deploy",
            data=json.dumps({"environment": "staging", "version": "bad;rm -rf /"}).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            urllib.request.urlopen(bad_req)
        self.assertEqual(ctx.exception.code, 400)

    def test_deploy_bearer_auth(self):
        prev_token = main.API_TOKEN
        main.API_TOKEN = "super-secret-token"
        try:
            unauth_req = urllib.request.Request(
                f"http://127.0.0.1:{self.port}/api/deploy",
                data=json.dumps({"environment": "dev", "version": "1.2.1"}).encode(),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                urllib.request.urlopen(unauth_req)
            self.assertEqual(ctx.exception.code, 401)

            auth_req = urllib.request.Request(
                f"http://127.0.0.1:{self.port}/api/deploy",
                data=json.dumps({"environment": "dev", "version": "1.2.1"}).encode(),
                headers={
                    "Content-Type": "application/json",
                    "Authorization": "Bearer super-secret-token",
                },
                method="POST",
            )
            with urllib.request.urlopen(auth_req) as resp:
                self.assertEqual(resp.status, 200)
        finally:
            main.API_TOKEN = prev_token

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
