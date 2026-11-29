import os
import sys
from datetime import date

# Import db_config first to ensure PyMySQL patches MySQLdb before flask_mysqldb is imported
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from db_config import apply_flask_mysql, is_production, load_project_env, require_secret_key

load_project_env()

from flask import Flask, request, jsonify, session
from flask_mysqldb import MySQL
from flask_bcrypt import Bcrypt
from flask_cors import CORS
app = Flask(__name__)
app.config["SECRET_KEY"] = require_secret_key()

# Render sets RENDER=true. Local .env must not flip cookies into production mode.
IS_PRODUCTION = is_production()

app.config["SESSION_COOKIE_HTTPONLY"] = True
if IS_PRODUCTION:
    # GitHub Pages (https) calling Render (https) is a cross-site request.
    app.config["SESSION_COOKIE_SECURE"] = True
    app.config["SESSION_COOKIE_SAMESITE"] = "None"
else:
    app.config["SESSION_COOKIE_SECURE"] = False
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

apply_flask_mysql(app)

mysql = MySQL(app)
bcrypt = Bcrypt(app)

PUBLIC_ERROR = "Something went wrong. Please try again."

# Allowed CORS origins. "null" is only for opening HTML files on this computer.
allowed_origins = [
    "https://vs333679-ui.github.io",
    "http://127.0.0.1:5500", "http://localhost:5500",
    "http://127.0.0.1:5501", "http://localhost:5501",
    "http://127.0.0.1:3000", "http://localhost:3000",
    "http://127.0.0.1:5000", "http://localhost:5000",
    "http://127.0.0.1:8000", "http://localhost:8000",
    "http://127.0.0.1:5173", "http://localhost:5173",
    "http://127.0.0.1:8080", "http://localhost:8080",
]
if not IS_PRODUCTION:
    allowed_origins.append("null")
frontend_url = os.environ.get("FRONTEND_URL")
if frontend_url and frontend_url not in allowed_origins:
    allowed_origins.append(frontend_url)

CORS(
    app,
    supports_credentials=True,
    origins=allowed_origins
)


def canonical_role(role):
    return {
        "admin": "Admin",
        "manager": "Manager",
        "employee": "Employee",
    }.get(str(role or "").strip().lower())


def current_role():
    return canonical_role(session.get("role"))


def require_user():
    if "user_id" not in session:
        return jsonify({"error": "Please login first"}), 401
    return None


def notification_visibility(role, user_id):
    """SQL fragment so a person only reads alerts addressed to them."""
    if role == "Admin":
        clause = "(n.receiver_id = %s OR (n.receiver_role = 'Admin' AND n.receiver_id IS NULL))"
    elif role == "Manager":
        clause = "(n.receiver_id = %s OR (n.receiver_role = 'Manager' AND n.receiver_id IS NULL))"
    else:
        clause = "n.receiver_id = %s"
    return clause, (user_id,)


def ensure_tasks_table(cursor):
    """Safely check and create tasks table if missing, matching schema and foreign keys."""
    try:
        cursor.execute("SHOW TABLES LIKE 'tasks'")
        if not cursor.fetchone():
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS tasks (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    title VARCHAR(255) NOT NULL,
                    description TEXT,
                    employee_id INT NOT NULL,
                    manager_id INT NOT NULL,
                    priority ENUM('Low', 'Medium', 'High') DEFAULT 'Medium',
                    deadline DATE NOT NULL,
                    status ENUM('Pending', 'In Progress', 'Completed') DEFAULT 'Pending',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                    KEY idx_tasks_employee (employee_id),
                    KEY idx_tasks_manager (manager_id),
                    FOREIGN KEY (employee_id) REFERENCES users(id) ON DELETE CASCADE,
                    FOREIGN KEY (manager_id) REFERENCES users(id) ON DELETE CASCADE
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
            """)
            mysql.connection.commit()
            return True
        return True
    except Exception as e:
        app.logger.warning(f"Auto-create tasks table warning: {e}")
        return False


def check_tasks_table_exists(cursor):
    """Check if tasks table exists; if missing, attempt safe auto-creation."""
    try:
        cursor.execute("SHOW TABLES LIKE 'tasks'")
        if cursor.fetchone():
            return True
        return ensure_tasks_table(cursor)
    except Exception as e:
        app.logger.warning(f"Could not verify tasks table: {e}")
        return False


def ensure_notifications_table(cursor):
    """Safely check and create notifications table if missing."""
    try:
        cursor.execute("SHOW TABLES LIKE 'notifications'")
        if not cursor.fetchone():
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS notifications (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    sender_id INT NOT NULL,
                    receiver_id INT NULL,
                    receiver_role ENUM('Admin', 'Manager', 'Employee') NULL,
                    task_id INT NULL,
                    title VARCHAR(255) NOT NULL,
                    message TEXT NOT NULL,
                    type ENUM('task_status', 'manager_update', 'task_assigned', 'system') DEFAULT 'task_status',
                    is_read TINYINT(1) DEFAULT 0,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    KEY idx_notif_receiver (receiver_id),
                    KEY idx_notif_role (receiver_role),
                    FOREIGN KEY (sender_id) REFERENCES users(id) ON DELETE CASCADE,
                    FOREIGN KEY (receiver_id) REFERENCES users(id) ON DELETE CASCADE,
                    FOREIGN KEY (task_id) REFERENCES tasks(id) ON DELETE SET NULL
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
            """)
            mysql.connection.commit()
            return True
        return True
    except Exception as e:
        app.logger.warning(f"Auto-create notifications table warning: {e}")
        return False


def log_notification(cursor, sender_id, receiver_id, receiver_role, task_id, title, message, notif_type="task_status"):
    """Safely insert a notification into the notifications table."""
    try:
        ensure_notifications_table(cursor)
        cursor.execute(
            """
            INSERT INTO notifications (sender_id, receiver_id, receiver_role, task_id, title, message, type, is_read)
            VALUES (%s, %s, %s, %s, %s, %s, %s, 0)
            """,
            (sender_id, receiver_id, receiver_role, task_id, title, message, notif_type)
        )
        mysql.connection.commit()
    except Exception as e:
        app.logger.warning(f"Could not log notification: {e}")


@app.route("/")
def home():
    return """
    <h1>AXENTRA Backend</h1>
    <p>Flask is running.</p>
    <p>Use /api/health to check the database.</p>
    """


@app.route("/api/health", methods=["GET"])
def health():
    cursor = None
    try:
        cursor = mysql.connection.cursor()
        cursor.execute("SELECT 1")
        cursor.fetchone()
        return jsonify(status="ok", database="connected"), 200
    except Exception as e:
        app.logger.exception("Health check failed")
        res = {"status": "degraded", "database": "unavailable"}
        if not IS_PRODUCTION:
            res["error"] = str(e)
            if "1045" in str(e):
                res["hint"] = "TiDB Cloud credentials failed: please verify MYSQL_PASSWORD in .env matches the password configured in Render, and ensure your IP is allowed in TiDB Cloud IP Access List."
        return jsonify(res), 503
    finally:
        if cursor:
            cursor.close()


@app.route("/api/login", methods=["POST"])
def login():
    data = request.get_json(silent=True) or {}

    email = data.get("email", "").strip().lower()
    password = data.get("password", "")

    if not email or not password:
        return jsonify(message="Please enter email and password."), 400

    cursor = None
    try:
        cursor = mysql.connection.cursor()
        cursor.execute(
            "SELECT id, email, password_hash, role, name FROM users WHERE email = %s",
            (email,)
        )
        user = cursor.fetchone()
    except Exception as e:
        app.logger.exception("Login database query failed")
        err_msg = PUBLIC_ERROR if IS_PRODUCTION else f"Database error: {e}"
        return jsonify(message=err_msg), 500
    finally:
        if cursor:
            cursor.close()

    if not user or not bcrypt.check_password_hash(user[2], password):
        return jsonify(message="Invalid email or password."), 401

    role = canonical_role(user[3])
    if not role:
        return jsonify(message="Your account has an invalid role."), 403

    session.clear()
    session["user_id"] = user[0]
    session["role"] = role
    session["name"] = user[4]

    return jsonify(
        message="Login successful.",
        role=role,
        user={
            "id": user[0],
            "name": user[4],
            "email": user[1],
            "role": role
        }
    ), 200


@app.route("/api/logout", methods=["POST"])
def logout():
    session.clear()
    return jsonify(message="Logged out successfully."), 200


@app.route("/api/me", methods=["GET"])
def get_current_user():
    denied = require_user()
    if denied:
        return denied

    cursor = None
    try:
        cursor = mysql.connection.cursor()
        cursor.execute(
            "SELECT id, name, email, role FROM users WHERE id = %s",
            (session["user_id"],)
        )
        user = cursor.fetchone()
        if not user:
            return jsonify({"error": "User not found"}), 404

        department = "General"
        try:
            cursor.execute("SHOW COLUMNS FROM users LIKE 'department'")
            if cursor.fetchone():
                cursor.execute(
                    "SELECT department FROM users WHERE id = %s",
                    (session["user_id"],)
                )
                dept_row = cursor.fetchone()
                if dept_row and dept_row[0]:
                    department = dept_row[0]
        except Exception:
            app.logger.warning("Department lookup skipped")

        return jsonify({
            "id": user[0],
            "name": user[1],
            "email": user[2],
            "role": canonical_role(user[3]) or user[3],
            "department": department
        })
    except Exception:
        app.logger.exception("Error in /api/me")
        return jsonify({"error": PUBLIC_ERROR}), 500
    finally:
        if cursor:
            cursor.close()


@app.route("/api/my-team", methods=["GET"])
def get_my_team():
    denied = require_user()
    if denied:
        return denied

    role = current_role()
    user_id = session.get("user_id")
    if role not in ("Manager", "Admin"):
        return jsonify({"error": "Manager or Admin access required"}), 403

    cursor = None
    try:
        cursor = mysql.connection.cursor()

        # Check if users table has manager_id column; auto-add if missing
        cursor.execute("SHOW COLUMNS FROM users LIKE 'manager_id'")
        has_mgr_col = bool(cursor.fetchone())
        if not has_mgr_col:
            try:
                cursor.execute("ALTER TABLE users ADD COLUMN manager_id INT NULL")
                mysql.connection.commit()
                has_mgr_col = True
            except Exception as schema_err:
                app.logger.warning(f"Could not auto-add manager_id column: {schema_err}")

        # Ensure tasks table exists safely without failing
        has_tasks = check_tasks_table_exists(cursor)

        employees = []

        if has_mgr_col:
            # Step 1: Employees explicitly assigned to this manager OR having tasks assigned by this manager
            if has_tasks:
                cursor.execute(
                    """
                    SELECT DISTINCT u.id, u.name, u.email, u.manager_id
                    FROM users u
                    LEFT JOIN tasks t ON u.id = t.employee_id AND t.manager_id = %s
                    WHERE LOWER(TRIM(u.role)) = 'employee'
                      AND (u.manager_id = %s OR t.id IS NOT NULL)
                    ORDER BY u.name ASC
                    """,
                    (user_id, user_id)
                )
            else:
                cursor.execute(
                    """
                    SELECT id, name, email, manager_id
                    FROM users
                    WHERE LOWER(TRIM(role)) = 'employee' AND manager_id = %s
                    ORDER BY name ASC
                    """,
                    (user_id,)
                )
            employees = cursor.fetchall()

            # Step 2: If none explicitly assigned yet, show all available employees in the system
            # so the manager can view the team roster and assign initial tasks
            if not employees:
                cursor.execute(
                    """
                    SELECT id, name, email, manager_id
                    FROM users
                    WHERE LOWER(TRIM(role)) = 'employee'
                      AND (manager_id IS NULL OR manager_id = %s)
                    ORDER BY name ASC
                    """,
                    (user_id,)
                )
                employees = cursor.fetchall()

            result = [
                {
                    "id": row[0],
                    "name": row[1] or f"Employee #{row[0]}",
                    "email": row[2] or "",
                    "assigned": (row[3] == user_id) if row[3] is not None else False
                }
                for row in employees
            ]
        else:
            # Fallback when manager_id column does not exist
            cursor.execute(
                """
                SELECT id, name, email
                FROM users
                WHERE LOWER(TRIM(role)) = 'employee'
                ORDER BY name ASC
                """
            )
            employees = cursor.fetchall()
            result = [
                {
                    "id": row[0],
                    "name": row[1] or f"Employee #{row[0]}",
                    "email": row[2] or "",
                    "assigned": True
                }
                for row in employees
            ]

        return jsonify({"employees": result, "team": result})
    except Exception:
        app.logger.exception("Error in /api/my-team")
        return jsonify({"error": PUBLIC_ERROR}), 500
    finally:
        if cursor:
            cursor.close()


@app.route("/api/tasks", methods=["GET"])
def get_tasks():
    denied = require_user()
    if denied:
        return denied

    role = current_role()
    user_id = session.get("user_id")

    cursor = None
    try:
        cursor = mysql.connection.cursor()
        has_tasks = check_tasks_table_exists(cursor)
        if not has_tasks:
            return jsonify({"tasks": []}), 200

        if role == "Manager":
            cursor.execute("SHOW COLUMNS FROM users LIKE 'manager_id'")
            has_mgr_col = bool(cursor.fetchone())

            if has_mgr_col:
                # Manager sees tasks they assigned OR tasks assigned to employees under their management
                cursor.execute(
                    """
                    SELECT t.id, t.title, t.description, t.priority, t.deadline, t.status,
                           t.employee_id, u.name AS employee_name, u.email AS employee_email
                    FROM tasks t
                    JOIN users u ON t.employee_id = u.id
                    WHERE t.manager_id = %s OR (t.manager_id IS NULL AND u.manager_id = %s)
                    ORDER BY t.deadline ASC, t.id DESC
                    """,
                    (user_id, user_id)
                )
            else:
                cursor.execute(
                    """
                    SELECT t.id, t.title, t.description, t.priority, t.deadline, t.status,
                           t.employee_id, u.name AS employee_name, u.email AS employee_email
                    FROM tasks t
                    JOIN users u ON t.employee_id = u.id
                    WHERE t.manager_id = %s
                    ORDER BY t.deadline ASC, t.id DESC
                    """,
                    (user_id,)
                )
        elif role == "Employee":
            # Employee sees ONLY tasks assigned specifically to them
            cursor.execute(
                """
                SELECT t.id, t.title, t.description, t.priority, t.deadline, t.status,
                       t.manager_id, m.name AS manager_name
                FROM tasks t
                LEFT JOIN users m ON t.manager_id = m.id
                WHERE t.employee_id = %s
                ORDER BY t.deadline ASC, t.id DESC
                """,
                (user_id,)
            )
        elif role == "Admin":
            # Admin sees all tasks across the company
            cursor.execute(
                """
                SELECT t.id, t.title, t.description, t.priority, t.deadline, t.status,
                       t.employee_id, u.name AS employee_name, m.name AS manager_name
                FROM tasks t
                JOIN users u ON t.employee_id = u.id
                LEFT JOIN users m ON t.manager_id = m.id
                ORDER BY t.deadline ASC, t.id DESC
                """
            )
        else:
            return jsonify({"error": "Unauthorized"}), 403

        rows = cursor.fetchall()
        tasks = []

        for row in rows:
            task = {
                "id": row[0],
                "title": row[1],
                "description": row[2] or "",
                "priority": row[3] or "Medium",
                "deadline": str(row[4]) if row[4] else "",
                "status": row[5] or "Pending"
            }
            if role == "Manager":
                task["employee_id"] = row[6]
                task["employee"] = row[7]
                task["employee_name"] = row[7]
                task["employee_email"] = row[8]
            elif role == "Employee":
                task["manager_id"] = row[6]
                task["manager_name"] = row[7] or "Manager"
            elif role == "Admin":
                task["employee_id"] = row[6]
                task["employee"] = row[7]
                task["employee_name"] = row[7]
                task["manager_name"] = row[8] or "Manager"

            tasks.append(task)

        return jsonify({"tasks": tasks})

    except Exception as error:
        app.logger.exception("Error in GET /api/tasks")
        return jsonify({"error": PUBLIC_ERROR}), 500
    finally:
        if cursor:
            cursor.close()


@app.route("/api/tasks", methods=["POST"])
def create_task():
    denied = require_user()
    if denied:
        return denied

    if current_role() not in ("Manager", "Admin"):
        return jsonify({"error": "Only managers can assign tasks"}), 403

    data = request.get_json(silent=True) or {}

    title = data.get("title", "").strip()
    description = data.get("description", "").strip()
    employee_id = data.get("employee_id")
    priority = data.get("priority", "Medium")
    deadline = data.get("deadline")

    if not title or not employee_id or not deadline:
        return jsonify({"error": "Title, employee and deadline are required"}), 400

    if priority not in ["Low", "Medium", "High"]:
        return jsonify({"error": "Invalid priority. Must be Low, Medium, or High"}), 400

    try:
        employee_id = int(employee_id)
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid employee selection"}), 400

    try:
        date.fromisoformat(deadline)
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid deadline format. Use YYYY-MM-DD"}), 400

    cursor = None
    try:
        cursor = mysql.connection.cursor()
        ensure_tasks_table(cursor)

        # Verify employee exists and is an Employee
        cursor.execute("SHOW COLUMNS FROM users LIKE 'manager_id'")
        has_mgr_col = bool(cursor.fetchone())

        if has_mgr_col:
            cursor.execute(
                "SELECT id, name, manager_id FROM users WHERE id = %s AND LOWER(TRIM(role)) = 'employee'",
                (employee_id,)
            )
        else:
            cursor.execute(
                "SELECT id, name, NULL FROM users WHERE id = %s AND LOWER(TRIM(role)) = 'employee'",
                (employee_id,)
            )

        emp = cursor.fetchone()
        if not emp:
            return jsonify({"error": "Selected employee does not exist"}), 404

        # If employee has no assigned manager, associate with this manager
        if has_mgr_col and emp[2] is None and current_role() == "Manager":
            cursor.execute("UPDATE users SET manager_id = %s WHERE id = %s", (session["user_id"], employee_id))

        # Insert new task into MySQL
        cursor.execute(
            """INSERT INTO tasks
               (title, description, employee_id, manager_id, priority, deadline, status)
               VALUES (%s, %s, %s, %s, %s, %s, 'Pending')""",
            (
                title, description, employee_id,
                session["user_id"], priority, deadline
            )
        )

        mysql.connection.commit()
        task_id = cursor.lastrowid

        # Automatically notify employee of task assignment
        log_notification(
            cursor,
            sender_id=session["user_id"],
            receiver_id=employee_id,
            receiver_role="Employee",
            task_id=task_id,
            title=f"New Task: {title}",
            message=f"Manager {session.get('name', 'Manager')} assigned you a new {priority} priority task: '{title}' due on {deadline}.",
            notif_type="task_assigned"
        )

        return jsonify({
            "message": "Task assigned successfully",
            "task": {
                "id": task_id,
                "title": title,
                "description": description,
                "employee_id": employee_id,
                "employee_name": emp[1],
                "priority": priority,
                "deadline": deadline,
                "status": "Pending"
            }
        }), 201

    except Exception as error:
        if mysql.connection:
            mysql.connection.rollback()
        app.logger.exception("Task assignment failed")
        return jsonify({"error": "Could not save task. Please try again."}), 500

    finally:
        if cursor:
            cursor.close()


@app.route("/api/tasks/<int:task_id>/status", methods=["PUT"])
def update_task_status(task_id):
    denied = require_user()
    if denied:
        return denied

    role = current_role()
    user_id = session.get("user_id")
    data = request.get_json(silent=True) or {}
    new_status = data.get("status")

    if new_status not in ["Pending", "In Progress", "Completed"]:
        return jsonify({"error": "Invalid status. Must be Pending, In Progress, or Completed"}), 400

    cursor = None
    try:
        cursor = mysql.connection.cursor()

        # Authorization check:
        # Employees can only update their own assigned tasks
        # Managers can update tasks assigned by them to their team
        # Admins can update any task
        if role == "Employee":
            cursor.execute(
                "SELECT id, title FROM tasks WHERE id = %s AND employee_id = %s",
                (task_id, user_id)
            )
        elif role == "Manager":
            cursor.execute(
                "SELECT id, title FROM tasks WHERE id = %s AND manager_id = %s",
                (task_id, user_id)
            )
        elif role == "Admin":
            cursor.execute(
                "SELECT id, title FROM tasks WHERE id = %s",
                (task_id,)
            )
        else:
            return jsonify({"error": "Unauthorized"}), 403

        task = cursor.fetchone()
        if not task:
            return jsonify({"error": "Task not found or permission denied"}), 404

        # Update task status in MySQL
        cursor.execute(
            "UPDATE tasks SET status = %s WHERE id = %s",
            (new_status, task_id)
        )
        mysql.connection.commit()

        # Automated Notification Workflow: Employee -> Manager -> Admin
        try:
            cursor.execute(
                """
                SELECT t.title, t.employee_id, t.manager_id, u.name AS employee_name, m.name AS manager_name
                FROM tasks t
                JOIN users u ON t.employee_id = u.id
                LEFT JOIN users m ON t.manager_id = m.id
                WHERE t.id = %s
                """,
                (task_id,)
            )
            t_info = cursor.fetchone()
            if t_info:
                t_title, emp_id, mgr_id, emp_name, mgr_name = t_info
                emp_name = emp_name or "Employee"
                mgr_name = mgr_name or "Manager"

                if role == "Employee":
                    # Employee -> Manager notification
                    log_notification(
                        cursor,
                        sender_id=user_id,
                        receiver_id=mgr_id,
                        receiver_role="Manager",
                        task_id=task_id,
                        title=f"Task {new_status}: {t_title}",
                        message=f"{emp_name} updated task '{t_title}' to '{new_status}'.",
                        notif_type="task_status"
                    )
                    # If task is completed, notify Admin as well
                    if new_status == "Completed":
                        log_notification(
                            cursor,
                            sender_id=user_id,
                            receiver_id=None,
                            receiver_role="Admin",
                            task_id=task_id,
                            title=f"Task Completed: {t_title}",
                            message=f"{emp_name} completed task '{t_title}' under Manager {mgr_name}.",
                            notif_type="task_status"
                        )
                elif role == "Manager":
                    # Manager -> Employee notification
                    log_notification(
                        cursor,
                        sender_id=user_id,
                        receiver_id=emp_id,
                        receiver_role="Employee",
                        task_id=task_id,
                        title=f"Task Status Changed: {t_title}",
                        message=f"Manager {mgr_name} updated task '{t_title}' to '{new_status}'.",
                        notif_type="task_status"
                    )
        except Exception as notif_err:
            app.logger.warning(f"Notification trigger notice: {notif_err}")

        return jsonify({
            "message": "Task status updated successfully",
            "task_id": task_id,
            "status": new_status
        }), 200

    except Exception as error:
        if mysql.connection:
            mysql.connection.rollback()
        app.logger.exception("Updating task status failed")
        return jsonify({"error": "Could not update status. Please try again."}), 500

    finally:
        if cursor:
            cursor.close()


@app.route("/api/tasks/<int:task_id>", methods=["PUT"])
def edit_task(task_id):
    denied = require_user()
    if denied:
        return denied

    role = current_role()
    user_id = session.get("user_id")

    if role not in ("Manager", "Admin"):
        return jsonify({"error": "Only managers or admins can edit tasks"}), 403

    data = request.get_json(silent=True) or {}
    title = data.get("title", "").strip()
    description = data.get("description", "").strip()
    priority = data.get("priority", "Medium")
    deadline = data.get("deadline")

    if not title or not deadline:
        return jsonify({"error": "Title and deadline are required"}), 400

    if priority not in ["Low", "Medium", "High"]:
        return jsonify({"error": "Invalid priority"}), 400

    try:
        date.fromisoformat(deadline)
    except (TypeError, ValueError):
        return jsonify({"error": "Invalid deadline format. Use YYYY-MM-DD"}), 400

    cursor = None
    try:
        cursor = mysql.connection.cursor()
        if role == "Manager":
            cursor.execute("SELECT id, employee_id FROM tasks WHERE id = %s AND manager_id = %s", (task_id, user_id))
        else:
            cursor.execute("SELECT id, employee_id FROM tasks WHERE id = %s", (task_id,))

        task = cursor.fetchone()
        if not task:
            return jsonify({"error": "Task not found or access denied"}), 404

        cursor.execute(
            """
            UPDATE tasks
            SET title = %s, description = %s, priority = %s, deadline = %s
            WHERE id = %s
            """,
            (title, description, priority, deadline, task_id)
        )
        mysql.connection.commit()

        # Notify employee of task modification
        log_notification(
            cursor,
            sender_id=user_id,
            receiver_id=task[1],
            receiver_role="Employee",
            task_id=task_id,
            title=f"Task Updated: {title}",
            message=f"Details for task '{title}' were updated by your manager.",
            notif_type="task_status"
        )

        return jsonify({"message": "Task updated successfully", "task_id": task_id}), 200
    except Exception as error:
        if mysql.connection:
            mysql.connection.rollback()
        app.logger.exception("Task edit failed")
        return jsonify({"error": PUBLIC_ERROR}), 500
    finally:
        if cursor:
            cursor.close()


@app.route("/api/notifications", methods=["GET"])
def get_notifications():
    denied = require_user()
    if denied:
        return denied

    role = current_role()
    user_id = session.get("user_id")

    cursor = None
    try:
        cursor = mysql.connection.cursor()
        ensure_notifications_table(cursor)

        clause, params = notification_visibility(role, user_id)
        cursor.execute(
            f"""
            SELECT n.id, n.title, n.message, n.type, n.is_read, n.created_at, n.task_id,
                   u.name AS sender_name, u.role AS sender_role
            FROM notifications n
            JOIN users u ON n.sender_id = u.id
            WHERE {clause}
            ORDER BY n.created_at DESC, n.id DESC
            LIMIT 50
            """,
            params
        )

        rows = cursor.fetchall()
        notifs = []
        unread_count = 0

        for r in rows:
            is_read = bool(r[4])
            if not is_read:
                unread_count += 1
            notifs.append({
                "id": r[0],
                "title": r[1],
                "message": r[2],
                "type": r[3],
                "is_read": is_read,
                "created_at": r[5].strftime("%Y-%m-%d %H:%M") if hasattr(r[5], "strftime") else str(r[5]),
                "task_id": r[6],
                "sender_name": r[7],
                "sender_role": r[8]
            })

        return jsonify({
            "unread_count": unread_count,
            "notifications": notifs
        }), 200
    except Exception as error:
        app.logger.exception("Error in GET /api/notifications")
        return jsonify({"error": PUBLIC_ERROR, "unread_count": 0, "notifications": []}), 500
    finally:
        if cursor:
            cursor.close()


@app.route("/api/notifications/<int:notif_id>/read", methods=["PUT"])
def mark_notification_read(notif_id):
    denied = require_user()
    if denied:
        return denied

    role = current_role()
    user_id = session.get("user_id")

    cursor = None
    try:
        cursor = mysql.connection.cursor()
        ensure_notifications_table(cursor)
        clause, params = notification_visibility(role, user_id)
        cursor.execute(
            f"UPDATE notifications n SET n.is_read = 1 WHERE n.id = %s AND {clause}",
            (notif_id, *params)
        )
        mysql.connection.commit()
        if cursor.rowcount == 0:
            return jsonify({"error": "Notification not found"}), 404
        return jsonify({"message": "Notification marked as read"}), 200
    except Exception:
        app.logger.exception("Error marking notification read")
        return jsonify({"error": PUBLIC_ERROR}), 500
    finally:
        if cursor:
            cursor.close()


@app.route("/api/notifications/read-all", methods=["PUT"])
def mark_all_notifications_read():
    denied = require_user()
    if denied:
        return denied

    role = current_role()
    user_id = session.get("user_id")

    cursor = None
    try:
        cursor = mysql.connection.cursor()
        ensure_notifications_table(cursor)
        clause, params = notification_visibility(role, user_id)
        cursor.execute(
            f"UPDATE notifications n SET n.is_read = 1 WHERE {clause}",
            params
        )
        mysql.connection.commit()
        return jsonify({"message": "All notifications marked as read"}), 200
    except Exception:
        app.logger.exception("Error marking all notifications read")
        return jsonify({"error": PUBLIC_ERROR}), 500
    finally:
        if cursor:
            cursor.close()


@app.route("/api/notifications/send-to-admin", methods=["POST"])
def send_notification_to_admin():
    denied = require_user()
    if denied:
        return denied

    role = current_role()
    if role not in ("Manager", "Employee"):
        return jsonify({"error": "Only Managers and Employees can send notifications to Admin"}), 403

    data = request.get_json(silent=True) or {}
    title = data.get("title", "").strip()
    message = data.get("message", "").strip()

    if not title or not message:
        return jsonify({"error": "Title and message are required"}), 400

    cursor = None
    try:
        cursor = mysql.connection.cursor()
        sender_name = session.get("name", role)
        full_message = f"[{role}] {sender_name}: {message}"
        log_notification(
            cursor,
            sender_id=session["user_id"],
            receiver_id=None,
            receiver_role="Admin",
            task_id=None,
            title=title,
            message=full_message,
            notif_type="manager_update"
        )
        return jsonify({"message": "Notification successfully delivered to Admin"}), 200
    except Exception as error:
        app.logger.exception("Failed to send notification to Admin")
        return jsonify({"error": PUBLIC_ERROR}), 500
    finally:
        if cursor:
            cursor.close()


@app.route("/api/admin/users", methods=["GET"])
def get_all_users():
    denied = require_user()
    if denied:
        return denied

    if current_role() != "Admin":
        return jsonify({"error": "Admin access required"}), 403

    cursor = None
    try:
        cursor = mysql.connection.cursor()
        cursor.execute("SHOW COLUMNS FROM users LIKE 'department'")
        has_dept = bool(cursor.fetchone())
        dept_expr = "u.department" if has_dept else "'General' AS department"

        cursor.execute(
            f"""
            SELECT u.id, u.name, u.email, u.role, {dept_expr}, u.manager_id, m.name AS manager_name, u.created_at
            FROM users u
            LEFT JOIN users m ON u.manager_id = m.id
            ORDER BY u.role ASC, u.name ASC
            """
        )
        rows = cursor.fetchall()
        users = [
            {
                "id": r[0],
                "name": r[1],
                "email": r[2],
                "role": r[3],
                "department": r[4] or "General",
                "manager_id": r[5],
                "manager_name": r[6] or "—",
                "created_at": str(r[7]) if r[7] else ""
            }
            for r in rows
        ]
        return jsonify({"users": users}), 200
    except Exception:
        app.logger.exception("Error in /api/admin/users")
        return jsonify({"error": PUBLIC_ERROR}), 500
    finally:
        if cursor:
            cursor.close()


@app.route("/api/admin/users", methods=["POST"])
def create_user_by_admin():
    denied = require_user()
    if denied:
        return denied

    if current_role() != "Admin":
        return jsonify({"error": "Admin access required"}), 403

    data = request.get_json(silent=True) or {}
    name = data.get("name", "").strip()
    email = data.get("email", "").strip().lower()
    password = data.get("password", "").strip()
    role = data.get("role", "Employee").strip()
    department = data.get("department", "General").strip()
    manager_id = data.get("manager_id")

    if not name or not email or not password:
        return jsonify({"error": "Name, email, and password are required"}), 400

    if len(password) < 6:
        return jsonify({"error": "Password must be at least 6 characters long"}), 400

    if role not in ["Admin", "Manager", "Employee"]:
        return jsonify({"error": "Invalid role. Must be Admin, Manager, or Employee"}), 400

    if manager_id:
        try:
            manager_id = int(manager_id)
        except (ValueError, TypeError):
            manager_id = None
    else:
        manager_id = None

    password_hash = bcrypt.generate_password_hash(password).decode("utf-8")

    cursor = None
    try:
        cursor = mysql.connection.cursor()
        cursor.execute("SHOW COLUMNS FROM users LIKE 'department'")
        has_dept = bool(cursor.fetchone())

        if has_dept:
            cursor.execute(
                """
                INSERT INTO users (name, email, password_hash, role, manager_id, department)
                VALUES (%s, %s, %s, %s, %s, %s)
                """,
                (name, email, password_hash, role, manager_id, department)
            )
        else:
            cursor.execute(
                """
                INSERT INTO users (name, email, password_hash, role, manager_id)
                VALUES (%s, %s, %s, %s, %s)
                """,
                (name, email, password_hash, role, manager_id)
            )
        mysql.connection.commit()
        new_id = cursor.lastrowid
        return jsonify({
            "message": f"{role} account created successfully",
            "user": {
                "id": new_id,
                "name": name,
                "email": email,
                "role": role,
                "department": department
            }
        }), 201
    except Exception as error:
        if mysql.connection:
            mysql.connection.rollback()
        app.logger.exception("Admin create user failed")
        return jsonify({"error": "Could not create user. That email may already exist."}), 400
    finally:
        if cursor:
            cursor.close()


@app.route("/api/admin/stats", methods=["GET"])
@app.route("/api/analytics", methods=["GET"])
def get_analytics_stats():
    denied = require_user()
    if denied:
        return denied

    if current_role() not in ("Admin", "Manager"):
        return jsonify({"error": "Admin or Manager access required"}), 403

    cursor = None
    try:
        cursor = mysql.connection.cursor()
        has_tasks = check_tasks_table_exists(cursor)
        ensure_notifications_table(cursor)

        # 1. Total counts from users
        cursor.execute("SELECT COUNT(*) FROM users WHERE LOWER(TRIM(role)) = 'employee'")
        total_employees = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM users WHERE LOWER(TRIM(role)) = 'manager'")
        total_managers = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM users")
        total_users = cursor.fetchone()[0]

        # 2. Task metrics
        total_tasks = 0
        pending_tasks = 0
        in_progress_tasks = 0
        completed_tasks = 0
        high_priority = 0
        medium_priority = 0
        low_priority = 0
        recent_tasks = []

        if has_tasks:
            cursor.execute("SELECT COUNT(*) FROM tasks")
            total_tasks = cursor.fetchone()[0]

            cursor.execute("SELECT COUNT(*) FROM tasks WHERE status = 'Pending'")
            pending_tasks = cursor.fetchone()[0]

            cursor.execute("SELECT COUNT(*) FROM tasks WHERE status = 'In Progress'")
            in_progress_tasks = cursor.fetchone()[0]

            cursor.execute("SELECT COUNT(*) FROM tasks WHERE status = 'Completed'")
            completed_tasks = cursor.fetchone()[0]

            cursor.execute("SELECT COUNT(*) FROM tasks WHERE priority = 'High'")
            high_priority = cursor.fetchone()[0]

            cursor.execute("SELECT COUNT(*) FROM tasks WHERE priority = 'Medium'")
            medium_priority = cursor.fetchone()[0]

            cursor.execute("SELECT COUNT(*) FROM tasks WHERE priority = 'Low'")
            low_priority = cursor.fetchone()[0]

            # Recent tasks
            cursor.execute(
                """
                SELECT t.id, t.title, t.status, t.priority, t.deadline, u.name AS employee_name
                FROM tasks t
                JOIN users u ON t.employee_id = u.id
                ORDER BY t.id DESC LIMIT 5
                """
            )
            for r in cursor.fetchall():
                recent_tasks.append({
                    "id": r[0],
                    "title": r[1],
                    "status": r[2],
                    "priority": r[3],
                    "deadline": str(r[4]) if r[4] else "",
                    "employee_name": r[5]
                })

        completion_rate = round((completed_tasks / total_tasks * 100)) if total_tasks > 0 else 0
        productivity_score = min(100, max(50, round(completion_rate * 0.7 + 25)))

        # 3. Department breakdown
        cursor.execute("SHOW COLUMNS FROM users LIKE 'department'")
        has_dept = bool(cursor.fetchone())
        department_stats = []

        if has_dept:
            cursor.execute(
                """
                SELECT department, COUNT(*) AS count
                FROM users
                WHERE LOWER(TRIM(role)) = 'employee'
                GROUP BY department
                """
            )
            for r in cursor.fetchall():
                dept_name = r[0] or "General"
                emp_count = r[1]
                department_stats.append({
                    "department": dept_name,
                    "employee_count": emp_count
                })

        if not department_stats and total_employees:
            department_stats = [{
                "department": "All staff",
                "employee_count": total_employees
            }]

        # 4. Recent activity log
        recent_activities = []
        cursor.execute(
            """
            SELECT title, message, created_at, type
            FROM notifications
            ORDER BY created_at DESC, id DESC
            LIMIT 5
            """
        )
        for r in cursor.fetchall():
            recent_activities.append({
                "title": r[0],
                "message": r[1],
                "time": str(r[2]) if r[2] else "",
                "type": r[3]
            })

        return jsonify({
            "total_users": total_users,
            "total_employees": total_employees,
            "total_managers": total_managers,
            "total_tasks": total_tasks,
            "pending_tasks": pending_tasks,
            "in_progress_tasks": in_progress_tasks,
            "completed_tasks": completed_tasks,
            "high_priority_tasks": high_priority,
            "medium_priority_tasks": medium_priority,
            "low_priority_tasks": low_priority,
            "completion_rate": completion_rate,
            "productivity_score": productivity_score,
            "department_stats": department_stats,
            "recent_tasks": recent_tasks,
            "recent_activities": recent_activities
        }), 200

    except Exception as error:
        app.logger.exception("Error in /api/analytics")
        return jsonify({"error": PUBLIC_ERROR}), 500
    finally:
        if cursor:
            cursor.close()


@app.route("/api/predictions", methods=["GET"])
def get_predictions():
    denied = require_user()
    if denied:
        return denied

    if current_role() not in ("Admin", "Manager"):
        return jsonify({"error": "Admin or Manager access required"}), 403

    cursor = None
    try:
        cursor = mysql.connection.cursor()
        has_tasks = check_tasks_table_exists(cursor)

        total_tasks = 0
        completed = 0
        open_tasks = 0
        overdue_tasks = 0

        if has_tasks:
            cursor.execute("SELECT COUNT(*) FROM tasks")
            total_tasks = cursor.fetchone()[0]

            cursor.execute("SELECT COUNT(*) FROM tasks WHERE status = 'Completed'")
            completed = cursor.fetchone()[0]

            cursor.execute("SELECT COUNT(*) FROM tasks WHERE status != 'Completed'")
            open_tasks = cursor.fetchone()[0]

            cursor.execute("SELECT COUNT(*) FROM tasks WHERE status != 'Completed' AND deadline < CURDATE()")
            overdue_tasks = cursor.fetchone()[0]

        # Genuine calculation based on available task completion velocity
        completion_ratio = (completed / total_tasks) if total_tasks > 0 else 0.75
        expected_productivity = round(completion_ratio * 100)
        expected_completion = max(60, min(98, round((1.0 - (overdue_tasks / max(1, open_tasks))) * 95)))

        workload_level = "High" if open_tasks > 10 else "Moderate" if open_tasks > 3 else "Balanced"

        recommendation = (
            f"Current active workload is {workload_level} with {open_tasks} open task(s) and {overdue_tasks} overdue. "
            f"Prioritize High-priority items to maintain the projected {expected_completion}% completion rate next sprint."
        )

        return jsonify({
            "expected_productivity": expected_productivity,
            "expected_completion": expected_completion,
            "workload_forecast": workload_level,
            "open_tasks": open_tasks,
            "overdue_tasks": overdue_tasks,
            "recommendation": recommendation,
            "methodology": "Calculated dynamically from real MySQL task deadlines and completion velocity."
        }), 200

    except Exception as error:
        app.logger.exception("Error in /api/predictions")
        return jsonify({"error": PUBLIC_ERROR}), 500
    finally:
        if cursor:
            cursor.close()


@app.route("/api/settings/profile", methods=["PUT"])
def update_profile():
    denied = require_user()
    if denied:
        return denied

    user_id = session["user_id"]
    data = request.get_json(silent=True) or {}
    name = data.get("name", "").strip()
    email = data.get("email", "").strip().lower()
    department = data.get("department", "").strip()

    if not name or not email:
        return jsonify({"error": "Name and email are required"}), 400

    cursor = None
    try:
        cursor = mysql.connection.cursor()
        cursor.execute("SHOW COLUMNS FROM users LIKE 'department'")
        has_dept = bool(cursor.fetchone())

        if has_dept and department:
            cursor.execute(
                "UPDATE users SET name = %s, email = %s, department = %s WHERE id = %s",
                (name, email, department, user_id)
            )
        else:
            cursor.execute(
                "UPDATE users SET name = %s, email = %s WHERE id = %s",
                (name, email, user_id)
            )
        mysql.connection.commit()
        session["name"] = name

        return jsonify({"message": "Profile updated successfully", "name": name, "email": email}), 200
    except Exception as error:
        if mysql.connection:
            mysql.connection.rollback()
        app.logger.exception("Profile update failed")
        return jsonify({"error": "Could not update profile. That email may already be in use."}), 400
    finally:
        if cursor:
            cursor.close()


@app.route("/api/settings/password", methods=["PUT"])
def update_password():
    denied = require_user()
    if denied:
        return denied

    user_id = session["user_id"]
    data = request.get_json(silent=True) or {}
    current_password = data.get("current_password", "")
    new_password = data.get("new_password", "")

    if not current_password or not new_password:
        return jsonify({"error": "Both current password and new password are required"}), 400

    if len(new_password) < 6:
        return jsonify({"error": "New password must be at least 6 characters long"}), 400

    cursor = None
    try:
        cursor = mysql.connection.cursor()
        cursor.execute("SELECT password_hash FROM users WHERE id = %s", (user_id,))
        row = cursor.fetchone()
        if not row or not bcrypt.check_password_hash(row[0], current_password):
            return jsonify({"error": "Current password does not match"}), 400

        new_hash = bcrypt.generate_password_hash(new_password).decode("utf-8")
        cursor.execute("UPDATE users SET password_hash = %s WHERE id = %s", (new_hash, user_id))
        mysql.connection.commit()

        return jsonify({"message": "Password changed successfully"}), 200
    except Exception as error:
        if mysql.connection:
            mysql.connection.rollback()
        app.logger.exception("Password update failed")
        return jsonify({"error": PUBLIC_ERROR}), 500
    finally:
        if cursor:
            cursor.close()


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    debug = not IS_PRODUCTION
    print("=" * 60)
    print("  AXENTRA Backend Server Starting...")
    print(f"  Local API: http://127.0.0.1:{port}")
    print(f"  Health Check: http://127.0.0.1:{port}/api/health")
    print("=" * 60)
    app.run(host="0.0.0.0", port=port, debug=debug)
