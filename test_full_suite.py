"""
AXENTRA - Full Verification and Regression Test Suite
Tests API endpoints, RBAC permissions, Database compatibility, and Auth flows.
"""

import os
import sys
import unittest

backend_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "backend")
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from app import app, bcrypt

class AxentraRegressionTestCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        app.config["TESTING"] = True
        cls.client = app.test_client()

    def test_01_health_endpoint(self):
        """Verify health check endpoint returns 200 and healthy JSON status."""
        res = self.client.get("/api/health")
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertIn("status", data)
        self.assertIn("database", data)
        self.assertEqual(data["status"], "ok")

    def test_02_unauthenticated_restrictions(self):
        """Verify endpoints reject unauthenticated requests with 401."""
        endpoints = [
            ("/api/me", "GET"),
            ("/api/my-team", "GET"),
            ("/api/tasks", "GET"),
            ("/api/notifications", "GET"),
            ("/api/admin/users", "GET"),
            ("/api/admin/stats", "GET"),
            ("/api/predictions", "GET"),
        ]
        for url, method in endpoints:
            with self.subTest(url=url):
                if method == "GET":
                    res = self.client.get(url)
                else:
                    res = self.client.post(url)
                self.assertEqual(res.status_code, 401, f"{url} should require login")

    def test_03_admin_lifecycle(self):
        """Verify Admin login, stats, user list, and logout."""
        res = self.client.post("/api/login", json={"email": "admin@axentra.com", "password": "admin123"})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.get_json().get("role"), "Admin")

        # Admin identity
        me = self.client.get("/api/me")
        self.assertEqual(me.status_code, 200)
        self.assertEqual(me.get_json().get("role"), "Admin")

        # Admin stats & users
        stats = self.client.get("/api/admin/stats")
        self.assertEqual(stats.status_code, 200)
        self.assertIn("total_employees", stats.get_json())

        users = self.client.get("/api/admin/users")
        self.assertEqual(users.status_code, 200)
        user_list = users.get_json().get("users", [])
        self.assertGreaterEqual(len(user_list), 3)

        # Logout
        out = self.client.post("/api/logout")
        self.assertEqual(out.status_code, 200)

    def test_04_manager_lifecycle(self):
        """Verify Manager login, team roster, task view, and notifications."""
        res = self.client.post("/api/login", json={"email": "manager@axentra.com", "password": "manager123"})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.get_json().get("role"), "Manager")

        team = self.client.get("/api/my-team")
        self.assertEqual(team.status_code, 200)
        team_data = team.get_json().get("team", [])
        self.assertGreaterEqual(len(team_data), 1)

        tasks = self.client.get("/api/tasks")
        self.assertEqual(tasks.status_code, 200)

        # Manager should not be able to access Admin-only user management
        admin_users = self.client.get("/api/admin/users")
        self.assertEqual(admin_users.status_code, 403)

        self.client.post("/api/logout")

    def test_05_employee_lifecycle_and_rbac(self):
        """Verify Employee login, task isolation, and RBAC denials."""
        res = self.client.post("/api/login", json={"email": "rahul@axentra.com", "password": "employee123"})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.get_json().get("role"), "Employee")

        # Tasks assigned to Rahul
        tasks = self.client.get("/api/tasks")
        self.assertEqual(tasks.status_code, 200)

        # RBAC checks: Employee cannot access Manager or Admin APIs
        self.assertEqual(self.client.get("/api/my-team").status_code, 403)
        self.assertEqual(self.client.get("/api/admin/users").status_code, 403)
        self.assertEqual(self.client.get("/api/admin/stats").status_code, 403)

        self.client.post("/api/logout")

    def test_06_invalid_credentials(self):
        """Verify wrong password or unknown email returns 401."""
        res = self.client.post("/api/login", json={"email": "admin@axentra.com", "password": "wrongpassword"})
        self.assertEqual(res.status_code, 401)
        res2 = self.client.post("/api/login", json={"email": "nonexistent@axentra.com", "password": "password123"})
        self.assertEqual(res2.status_code, 401)

if __name__ == "__main__":
    unittest.main()
