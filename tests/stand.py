"""Disposable, single-instance production container with synthetic accounts."""
import contextlib
import json
import os
import secrets
import subprocess
import time
from urllib import error, request


def docker(*args, **kwargs):
    return subprocess.check_output(["docker", *args], text=True, **kwargs).strip()


class Stand:
    def __init__(self, container, passwords):
        self.container = container
        self.passwords = passwords

    def call(self, method, path, token=None, body=None):
        headers = {"Content-Type": "application/json"}
        if token:
            headers["Authorization"] = "Bearer " + token
        payload = json.dumps(body).encode() if body is not None else None
        req = request.Request(self.base + path, payload, headers, method=method)
        try:
            response = request.urlopen(req, timeout=15)
        except error.HTTPError as err:
            response = err
        with response:
            data = response.read()
            return response.status, json.loads(data) if data else None

    def expect(self, code, method, path, token=None, body=None):
        actual, result = self.call(method, path, token, body)
        if actual != code:
            raise AssertionError(f"{method} {path}: expected {code}, got {actual}")
        return result

    def login(self, name):
        return self.expect(200, "POST", "/auth/login", body={
            "login": name, "password": self.passwords[name]})["token"]

    def ready(self):
        port = docker("port", self.container, "8080/tcp").split(":")[-1]
        self.base = "http://127.0.0.1:" + port
        for _ in range(90):
            try:
                self.expect(200, "GET", "/health")
                return
            except (OSError, AssertionError):
                time.sleep(0.25)
        raise RuntimeError("CampusDesk did not become ready")


@contextlib.contextmanager
def stand(*, passwords=None, volume_from=None, network=None, seed=None):
    if passwords is None:
        passwords = {name: secrets.token_hex(24) for name in ("alice", "bob", "operator")}
    env = os.environ.copy()
    args = ["create", "--read-only", "--tmpfs", "/tmp", "--cap-drop", "ALL",
            "--security-opt", "no-new-privileges", "-p", "127.0.0.1::8080"]
    for name, value in passwords.items():
        key = "CAMPUS_" + name.upper() + "_PASSWORD"
        env[key] = value
        args += ["-e", key]
    if volume_from:
        args += ["--volumes-from", volume_from + ":ro"]
    else:
        args += ["-v", "/data"]
    container = docker(*args, "campusdesk:ek3", env=env)
    try:
        if seed:
            docker("cp", str(seed), container + ":/data/store.json")
        docker("start", container)
        service = Stand(container, passwords)
        service.ready()
        if network:
            docker("network", "connect", "--alias", "api", network, container)
        yield service
    finally:
        docker("rm", "-fv", container)
