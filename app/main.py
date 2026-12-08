from http.server import HTTPServer, BaseHTTPRequestHandler
import hmac
import json
import mimetypes
import os
import re
import threading
import time
from pathlib import Path

START_TIME = time.time()
REQUEST_COUNT = 0
ERROR_COUNT = 0
LOCK = threading.Lock()
APP_VERSION = os.getenv("APP_VERSION", "1.0.0")
ENVIRONMENT = os.getenv("ENVIRONMENT", "dev")
API_TOKEN = os.getenv("KUBEOPS_API_TOKEN", "")
MAX_BODY_BYTES = 4096
SEMVER_RE = re.compile(r"^[0-9]+\.[0-9]+\.[0-9]+(?:-[a-zA-Z0-9.-]+)?$")
STATIC_DIR = Path(__file__).resolve().parent / "static"

ENVIRONMENTS = {
    "dev": {"replicas": 2, "ready": 2, "version": APP_VERSION, "sync": "Synced", "health": "Healthy"},
    "staging": {"replicas": 3, "ready": 3, "version": APP_VERSION, "sync": "Synced", "health": "Healthy"},
    "prod": {"replicas": 5, "ready": 5, "version": APP_VERSION, "sync": "Synced", "health": "Healthy"},
}

NAMESPACES = [
    {"name": "auth-svc", "team": "platform", "pss": "restricted", "rbac": "enforced", "netpol": "default-deny"},
    {"name": "billing-svc", "team": "payments", "pss": "restricted", "rbac": "enforced", "netpol": "default-deny"},
    {"name": "catalog-svc", "team": "commerce", "pss": "restricted", "rbac": "enforced", "netpol": "default-deny"},
    {"name": "checkout-svc", "team": "commerce", "pss": "restricted", "rbac": "enforced", "netpol": "default-deny"},
    {"name": "inventory-svc", "team": "supply", "pss": "restricted", "rbac": "enforced", "netpol": "default-deny"},
    {"name": "notification-svc", "team": "platform", "pss": "restricted", "rbac": "enforced", "netpol": "default-deny"},
    {"name": "order-svc", "team": "commerce", "pss": "restricted", "rbac": "enforced", "netpol": "default-deny"},
    {"name": "payment-svc", "team": "payments", "pss": "restricted", "rbac": "enforced", "netpol": "default-deny"},
    {"name": "search-svc", "team": "discovery", "pss": "restricted", "rbac": "enforced", "netpol": "default-deny"},
    {"name": "user-svc", "team": "platform", "pss": "restricted", "rbac": "enforced", "netpol": "default-deny"},
]


class KubeOpsHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        global REQUEST_COUNT, ERROR_COUNT
        with LOCK:
            REQUEST_COUNT += 1

        if self.path == "/healthz":
            self._respond_json(200, {"status": "healthy"})
        elif self.path == "/readyz":
            self._respond_json(200, {"status": "ready"})
        elif self.path == "/api/overview":
            uptime = round(time.time() - START_TIME, 2)
            with LOCK:
                reqs = REQUEST_COUNT
                errs = ERROR_COUNT
                envs = {k: dict(v) for k, v in ENVIRONMENTS.items()}
            error_rate = round((errs / reqs) * 100, 2) if reqs else 0.0
            self._respond_json(
                200,
                {
                    "service": "kubeops-api",
                    "version": APP_VERSION,
                    "environment": ENVIRONMENT,
                    "uptime_seconds": uptime,
                    "requests_total": reqs,
                    "errors_total": errs,
                    "error_rate_pct": error_rate,
                    "environments": envs,
                    "namespaces": NAMESPACES,
                },
            )
        elif self.path == "/metrics":
            uptime = time.time() - START_TIME
            with LOCK:
                reqs = REQUEST_COUNT
                errs = ERROR_COUNT
            metrics = (
                "# HELP kubeops_http_requests_total Total HTTP requests\n"
                "# TYPE kubeops_http_requests_total counter\n"
                f'kubeops_http_requests_total{{env="{ENVIRONMENT}",version="{APP_VERSION}"}} {reqs}\n'
                "# HELP kubeops_http_errors_total Total HTTP errors\n"
                "# TYPE kubeops_http_errors_total counter\n"
                f'kubeops_http_errors_total{{env="{ENVIRONMENT}",version="{APP_VERSION}"}} {errs}\n'
                "# HELP kubeops_uptime_seconds Application uptime in seconds\n"
                "# TYPE kubeops_uptime_seconds gauge\n"
                f'kubeops_uptime_seconds{{env="{ENVIRONMENT}"}} {uptime:.2f}\n'
            )
            self._respond_bytes(200, "text/plain; version=0.0.4", metrics.encode("utf-8"))
        elif self.path == "/" or self.path == "/index.html":
            self._serve_static("index.html")
        elif self.path.startswith("/static/"):
            rel = self.path[len("/static/"):].split("?")[0]
            self._serve_static(rel)
        else:
            with LOCK:
                ERROR_COUNT += 1
            self._respond_json(404, {"error": "Not Found"})

    def do_POST(self):
        global REQUEST_COUNT, ERROR_COUNT
        with LOCK:
            REQUEST_COUNT += 1

        if self.path == "/api/deploy":
            if API_TOKEN and not self._is_authorized():
                with LOCK:
                    ERROR_COUNT += 1
                self._respond_json(401, {"error": "Unauthorized"})
                return

            length = int(self.headers.get("Content-Length", "0"))
            if length > MAX_BODY_BYTES:
                with LOCK:
                    ERROR_COUNT += 1
                self._respond_json(413, {"error": "Payload too large"})
                return

            raw = self.rfile.read(length) if length > 0 else b"{}"
            try:
                payload = json.loads(raw.decode("utf-8"))
            except json.JSONDecodeError:
                with LOCK:
                    ERROR_COUNT += 1
                self._respond_json(400, {"error": "Invalid JSON"})
                return

            env = payload.get("environment", "dev")
            new_version = str(payload.get("version", "")).strip()
            if not SEMVER_RE.match(new_version):
                with LOCK:
                    ERROR_COUNT += 1
                self._respond_json(400, {"error": "Version must follow semver (e.g. 1.0.1)"})
                return

            with LOCK:
                if env not in ENVIRONMENTS:
                    ERROR_COUNT += 1
                    self._respond_json(400, {"error": f"Unknown environment: {env}"})
                    return
                ENVIRONMENTS[env]["version"] = new_version
                ENVIRONMENTS[env]["sync"] = "Synced"
                ENVIRONMENTS[env]["health"] = "Healthy"
                updated = dict(ENVIRONMENTS[env])

            self._respond_json(
                200,
                {
                    "message": f"Zero-downtime rolling update completed for {env}",
                    "strategy": "RollingUpdate (maxUnavailable=0, maxSurge=1)",
                    "environment": env,
                    "state": updated,
                },
            )
        else:
            with LOCK:
                ERROR_COUNT += 1
            self._respond_json(404, {"error": "Not Found"})

    def _is_authorized(self) -> bool:
        auth = self.headers.get("Authorization", "")
        if not auth.startswith("Bearer "):
            return False
        token = auth[len("Bearer "):].strip()
        return hmac.compare_digest(token, API_TOKEN)

    def _serve_static(self, rel_path: str):
        safe_path = (STATIC_DIR / rel_path).resolve()
        if not str(safe_path).startswith(str(STATIC_DIR.resolve())) or not safe_path.is_file():
            with LOCK:
                ERROR_COUNT += 1
            self._respond_json(404, {"error": "Asset not found"})
            return
        mime_type, _ = mimetypes.guess_type(str(safe_path))
        self._respond_bytes(200, mime_type or "application/octet-stream", safe_path.read_bytes())

    def _respond_json(self, code: int, data: dict):
        self._respond_bytes(code, "application/json", json.dumps(data).encode("utf-8"))

    def _respond_bytes(self, code: int, content_type: str, body: bytes):
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; style-src 'self'; script-src 'self'; object-src 'none'; frame-ancestors 'none'",
        )
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args):
        return


def run():
    port = int(os.getenv("PORT", "8080"))
    server = HTTPServer(("0.0.0.0", port), KubeOpsHandler)
    print(f"KubeOps Web App & API listening on http://localhost:{port} (env={ENVIRONMENT}, version={APP_VERSION})")
    server.serve_forever()


if __name__ == "__main__":
    run()
