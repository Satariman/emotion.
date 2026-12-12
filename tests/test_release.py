import base64
import concurrent.futures
import hashlib
import secrets
import struct
import json
import tempfile
import threading
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlencode

from stand import docker, stand


class CampusRelease(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture = stand()
        cls.api = cls.fixture.__enter__()
        cls.addClassCleanup(cls.fixture.__exit__, None, None, None)
        cls.alice, cls.bob, cls.operator = map(cls.api.login, ("alice", "bob", "operator"))
        cls.start = datetime.now(timezone.utc) + timedelta(days=2)

    def slot(self, *ids, hour=0):
        start = self.start + timedelta(hours=hour)
        return dict(resourceIds=ids, start=start.isoformat(), end=(start + timedelta(hours=1)).isoformat())

    def test_booking_visibility_maintenance_and_intervals(self):
        e = self.api.expect
        e(401, "GET", "/resources")
        self.assertEqual(len(e(200, "GET", "/resources?kind=desk", self.bob)), 2)
        slot = self.slot("a201", "p01")
        query = "/resources?" + urlencode({k: slot[k] for k in ("start", "end")})
        booking = e(201, "POST", "/bookings", self.alice, slot)
        path = "/bookings/" + booking["id"]
        self.assertEqual(booking["ownerId"], e(200, "GET", "/me", self.alice)["id"])
        self.assertEqual(e(200, "GET", path, self.operator), booking)
        self.assertNotIn(booking, e(200, "GET", "/bookings", self.bob))
        self.assertTrue({"a201", "p01"}.isdisjoint(r["id"] for r in e(200, "GET", query, self.bob)))
        audit = e(200, "GET", "/bookings/audit", self.operator)
        e(404, "GET", path, self.bob)
        e(404, "POST", path + "/cancel", self.bob)
        e(403, "POST", "/maintenance", self.bob, slot)
        e(403, "GET", "/bookings/audit", self.bob)
        e(409, "POST", "/maintenance", self.operator, slot)
        for invalid in [dict(ownerId=booking["ownerId"]), dict(resourceIds=["p01", "p01"]),
                        dict(resourceIds=["missing"]), dict(end=slot["start"]), dict(resourceIds=[]),
                        dict(start=(self.start - timedelta(days=3)).isoformat()),
                        dict(end=(self.start + timedelta(hours=13)).isoformat()),
                        dict(start=(self.start + timedelta(days=90)).isoformat(),
                             end=(self.start + timedelta(days=90, hours=1)).isoformat())]:
            e(400, "POST", "/bookings", self.bob, dict(slot, **invalid))
        self.assertEqual(e(200, "GET", "/bookings/audit", self.operator), audit)
        self.assertTrue(e(200, "POST", path + "/cancel", self.alice)["cancelled"])
        e(409, "POST", path + "/cancel", self.alice)
        block = e(201, "POST", "/maintenance", self.operator, slot)
        e(409, "POST", "/bookings", self.bob, self.slot("p01"))
        e(201, "POST", "/bookings", self.bob, self.slot("p01", hour=1))
        e(200, "POST", "/bookings/" + block["id"] + "/cancel", self.operator)
        self.assertIn("p01", [r["id"] for r in e(200, "GET", query, self.bob)])

    def test_parallel_overlapping_bundles(self):
        # Both sets need the same projector but have different secondary resources.
        ids = ["a305", "w02"] * 4
        gate = threading.Barrier(len(ids))
        before = self.api.expect(200, "GET", "/bookings/audit", self.operator)

        def reserve(secondary):
            gate.wait(timeout=10)
            return self.api.call("POST", "/bookings", self.alice, self.slot("p01", secondary, hour=4))

        with concurrent.futures.ThreadPoolExecutor(len(ids)) as pool:
            outcomes = list(pool.map(reserve, ids))
        self.assertEqual(sorted(code for code, _ in outcomes), [201] + [409] * 7)
        winner = next(body for code, body in outcomes if code == 201)
        after = self.api.expect(200, "GET", "/bookings/audit", self.operator)
        self.assertEqual(len(after), len(before) + 1)
        self.assertEqual(after[-1]["bookingId"], winner["id"])
        free = next(i for i in ids if i not in winner["resourceIds"])
        self.api.expect(201, "POST", "/bookings", self.bob, self.slot(free, hour=4))
        print("Bundle race: 8 requests, 1 created, 7 conflicts, 1 audit event, losing secondary resource free.", flush=True)

    def test_ticket_lifecycle_and_access(self):
        e = self.api.expect
        data = {"title": "Projector", "description": "Check connection"}
        e(400, "POST", "/tickets", self.alice, dict(data, role="operator"))
        e(413, "POST", "/tickets", self.alice, dict(data, description="x" * 17000))
        t = e(201, "POST", "/tickets", self.alice, data)
        path = "/tickets/" + t["id"]
        self.assertNotIn(t, e(200, "GET", "/tickets", self.bob))
        e(404, "GET", path, self.bob)
        e(404, "GET", path + "/comments", self.bob)
        e(404, "POST", path + "/comments", self.bob, {"text": "test", "expectedVersion": 1})
        e(403, "GET", "/audit", self.alice)
        e(403, "PATCH", path + "/status", self.alice, {"status": "InProgress", "expectedVersion": 1})
        e(403, "PATCH", path, self.operator, dict(data, expectedVersion=1))
        e(200, "PATCH", path, self.alice, dict(data, expectedVersion=1))
        e(409, "PATCH", path, self.alice, dict(data, expectedVersion=1))
        e(200, "PATCH", path + "/status", self.operator, {"status": "InProgress", "expectedVersion": 2})
        e(409, "PATCH", path, self.alice, dict(data, expectedVersion=3))
        e(200, "POST", path + "/comments", self.alice, {"text": "Checked", "expectedVersion": 3})
        e(200, "PATCH", path + "/status", self.operator, {"status": "Resolved", "expectedVersion": 4})
        e(409, "POST", path + "/comments", self.alice, {"text": "Late", "expectedVersion": 5})
        events = [row for row in e(200, "GET", "/audit", self.operator) if row["ticketId"] == t["id"]]
        self.assertEqual([row["ticketVersion"] for row in events], list(range(1, 6)))

    def test_concurrent_ticket_updates(self):
        e = self.api.expect
        fields = {"title": "Lamp", "description": "Check bulb"}
        ticket = e(201, "POST", "/tickets", self.alice, fields)
        path = "/tickets/" + ticket["id"]
        barrier = threading.Barrier(2)

        def change(endpoint, actor, data):
            barrier.wait(timeout=10)
            return self.api.call("PATCH", endpoint, actor, dict(data, expectedVersion=1))[0]

        with concurrent.futures.ThreadPoolExecutor(2) as pool:
            edit = pool.submit(change, path, self.alice, dict(fields, title="Updated"))
            advance = pool.submit(change, path + "/status", self.operator, {"status": "InProgress"})
            self.assertEqual(sorted([edit.result(), advance.result()]), [200, 409])
        current = e(200, "GET", path, self.alice)
        self.assertIn((current["title"], current["status"]), [("Updated", "New"), ("Lamp", "InProgress")])
        self.assertEqual(current["version"], 2)
        events = [row for row in e(200, "GET", "/audit", self.operator) if row["ticketId"] == ticket["id"]]
        self.assertEqual([row["ticketVersion"] for row in events], [1, 2])

    def test_session_and_storage_failure(self):
        # This test owns its volume. The writable service stops before the read-only one opens it.
        with stand() as api, tempfile.TemporaryDirectory() as tmp:
            token = api.login("alice")
            self.assertEqual(set(api.expect(200, "GET", "/me", token)), {"id", "login", "role"})
            booking = api.expect(201, "POST", "/bookings", token, self.slot("w01"))
            ticket = api.expect(201, "POST", "/tickets", token, {"title": "Screen", "description": "Offline"})
            ticket_path = "/tickets/" + ticket["id"]
            api.expect(200, "POST", ticket_path + "/comments", token, {"text": "Reported", "expectedVersion": 1})
            api.expect(204, "POST", "/auth/logout", token)
            api.expect(401, "GET", "/me", token)
            token = api.login("alice")
            docker("restart", api.container)
            api.ready()
            api.expect(401, "GET", "/me", token)
            op = api.login("operator")
            audit = api.expect(200, "GET", "/bookings/audit", op)
            self.assertEqual(api.expect(200, "GET", ticket_path, op)["version"], 2)
            comments = api.expect(200, "GET", ticket_path + "/comments", op)
            self.assertEqual([c["text"] for c in comments], ["Reported"])
            ticket_audit = api.expect(200, "GET", "/audit", op)
            self.assertEqual([a["ticketVersion"] for a in ticket_audit], [1, 2])
            self.assertEqual([booking], api.expect(200, "GET", "/bookings", op))
            path = Path(tmp) / "state.json"
            docker("cp", api.container + ":/data/store.json", str(path))
            original = path.read_bytes()
            self.assertTrue(all(x.encode() not in original for x in [token, op, *api.passwords.values()]))
            docker("stop", api.container)
            with stand(passwords=api.passwords, volume_from=api.container) as ro:
                owner, operator = ro.login("alice"), ro.login("operator")
                self.assertEqual(ro.expect(500, "POST", "/bookings/" + booking["id"] + "/cancel", owner),
                                 {"error": "internal_error"})
                ro.expect(500, "POST", ticket_path + "/comments", owner, {"text": "Lost", "expectedVersion": 2})
                self.assertEqual(ro.expect(200, "GET", ticket_path + "/comments", owner), comments)
                self.assertEqual(ro.expect(200, "GET", "/audit", operator), ticket_audit)
                self.assertEqual(ro.expect(200, "GET", "/bookings", owner), [booking])
                self.assertEqual(ro.expect(200, "GET", "/bookings/audit", operator), audit)
                docker("cp", ro.container + ":/data/store.json", str(path))
                self.assertEqual(path.read_bytes(), original)

    def test_legacy_store(self):
        with tempfile.TemporaryDirectory() as tmp:
            uid = "00000000-0000-4000-8000-000000000001"
            tid = "00000000-0000-4000-8000-000000000002"
            path = Path(tmp) / "store.json"
            previous = secrets.token_hex(18)
            salt = secrets.token_bytes(16)
            digest = hashlib.pbkdf2_hmac("sha512", previous.encode(), salt, 210000, 32)
            old_hash = base64.b64encode(b"\x01" + struct.pack(">III", 2, 210000, len(salt)) + salt + digest).decode()
            path.write_text(json.dumps({"users": [{"id": uid, "login": "alice", "role": "user",
                "passwordHash": old_hash, "active": True}], "tickets": [{"id": tid, "ownerId": uid,
                "title": "Legacy", "description": "Saved", "status": "New", "version": 1,
                "createdAt": self.start.isoformat(), "comments": []}], "audit": []}))
            with stand(seed=path) as api:
                api.expect(401, "POST", "/auth/login", body={"login": "alice", "password": previous})
                alice = api.login("alice")
                self.assertEqual(api.expect(200, "GET", "/tickets/" + tid, alice)["ownerId"], uid)
                self.assertEqual(api.expect(200, "GET", "/bookings", alice), [])
                api.expect(201, "POST", "/bookings", alice, self.slot("p01"))

    def test_login_limit_and_uniform_errors(self):
        with stand() as api:
            outcomes = [api.call("POST", "/auth/login", body={"login": login, "password": "invalid"})
                        for login in ["alice", "unknown"] * 5]
            self.assertTrue(all(result == (401, {"error": "invalid_credentials"}) for result in outcomes))
            api.expect(429, "POST", "/auth/login", body={"login": "alice", "password": "invalid"})

    def test_logout_preserves_other_session_and_access(self):
        # A logout test with one token cannot detect revocation of every session.
        with stand() as api:
            first = api.login("alice")
            second = api.login("alice")
            self.assertNotEqual(first, second)
            before = api.expect(200, "GET", "/me", second)
            api.expect(204, "POST", "/auth/logout", first)
            api.expect(401, "GET", "/me", first)
            self.assertEqual(api.expect(200, "GET", "/me", second), before)
            ticket = api.expect(201, "POST", "/tickets", second,
                                {"title": "Session isolation", "description": "Independent session"})
            self.assertEqual(ticket["ownerId"], before["id"])
            api.expect(204, "POST", "/auth/logout", second)
            api.expect(401, "GET", "/me", second)
            print("Session isolation: logout revoked only its token; second session read and created a ticket.", flush=True)


if __name__ == "__main__":
    unittest.main(verbosity=2)
