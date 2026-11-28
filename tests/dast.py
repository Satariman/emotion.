"""OWASP ZAP passive requestor passes on the private CampusDesk test network."""
import json
import os
import secrets
import sys
import tempfile
from pathlib import Path

from stand import docker, stand

ZAP = "ghcr.io/zaproxy/zaproxy@sha256:d0fa70b1d435b883ed66ab97f8b50a5406dc75e9fbaeef80a8884293c8f9437c"
BASE = "http://api:8080"


def scan(role, token, routes, network, out):
    requests = [{"url": BASE + path, "method": "GET", "responseCode": code} for path, code in routes]
    plan = {"env": {"contexts": [{"name": "campus", "urls": [BASE]}],
                    "parameters": {"failOnError": True, "failOnWarning": True}},
            "jobs": [{"type": "passiveScan-config", "parameters": {"scanOnlyInScope": True}},
                     {"type": "requestor", "requests": requests},
                     {"type": "passiveScan-wait", "parameters": {"maxDuration": 2}},
                     {"type": "report", "parameters": {"template": "traditional-json",
                               "reportDir": "/tmp", "reportFile": "result.json"}}]}
    env = os.environ.copy()
    auth = []
    if token:
        env["ZAP_AUTH_HEADER_VALUE"] = "Bearer " + token
        auth = ["-e", "ZAP_AUTH_HEADER_VALUE", "-e", "ZAP_AUTH_HEADER_SITE=api"]
    cid = docker("create", "--network", network, *auth, ZAP, "zap.sh", "-cmd", "-silent",
                 "-autorun", "/tmp/plan.yaml", env=env)
    try:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "plan.yaml"
            path.write_text(json.dumps(plan))
            docker("cp", str(path), cid + ":/tmp/plan.yaml")
            docker("start", cid)
            status = docker("wait", cid)
            log = docker("logs", cid)
            if token:
                log = log.replace(token, "[redacted]")
            (out / f"zap-{role}.log").write_text(log + "\n")
            if status != "0":
                raise RuntimeError(f"ZAP {role} returned {status}. See the pass log.")
            report = out / f"zap-{role}.json"
            docker("cp", cid + ":/tmp/result.json", str(report))
            if token and token in report.read_text():
                report.unlink()
                raise RuntimeError("Credential unexpectedly included in ZAP report")
    finally:
        docker("rm", "-fv", cid)


def main(out):
    network = "campus-dast-" + secrets.token_hex(6)
    docker("network", "create", "--internal", network)
    try:
        with stand(network=network) as api:
            alice, operator = api.login("alice"), api.login("operator")
            ticket = api.expect(201, "POST", "/tickets", alice, {"title": "Display", "description": "Check cable"})
            routes = [("/health", 200), ("/me", 200), ("/resources", 200), ("/bookings", 200),
                      ("/tickets/" + ticket["id"], 200)]
            scan("anon", None, [("/health", 200), ("/resources", 401), ("/bookings", 401)], network, out)
            scan("user", alice, routes + [("/bookings/audit", 403)], network, out)
            scan("operator", operator, routes + [("/bookings/audit", 200), ("/audit", 200)], network, out)
    finally:
        docker("network", "rm", network)


if __name__ == "__main__":
    dest = Path(sys.argv[1] if len(sys.argv) > 1 else "artifacts")
    dest.mkdir(parents=True, exist_ok=True)
    main(dest)
