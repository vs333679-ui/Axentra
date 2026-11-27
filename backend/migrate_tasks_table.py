"""
AXENTRA - Safe Database Migration Script
Creates the missing 'tasks' table and ensures 'manager_id' exists in 'users'
without modifying or deleting any existing records, users, or credentials.
"""

import os
import sys
from dotenv import load_dotenv

# Load .env from project root
dotenv_path = os.path.join(os.path.dirname(__file__), "..", ".env")
load_dotenv(dotenv_path)

try:
    import MySQLdb
except ImportError:
    try:
        import pymysql as MySQLdb
    except ImportError:
        MySQLdb = None

def run_migration():
    if MySQLdb is None:
        print("ERROR: MySQL client library (flask_mysqldb, MySQLdb, or pymysql) not installed.")
        sys.exit(1)

    host = os.environ.get("MYSQL_HOST", "localhost")
    user = os.environ.get("MYSQL_USER", "root")
    password = os.environ.get("MYSQL_PASSWORD")
    database = os.environ.get("MYSQL_DB", "officeiq_db")
    port = int(os.environ.get("MYSQL_PORT", 3306))

    print("==================================================")
    print("AXENTRA Safe Database Migration")
    print(f"Target Database: {database} on {host}:{port}")
    print("==================================================")

    try:
        conn = MySQLdb.connect(
            host=host,
            user=user,
            passwd=password or "",
            db=database,
            port=port
        )
    except Exception as err:
        print(f"ERROR: Could not connect to MySQL database '{database}': {err}")
        print("Please ensure MySQL is running on localhost:3306 and .env has correct credentials.")
        sys.exit(1)

    cursor = conn.cursor()

    try:
        # Step 1: Verify 'users' table exists and preserve all data
        cursor.execute("SHOW TABLES LIKE 'users'")
        if not cursor.fetchone():
            print("WARNING: 'users' table does not exist. Creating users table...")
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS users (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    name VARCHAR(100) NOT NULL,
                    email VARCHAR(120) NOT NULL UNIQUE,
                    password_hash VARCHAR(255) NOT NULL,
                    role ENUM('Admin', 'Manager', 'Employee') NOT NULL,
                    manager_id INT NULL,
                    department VARCHAR(100) DEFAULT 'General',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
            """)
            conn.commit()
            print("-> 'users' table created successfully.")
        else:
            cursor.execute("SELECT COUNT(*) FROM users")
            user_count = cursor.fetchone()[0]
            print(f"-> Verified 'users' table exists with {user_count} existing user record(s). All preserved.")

        # Step 2: Ensure 'manager_id' column exists in 'users'
        cursor.execute("SHOW COLUMNS FROM users LIKE 'manager_id'")
        if not cursor.fetchone():
            print("Adding missing 'manager_id' column to 'users' table...")
            cursor.execute("ALTER TABLE users ADD COLUMN manager_id INT NULL")
            conn.commit()
            print("-> 'manager_id' column added successfully.")
        else:
            print("-> 'manager_id' column already present in 'users'.")

        # Step 3: Safely create 'tasks' table IF NOT EXISTS
        cursor.execute("SHOW TABLES LIKE 'tasks'")
        tasks_exist = bool(cursor.fetchone())

        if tasks_exist:
            cursor.execute("SELECT COUNT(*) FROM tasks")
            task_count = cursor.fetchone()[0]
            print(f"-> 'tasks' table already exists with {task_count} task(s). Preserved.")
        else:
            print("Creating missing 'tasks' table using safe CREATE TABLE IF NOT EXISTS...")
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
            conn.commit()
            print("-> 'tasks' table created successfully with matching columns and foreign keys.")

        # Step 4: Safely create 'notifications' table IF NOT EXISTS
        cursor.execute("SHOW TABLES LIKE 'notifications'")
        notif_exists = bool(cursor.fetchone())

        if notif_exists:
            cursor.execute("SELECT COUNT(*) FROM notifications")
            notif_count = cursor.fetchone()[0]
            print(f"-> 'notifications' table already exists with {notif_count} notification(s). Preserved.")
        else:
            print("Creating missing 'notifications' table using safe CREATE TABLE IF NOT EXISTS...")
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
            conn.commit()
            print("-> 'notifications' table created successfully with matching columns and foreign keys.")

        print("==================================================")
        print("MIGRATION COMPLETED SUCCESSFULLY!")
        print("No existing tables or records were deleted or altered.")
        print("==================================================")

    except Exception as migration_err:
        conn.rollback()
        print(f"MIGRATION ERROR: {migration_err}")
        sys.exit(1)
    finally:
        cursor.close()
        conn.close()

if __name__ == "__main__":
    run_migration()
