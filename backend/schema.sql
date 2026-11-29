-- AXENTRA Database Schema & Seed Data
-- Database: axentra (compatible with MySQL 8.0 & TiDB Cloud Serverless)

CREATE DATABASE IF NOT EXISTS axentra;
USE axentra;

-- 1. Users Table
CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    email VARCHAR(120) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    role ENUM('Admin', 'Manager', 'Employee') NOT NULL,
    manager_id INT NULL,
    department VARCHAR(100) DEFAULT 'General',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (manager_id) REFERENCES users(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 2. Tasks Table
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
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    KEY idx_tasks_employee (employee_id),
    KEY idx_tasks_manager (manager_id),
    FOREIGN KEY (employee_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (manager_id) REFERENCES users(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 3. Notifications Table
CREATE TABLE IF NOT EXISTS notifications (
    id INT AUTO_INCREMENT PRIMARY KEY,
    sender_id INT NULL,
    receiver_id INT NULL,
    receiver_role ENUM('Admin', 'Manager', 'Employee') NULL,
    task_id INT NULL,
    title VARCHAR(255) NOT NULL,
    message TEXT NOT NULL,
    type VARCHAR(50) DEFAULT 'task_status',
    is_read TINYINT(1) DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    KEY idx_notif_receiver (receiver_id),
    KEY idx_notif_role (receiver_role),
    FOREIGN KEY (sender_id) REFERENCES users(id) ON DELETE SET NULL,
    FOREIGN KEY (receiver_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (task_id) REFERENCES tasks(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 4. Seed Accounts
-- Passwords:
-- admin@axentra.com / vaishali@example.com: admin123
-- manager@axentra.com / divyansh@example.com: manager123
-- rahul@axentra.com / rahul@example.com: employee123
-- priya@axentra.com / priya@example.com: employee123

INSERT INTO users (id, name, email, password_hash, role, manager_id, department)
VALUES
(1, 'Vaishali Singh', 'admin@axentra.com', '$2b$12$84jmL0sCv0Yb0iVdLyT8vOdBUQW1Y0h3WSrcIVGuhwHz/Wbag3JMy', 'Admin', NULL, 'Executive'),
(2, 'Divyansh Singh', 'manager@axentra.com', '$2b$12$GNaAiiPM0fSgSLTOZxLEz.lf3DA5G7JTLaSd9vWaMl0WxsVMaFgcW', 'Manager', NULL, 'Technology'),
(3, 'Rahul Sharma', 'rahul@axentra.com', '$2b$12$RidtJL/OOXGKyPBY.smsoOi5d/N2Ftq.FFkX7OlggjUB9mBCa0fq.', 'Employee', 2, 'Development'),
(4, 'Priya Verma', 'priya@axentra.com', '$2b$12$RidtJL/OOXGKyPBY.smsoOi5d/N2Ftq.FFkX7OlggjUB9mBCa0fq.', 'Employee', 2, 'Marketing'),
(10, 'Vaishali Singh', 'vaishali@example.com', '$2b$12$84jmL0sCv0Yb0iVdLyT8vOdBUQW1Y0h3WSrcIVGuhwHz/Wbag3JMy', 'Admin', NULL, 'Executive'),
(20, 'Divyansh Singh', 'divyansh@example.com', '$2b$12$GNaAiiPM0fSgSLTOZxLEz.lf3DA5G7JTLaSd9vWaMl0WxsVMaFgcW', 'Manager', NULL, 'Technology')
ON DUPLICATE KEY UPDATE name=VALUES(name), password_hash=VALUES(password_hash), role=VALUES(role), manager_id=VALUES(manager_id), department=VALUES(department);

-- 5. Sample Tasks
INSERT INTO tasks (title, description, employee_id, manager_id, priority, deadline, status)
VALUES
('Prepare weekly sprint report', 'Summarize key deliverables and blockers for the development team.', 3, 2, 'High', CURDATE() + INTERVAL 2 DAY, 'In Progress'),
('Review API authentication endpoints', 'Inspect token handling and session cookies across frontend dashboards.', 3, 2, 'High', CURDATE() + INTERVAL 3 DAY, 'Pending'),
('Design product marketing deck', 'Create slide assets for the AXENTRA product release.', 4, 2, 'Medium', CURDATE() + INTERVAL 5 DAY, 'Pending'),
('Update task tracking analytics', 'Verify that status changes reflect in real-time on manager dashboard.', 4, 2, 'Low', CURDATE() + INTERVAL 7 DAY, 'Completed')
ON DUPLICATE KEY UPDATE title=VALUES(title);
