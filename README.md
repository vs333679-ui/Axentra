# AXENTRA — Intelligent Workplace Platform

> **Tagline:** Work Smarter. Decide Better.  
> **Target Audience:** College Jury Demonstration & Enterprise Production Prototype  
> **Technology Stack:** HTML5, CSS3, JavaScript (ES6+), Python Flask, MySQL, Bcrypt  

---

## 1. Executive Summary

**AXENTRA** is an enterprise-grade intelligent workplace and task management platform designed to streamline task delegation, cross-departmental coordination, and executive oversight. Built with a modern **Obsidian Navy (`#080D1C`)** aesthetic and secured with **Bcrypt** password hashing and role-based access control (RBAC), AXENTRA connects **Employees**, **Managers**, and **Executive Administrators** through a unified database architecture and real-time notification workflow.

---

## 2. System Architecture & Tech Stack

```mermaid
flowchart TD
    subgraph Frontend["Frontend Client Layer (HTML5 / CSS3 / Vanilla ES6)"]
        UI_A["Admin Dashboard & Analytics\n(dashboard.html, analytics.html)"]
        UI_M["Manager Workspace\n(manager-dashboard.html)"]
        UI_E["Employee Workspace\n(employee-dashboard.html)"]
        UI_O["Organization & Reports\n(employees.html, reports.html, settings.html)"]
    end

    subgraph Backend["Application Layer (Python Flask 3.x)"]
        AUTH["Auth & Session Manager\n(Flask-Bcrypt, Secure Cookies)"]
        API_TASKS["Task Engine\n(/api/tasks, /api/tasks/<id>/status)"]
        API_NOTIF["Notification Engine\n(/api/notifications, /send-to-admin)"]
        API_ANALYTICS["Analytics & Predictions Engine\n(/api/analytics, /api/predictions)"]
        API_ADMIN["Organization Admin Engine\n(/api/admin/users, /api/settings)"]
    end

    subgraph Database["Data Persistence Layer (MySQL 8.x - officeiq_db)"]
        TBL_USERS[("users table\n(id, name, email, password_hash, role, department, manager_id)")]
        TBL_TASKS[("tasks table\n(id, title, description, employee_id, manager_id, priority, deadline, status)")]
        TBL_NOTIF[("notifications table\n(id, sender_id, receiver_id, receiver_role, task_id, title, message, type, is_read)")]
    end

    UI_A <-->|REST API / JSON| Backend
    UI_M <-->|REST API / JSON| Backend
    UI_E <-->|REST API / JSON| Backend
    UI_O <-->|REST API / JSON| Backend

    Backend <-->|Parameterized SQL| Database
```

### Core Technologies
- **Frontend:** Responsive HTML5, CSS3 (CSS Variables, Flexbox, CSS Grid), Vanilla JavaScript with modern Fetch API. No heavy external frameworks required; instant browser execution.
- **Backend:** Python Flask microframework with `Flask-MySQLdb`, `Flask-Bcrypt`, and `Flask-CORS`.
- **Database:** MySQL Workbench compatible (`officeiq_db`), fully normalized with foreign key integrity.
- **Security:** One-way Bcrypt salt hashing, session isolation, parameterized SQL queries preventing SQL injection, strict role-based access control.

---

## 3. Tri-Tier Notification Architecture (Employee → Manager → Admin)

AXENTRA features a dedicated database-backed notification pipeline connecting all levels of the organization:

```mermaid
sequenceDiagram
    autonumber
    actor Manager as Manager (Divyansh)
    actor Employee as Employee (Rahul)
    actor Admin as Admin (Vaishali)
    participant System as AXENTRA Backend & MySQL

    Manager->>System: Assigns Task (POST /api/tasks)
    System-->>Employee: Logs notification (task_assigned)
    Note over Employee: Bell badge increments on Employee Dashboard

    Employee->>System: Updates status to "In Progress" (PUT /api/tasks/:id/status)
    System-->>Manager: Logs status change notification (task_status)

    Employee->>System: Marks task "Completed" (PUT /api/tasks/:id/status)
    System-->>Manager: Logs completion alert (task_status)
    System-->>Admin: Logs executive notification (receiver_role='Admin')
    Note over Admin: Admin Dashboard badge updates in real time

    Manager->>System: Dispatches direct update/alert (POST /api/notifications/send-to-admin)
    System-->>Admin: Executive update notification delivered
```

---

## 4. Role-Based Features & Dashboards

### 1. Executive Admin Dashboard (`dashboard.html`, `employees.html`, `analytics.html`, `predictions.html`, `reports.html`, `settings.html`)
- **Live KPI Counters:** Total staff count, live assigned tasks, open tasks, and percentage completion rate calculated directly from MySQL.
- **Employee Management:** Real-time roster viewer and new member registration form (hashes initial password with Bcrypt and assigns reporting manager).
- **Workload Analytics:** Department productivity breakdown and task priority distribution.
- **Predictive Insights:** Calculates projected productivity trajectory, workload forecasts, and AI-driven recommendations based on task completion velocity.
- **Dynamic CSV Reports:** Generates live `Axentra-Team-Report.csv` downloads containing genuine task rows.
- **Notification Center:** Topbar bell with unread counter, dropdown tray, and "Mark all read" action.

### 2. Manager Workspace (`manager-dashboard.html`)
- **Team Roster:** Dynamically retrieves employees reporting to the logged-in manager (`/api/my-team`).
- **Task Assignment:** Form with validation, priority selector (Low/Medium/High), and date picker.
- **Task Tracking & Status Control:** Live table allowing managers to change statuses or review deadlines.
- **Workload Distribution:** Visual load indicators showing active tasks per employee.
- **Direct Admin Communication:** "Send Update to Admin" section to dispatch priority status reports directly to executive administration.
- **Manager Notifications:** Bell drawer receiving status updates from employees.

### 3. Employee Workspace (`employee-dashboard.html`)
- **Assigned Tasks:** Securely filtered by session — employees see only tasks assigned to their account.
- **Status Updates:** Dropdown allowing employees to advance tasks from `Pending` → `In Progress` → `Completed`.
- **Personal Performance:** Live completion progress bar and metric cards.
- **Notification Drawer:** Real-time notifications for newly assigned tasks and feedback.
- **Profile Viewer:** Shows employee record, department, and assigned manager from MySQL.

---

## 5. Database Schema & Self-Healing Architecture

The MySQL database (`officeiq_db`) consists of three primary tables:

### Table 1: `users`
```sql
CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    email VARCHAR(120) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    role ENUM('Admin', 'Manager', 'Employee') NOT NULL DEFAULT 'Employee',
    department VARCHAR(100) DEFAULT 'General',
    manager_id INT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (manager_id) REFERENCES users(id) ON DELETE SET NULL
);
```

### Table 2: `tasks`
```sql
CREATE TABLE IF NOT EXISTS tasks (
    id INT AUTO_INCREMENT PRIMARY KEY,
    title VARCHAR(200) NOT NULL,
    description TEXT,
    employee_id INT NOT NULL,
    manager_id INT NULL,
    priority ENUM('Low', 'Medium', 'High') DEFAULT 'Medium',
    deadline DATE NOT NULL,
    status ENUM('Pending', 'In Progress', 'Completed') DEFAULT 'Pending',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (employee_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (manager_id) REFERENCES users(id) ON DELETE SET NULL
);
```

### Table 3: `notifications`
```sql
CREATE TABLE IF NOT EXISTS notifications (
    id INT AUTO_INCREMENT PRIMARY KEY,
    sender_id INT NULL,
    receiver_id INT NULL,
    receiver_role ENUM('Admin', 'Manager', 'Employee') NULL,
    task_id INT NULL,
    title VARCHAR(255) NOT NULL,
    message TEXT NOT NULL,
    type VARCHAR(50) DEFAULT 'general',
    is_read TINYINT(1) DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (sender_id) REFERENCES users(id) ON DELETE SET NULL,
    FOREIGN KEY (receiver_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (task_id) REFERENCES tasks(id) ON DELETE SET NULL
);
```

> **Self-Healing Guarantee:** `backend/app.py` includes automatic schema detection (`ensure_tasks_table`, `ensure_notifications_table`). When the Flask server starts, it automatically provisions any missing tables or columns without dropping existing data or modifying existing passwords.

---

## 6. Setup & Execution Guide

### Prerequisites
- Python 3.10+ installed
- MySQL 8.x Server installed and running on port `3306`
- Modern web browser (Chrome, Edge, Firefox)

### Step 1: Install Python Dependencies
```bash
pip install flask flask-mysqldb flask-bcrypt flask-cors
```

### Step 2: Configure MySQL Credentials
Open `backend/app.py` and verify your local MySQL configuration:
```python
app.config["MYSQL_HOST"] = "127.0.0.1"
app.config["MYSQL_USER"] = "root"
app.config["MYSQL_PASSWORD"] = "your_mysql_password"  # Update with your root password
app.config["MYSQL_DB"] = "axentra"
app.config["MYSQL_PORT"] = 3306
```

### Step 3: Run Database Migration
Initialize or verify all tables using the safe migration script:
```bash
python backend/migrate_tasks_table.py
```

### Step 4: Start the Flask Backend Server
```bash
python backend/app.py
```
*The server will start on `http://127.0.0.1:5000` with active CORS support.*

### Step 5: Launch the Application
Open `login.html` or `index.html` in your web browser.

---

## 7. Default Demo Accounts

| Role | Name | Email | Password |
| :--- | :--- | :--- | :--- |
| **Admin** | Vaishali Singh | `admin@axentra.com` / `vaishali@example.com` | `admin123` |
| **Manager** | Divyansh Singh | `manager@axentra.com` / `divyansh@example.com` | `manager123` |
| **Employee** | Rahul Sharma | `rahul@axentra.com` / `rahul@example.com` | `employee123` |
| **Employee** | Priya Verma | `priya@axentra.com` / `priya@example.com` | `employee123` |

*(All passwords can be securely modified via `settings.html` or custom accounts can be added through the Admin interface).*

---

## 8. College Jury Demonstration Walkthrough (5-Minute Script)

1. **Brand & Landing Page (`index.html`)**:
   - Introduce AXENTRA: *Work Smarter. Decide Better.*
   - Show professional Obsidian Navy theme, responsiveness, and clear value proposition.
2. **Authentication (`login.html`)**:
   - Log in as **Manager (Divyansh Singh)**.
   - Note the seamless role-based routing directly to `manager-dashboard.html`.
3. **Manager Task Delegation**:
   - Go to "Assign Tasks", select team member **Rahul Sharma**, set priority to **High**, set a future deadline, and submit.
   - Point out that the task is stored directly in MySQL and triggers a notification.
4. **Employee Execution (`employee-dashboard.html`)**:
   - Log out and log in as **Rahul Sharma**.
   - Notice the notification bell badge is lit up showing the new task assignment alert.
   - Advance the task status from `Pending` to `Completed`.
5. **Full Workflow Verification (`dashboard.html`)**:
   - Log out and log in as **Admin (Vaishali Singh)**.
   - View the notification bell: show the alert received because an employee completed a task under Manager supervision.
   - Show the live KPI stats cards updating in real time.
6. **Executive Insights & CSV Export**:
   - Navigate to `analytics.html` to showcase live productivity scores and department distribution.
   - Navigate to `predictions.html` to show algorithmically calculated completion forecasts.
   - Navigate to `reports.html` and click **"Export Dynamic Task Report"** to download `Axentra-Team-Report.csv` with live database records.

---

## 9. Comprehensive API Reference

| Endpoint | Method | Role | Description |
| :--- | :---: | :---: | :--- |
| `/api/login` | `POST` | Public | Authenticates credentials with Bcrypt and establishes session. |
| `/api/logout` | `POST` | Any | Destroys current session cookie. |
| `/api/me` | `GET` | Any | Returns authenticated user profile, role, and department. |
| `/api/my-team` | `GET` | Manager | Returns list of team members assigned to the logged-in manager. |
| `/api/tasks` | `GET` | Any | Fetches tasks (role-filtered: employee sees own, manager sees team, admin sees all). |
| `/api/tasks` | `POST` | Manager/Admin | Creates task and dispatches notification to assigned employee. |
| `/api/tasks/<id>/status` | `PUT` | Any | Updates task status and notifies Manager + Admin upon completion. |
| `/api/notifications` | `GET` | Any | Retrieves unread and recent notifications for the logged-in user. |
| `/api/notifications/read-all`| `PUT` | Any | Marks all notifications as read. |
| `/api/notifications/send-to-admin`| `POST` | Manager/Emp | Dispatches high-priority alert or status report directly to Admin. |
| `/api/admin/users` | `GET` | Admin | Retrieves complete directory of users, roles, departments, and managers. |
| `/api/admin/users` | `POST` | Admin | Registers new staff member with Bcrypt hash. |
| `/api/analytics` | `GET` | Any | Returns live productivity scores, task status counts, and department stats. |
| `/api/predictions` | `GET` | Any | Computes expected productivity, workload forecasts, and action items. |
| `/api/settings/profile` | `PUT` | Any | Updates user name, email, and department in MySQL. |
| `/api/settings/password` | `PUT` | Any | Verifies current password with Bcrypt and updates to new password hash. |

---

## 10. Automated Test Suite Verification

AXENTRA includes a complete automated test suite (`test_axentra_system.py`) covering backend endpoints, RBAC checks, notification triggers, and frontend branding integrity:

```bash
python -m unittest test_axentra_system.py
```
**Test Results:**
```
......
----------------------------------------------------------------------
Ran 6 tests in 2.504s

OK (100% Passing)
```

---

## 11. Production Cloud Deployment (GitHub Pages + Render + TiDB Cloud)

### Architecture
- **Frontend:** GitHub Pages (`https://vs333679-ui.github.io/Axentra/`)
- **Backend API:** Render Web Service (`https://axentra-backend.onrender.com`)
- **Database:** TiDB Cloud Serverless (MySQL 8.0 compatible with TLS/SSL)

### Centralized API Configuration (`api-config.js`)
Frontend API requests automatically route based on environment:
- **Localhost / Local file:** routes to `http://127.0.0.1:5000`
- **GitHub Pages:** routes to `DEFAULT_PROD_API_URL` (configured in `api-config.js`)
- **Dynamic override:** set in browser console: `localStorage.setItem("AXENTRA_API_URL", "https://your-service.onrender.com")`

### Render Web Service Deployment:
1. Log in to [Render Dashboard](https://dashboard.render.com).
2. Click **New +** -> **Web Service** -> Connect `vs333679-ui/Axentra`.
3. Configure settings:
   - **Environment:** `Python 3`
   - **Build Command:** `pip install -r backend/requirements.txt`
   - **Start Command:** `gunicorn --chdir backend app:app --bind 0.0.0.0:$PORT --workers 2 --threads 4 --timeout 120`
   - **Plan:** Free
4. Add Environment Variables:
   - `ENVIRONMENT` = `production`
   - `OFFICEIQ_SECRET_KEY` = *(click Generate or enter 32+ character random key)*
   - `FRONTEND_URL` = `https://vs333679-ui.github.io`
   - `MYSQL_HOST` = *(Your TiDB Cloud host, e.g. gateway01.ap-southeast-1.prod.aws.tidbcloud.com)*
   - `MYSQL_PORT` = `4000`
   - `MYSQL_USER` = *(Your TiDB Cloud username, e.g. xxx.root)*
   - `MYSQL_PASSWORD` = *(Your TiDB Cloud password)*
   - `MYSQL_DB` = `axentra`
   - `MYSQL_USE_SSL` = `true`
5. Click **Deploy Web Service**.

---

*AXENTRA — Developed for Intelligent Workplace Excellence.*
