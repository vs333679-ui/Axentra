import sys
import os
import unittest
from unittest.mock import MagicMock, PropertyMock, patch

# Ensure backend directory is in python path
backend_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "backend")
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from app import app, bcrypt

class SmartMockCursor:
    def __init__(self, pwd_hash):
        self.pwd_hash = pwd_hash
        self.last_query = ""
        self.lastrowid = 101
        self.executed_queries = []

    def execute(self, query, params=None):
        self.last_query = query
        self.executed_queries.append((query, params))

    def fetchone(self):
        q = self.last_query.strip()
        q_upper = q.upper()

        if "SHOW TABLES LIKE" in q_upper or "SHOW COLUMNS FROM" in q_upper:
            return ("column_or_table_match",)

        if "FROM USERS WHERE EMAIL" in q_upper:
            return (1, "vaishali@example.com", self.pwd_hash, "Admin", "Vaishali Singh")

        if "SELECT PASSWORD_HASH FROM USERS WHERE ID" in q_upper:
            return (self.pwd_hash,)

        if "FROM USERS WHERE ID" in q_upper and "ROLE" in q_upper:
            return (1, "Vaishali Singh", "vaishali@example.com", "Admin")

        if "SELECT ID, NAME, MANAGER_ID FROM USERS WHERE ID" in q_upper:
            return (3, "Rahul Sharma", 2)

        if "WHERE T.ID = %S" in q_upper:
            return ("Build Secure API Gateway", 3, 2, "Rahul Sharma", "Divyansh Singh")

        if "FROM TASKS WHERE ID =" in q_upper or "FROM TASKS WHERE ID = %S" in q_upper:
            return (101, "Build Secure API Gateway", 3, 2, "Pending")

        if "SELECT COUNT(*) FROM USERS WHERE LOWER(TRIM(ROLE)) = 'EMPLOYEE'" in q_upper:
            return (2,)

        if "SELECT COUNT(*) FROM USERS WHERE LOWER(TRIM(ROLE)) = 'MANAGER'" in q_upper:
            return (1,)

        if "SELECT COUNT(*) FROM USERS" in q_upper:
            return (4,)

        if "SELECT COUNT(*) FROM TASKS WHERE STATUS = 'COMPLETED'" in q_upper:
            return (2,)

        if "SELECT COUNT(*) FROM TASKS WHERE STATUS = 'IN PROGRESS'" in q_upper:
            return (1,)

        if "SELECT COUNT(*) FROM TASKS WHERE STATUS = 'PENDING'" in q_upper:
            return (2,)

        if "SELECT COUNT(*) FROM TASKS WHERE STATUS != 'COMPLETED' AND DEADLINE < CURDATE()" in q_upper:
            return (0,)

        if "SELECT COUNT(*) FROM TASKS WHERE STATUS != 'COMPLETED'" in q_upper:
            return (3,)

        if "SELECT COUNT(*) FROM TASKS WHERE PRIORITY = 'HIGH'" in q_upper:
            return (1,)

        if "SELECT COUNT(*) FROM TASKS WHERE PRIORITY = 'MEDIUM'" in q_upper:
            return (2,)

        if "SELECT COUNT(*) FROM TASKS WHERE PRIORITY = 'LOW'" in q_upper:
            return (2,)

        if "SELECT COUNT(*) FROM TASKS" in q_upper:
            return (5,)

        return ("match",)

    def fetchall(self):
        q_upper = self.last_query.upper()

        if "FROM USERS U" in q_upper and "LEFT JOIN USERS M" in q_upper:
            return [
                (1, "Vaishali Singh", "vaishali@example.com", "Admin", "Executive", None, None, "2026-01-01"),
                (2, "Divyansh Singh", "divyansh@example.com", "Manager", "Technology", None, None, "2026-01-01"),
                (3, "Rahul Sharma", "rahul@example.com", "Employee", "Development", 2, "Divyansh Singh", "2026-01-01")
            ]

        if "FROM USERS WHERE MANAGER_ID =" in q_upper:
            return [
                (3, "Rahul Sharma", "rahul@example.com", "Employee", "Development")
            ]

        if "GROUP BY DEPARTMENT" in q_upper:
            return [
                ("Development", 2),
                ("Marketing", 1)
            ]

        if "FROM NOTIFICATIONS" in q_upper:
            return [
                ("Sprint Alert", "Task completed by employee", "2026-11-24 10:00:00", "task_status", 1, 0)
            ]

        if "FROM TASKS T" in q_upper and "JOIN USERS U" in q_upper:
            return [
                (101, "Build Secure API Gateway", "Pending", "High", "2026-12-01", "Rahul Sharma")
            ]

        return []

    def close(self):
        pass


class TestAxentraSystem(unittest.TestCase):
    def setUp(self):
        app.config["TESTING"] = True
        app.config["SECRET_KEY"] = "axentra-test-secret"
        self.app_ctx = app.app_context()
        self.app_ctx.push()
        self.client = app.test_client()
        self.test_pwd = "password123"
        self.pwd_hash = bcrypt.generate_password_hash(self.test_pwd).decode("utf-8")
        self.mock_cursor = SmartMockCursor(self.pwd_hash)

    def tearDown(self):
        self.app_ctx.pop()

    def test_frontend_files_integrity_and_branding(self):
        """Verify all HTML files exist, have proper AXENTRA branding, and no obsolete branding."""
        html_files = [
            "index.html",
            "login.html",
            "dashboard.html",
            "manager-dashboard.html",
            "employee-dashboard.html",
            "employees.html",
            "analytics.html",
            "predictions.html",
            "ai-assistant.html",
            "reports.html",
            "settings.html"
        ]
        base_dir = os.path.dirname(os.path.abspath(__file__))
        
        for fname in html_files:
            fpath = os.path.join(base_dir, fname)
            self.assertTrue(os.path.exists(fpath), f"File {fname} must exist")
            with open(fpath, "r", encoding="utf-8") as f:
                content = f.read()
                
            # Verify AXENTRA branding
            self.assertIn("AXENTRA", content, f"{fname} must feature AXENTRA branding")
            
            # Verify no user-visible Office AI / OfficeIQ
            lower_content = content.lower()
            self.assertNotIn("office ai | work smarter", lower_content, f"Old branding in {fname}")

    @patch("flask_mysqldb.MySQL.connection", new_callable=PropertyMock)
    def test_login_flow_and_me(self, mock_conn_prop):
        """Test authentication flow for Employee, Manager, and Admin."""
        mock_conn = MagicMock()
        mock_conn_prop.return_value = mock_conn
        mock_conn.cursor.return_value = self.mock_cursor

        # POST /api/login
        res = self.client.post("/api/login", json={
            "email": "vaishali@example.com",
            "password": "password123"
        })
        self.assertEqual(res.status_code, 200)
        data = res.get_json()
        self.assertEqual(data["role"], "Admin")
        self.assertEqual(data["user"]["name"], "Vaishali Singh")

        # GET /api/me
        res_me = self.client.get("/api/me")
        self.assertEqual(res_me.status_code, 200)
        me_data = res_me.get_json()
        self.assertEqual(me_data["email"], "vaishali@example.com")
        self.assertEqual(me_data["role"], "Admin")

        # POST /api/logout
        res_logout = self.client.post("/api/logout")
        self.assertEqual(res_logout.status_code, 200)

        # Confirm logged out
        res_after = self.client.get("/api/me")
        self.assertEqual(res_after.status_code, 401)

    @patch("flask_mysqldb.MySQL.connection", new_callable=PropertyMock)
    def test_task_assignment_and_employee_manager_admin_notifications(self, mock_conn_prop):
        """Test complete workflow: Manager assigns task -> Employee notified -> Employee updates status -> Manager & Admin notified."""
        mock_conn = MagicMock()
        mock_conn_prop.return_value = mock_conn
        mock_conn.cursor.return_value = self.mock_cursor

        # 1. Login as Manager (Divyansh Singh, id=2)
        with self.client.session_transaction() as sess:
            sess["user_id"] = 2
            sess["name"] = "Divyansh Singh"
            sess["role"] = "Manager"
            sess["email"] = "divyansh@example.com"

        # Manager assigns task to Employee (id=3)
        res = self.client.post("/api/tasks", json={
            "title": "Build Secure API Gateway",
            "employee_id": 3,
            "priority": "High",
            "deadline": "2026-12-01",
            "description": "Implement authentication middleware."
        })
        self.assertEqual(res.status_code, 201)
        notif_calls = [q for q, p in self.mock_cursor.executed_queries if "INSERT INTO notifications" in q]
        self.assertTrue(len(notif_calls) >= 1, "Task assignment must trigger notification")

        # 2. Login as Employee (Rahul Sharma, id=3)
        with self.client.session_transaction() as sess:
            sess["user_id"] = 3
            sess["name"] = "Rahul Sharma"
            sess["role"] = "Employee"
            sess["email"] = "rahul@example.com"

        # Employee updates status to 'Completed'
        res_status = self.client.put("/api/tasks/101/status", json={"status": "Completed"})
        self.assertEqual(res_status.status_code, 200)

        # Status 'Completed' should notify Manager (id=2) and Admin ('Admin')
        completed_notif_calls = [q for q, p in self.mock_cursor.executed_queries if "INSERT INTO notifications" in q]
        self.assertTrue(len(completed_notif_calls) >= 2, "Completion must notify Manager and Admin")

    @patch("flask_mysqldb.MySQL.connection", new_callable=PropertyMock)
    def test_manager_direct_update_to_admin(self, mock_conn_prop):
        """Test Manager dispatching update directly to Admin."""
        mock_conn = MagicMock()
        mock_conn_prop.return_value = mock_conn
        mock_conn.cursor.return_value = self.mock_cursor

        with self.client.session_transaction() as sess:
            sess["user_id"] = 2
            sess["name"] = "Divyansh Singh"
            sess["role"] = "Manager"

        res = self.client.post("/api/notifications/send-to-admin", json={
            "title": "Sprint 4 Blocker Resolved",
            "message": "All dependencies resolved ahead of jury demonstration.",
            "type": "manager_update"
        })
        self.assertEqual(res.status_code, 200)
        self.assertIn("delivered to Admin", res.get_json()["message"])

    @patch("flask_mysqldb.MySQL.connection", new_callable=PropertyMock)
    def test_admin_endpoints(self, mock_conn_prop):
        """Test Admin users management, stats, analytics, and predictions."""
        mock_conn = MagicMock()
        mock_conn_prop.return_value = mock_conn
        mock_conn.cursor.return_value = self.mock_cursor

        with self.client.session_transaction() as sess:
            sess["user_id"] = 1
            sess["name"] = "Vaishali Singh"
            sess["role"] = "Admin"

        # GET /api/admin/users
        res_users = self.client.get("/api/admin/users")
        self.assertEqual(res_users.status_code, 200)
        users = res_users.get_json()["users"]
        self.assertEqual(len(users), 3)

        # GET /api/analytics
        res_analytics = self.client.get("/api/analytics")
        self.assertEqual(res_analytics.status_code, 200)
        analytics = res_analytics.get_json()
        self.assertEqual(analytics["total_tasks"], 5)
        self.assertEqual(analytics["completed_tasks"], 2)
        self.assertEqual(analytics["completion_rate"], 40)

        # GET /api/predictions
        res_pred = self.client.get("/api/predictions")
        self.assertEqual(res_pred.status_code, 200)
        pred = res_pred.get_json()
        self.assertIn("expected_productivity", pred)
        self.assertIn("recommendation", pred)

    @patch("flask_mysqldb.MySQL.connection", new_callable=PropertyMock)
    def test_settings_profile_and_password(self, mock_conn_prop):
        """Test updating profile and password."""
        mock_conn = MagicMock()
        mock_conn_prop.return_value = mock_conn
        mock_conn.cursor.return_value = self.mock_cursor

        with self.client.session_transaction() as sess:
            sess["user_id"] = 1
            sess["name"] = "Vaishali Singh"
            sess["role"] = "Admin"

        # Update profile
        res_prof = self.client.put("/api/settings/profile", json={
            "name": "Vaishali Singh Updated",
            "email": "vaishali.updated@example.com",
            "department": "Executive Leadership"
        })
        self.assertEqual(res_prof.status_code, 200)

        # Update password
        res_pwd = self.client.put("/api/settings/password", json={
            "current_password": "password123",
            "new_password": "newsecurepassword123"
        })
        self.assertEqual(res_pwd.status_code, 200)
        self.assertIn("Password changed successfully", res_pwd.get_json()["message"])

if __name__ == "__main__":
    unittest.main()
