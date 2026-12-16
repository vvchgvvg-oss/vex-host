#!/usr/bin/env python3
"""Safe local isolation smoke tests for Nexora Cloud.

Uses a fresh temporary DATA_DIR and synthetic users/projects only. Does not
start a web server, execute tenant code, access real user data, or contact Railway.
Run from this directory with: python3 security_smoke_test.py
"""
import os
import tempfile
import unittest
from pathlib import Path

_tmp = tempfile.TemporaryDirectory(prefix="nexora-isolation-test-")
os.environ["DATA_DIR"] = _tmp.name
os.environ["SECRET_KEY"] = "local-smoke-test-only-not-for-deployment"
os.environ["AUTO_MAINTENANCE_ENABLED"] = "0"
os.environ["COOKIE_SECURE"] = "0"

import main  # noqa: E402

A_ID = "demo-project-a"
B_ID = "demo-project-b"


def build_fixture():
    users = {
        "test_alice": {"password": "not-used-in-tests", "role": "user", "servers": [{"server_id": A_ID, "status": "stopped"}]},
        "test_bob": {"password": "not-used-in-tests", "role": "user", "servers": [{"server_id": B_ID, "status": "stopped"}]},
    }
    main.save_users(users)
    for sid, marker in ((A_ID, "PRIVATE_MARKER_ALICE"), (B_ID, "PRIVATE_MARKER_BOB")):
        project = Path(main.get_server_dir(sid))
        project.mkdir(parents=True, exist_ok=True)
        (project / "marker.txt").write_text(marker, encoding="utf-8")


class TenantIsolationSmokeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        build_fixture()
        main.app.config.update(TESTING=True)

    def setUp(self):
        self.client = main.app.test_client()
        with self.client.session_transaction() as sess:
            sess["user"] = "test_alice"
            sess["role"] = "user"

    def test_owner_can_read_own_project_file(self):
        response = self.client.get(f"/api/file/{A_ID}?filename=marker.txt")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json().get("content"), "PRIVATE_MARKER_ALICE")

    def test_owner_cannot_read_another_users_project(self):
        response = self.client.get(f"/api/file/{B_ID}?filename=marker.txt")
        self.assertEqual(response.status_code, 403)
        self.assertNotIn(b"PRIVATE_MARKER_BOB", response.data)

    def test_parent_path_traversal_is_rejected(self):
        response = self.client.get(f"/api/file/{A_ID}?filename=../{B_ID}/marker.txt")
        self.assertEqual(response.status_code, 400)
        self.assertNotIn(b"PRIVATE_MARKER_BOB", response.data)

    def test_symlink_to_other_project_is_rejected(self):
        project_a = Path(main.get_server_dir(A_ID))
        link = project_a / "outside-link"
        try:
            link.symlink_to(Path(main.get_server_dir(B_ID)), target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("Symlink creation is unavailable on this platform")
        response = self.client.get(f"/api/file/{A_ID}?filename=outside-link/marker.txt")
        self.assertEqual(response.status_code, 400)
        self.assertNotIn(b"PRIVATE_MARKER_BOB", response.data)

    def test_anonymous_user_cannot_read_project_file(self):
        self.client.delete_cookie("session")
        response = self.client.get(f"/api/file/{A_ID}?filename=marker.txt")
        self.assertEqual(response.status_code, 401)
        self.assertNotIn(b"PRIVATE_MARKER_ALICE", response.data)

    def test_tenant_code_execution_and_archive_extraction_are_disabled(self):
        self.assertEqual(self.client.post(f"/api/run/{A_ID}").status_code, 503)
        self.assertEqual(self.client.post("/api/command", json={"command": "echo unsafe"}).status_code, 503)
        self.assertEqual(self.client.post(f"/api/unzip/{A_ID}").status_code, 503)
        self.assertFalse(main.ALLOW_UNSAFE_CODE_EXECUTION)


if __name__ == "__main__":
    try:
        unittest.main(verbosity=2)
    finally:
        _tmp.cleanup()
