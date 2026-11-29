
import os
from getpass import getpass
from dotenv import load_dotenv
from flask import Flask
from flask_mysqldb import MySQL
from flask_bcrypt import Bcrypt

# Load .env from the main javas folder
load_dotenv(os.path.join(os.path.dirname(__file__), "..", ".env"))

app = Flask(__name__)
app.config["MYSQL_HOST"] = os.environ.get("MYSQL_HOST", "localhost")
app.config["MYSQL_USER"] = os.environ.get("MYSQL_USER", "root")
app.config["MYSQL_PASSWORD"] = os.environ.get("MYSQL_PASSWORD")
app.config["MYSQL_DB"] = os.environ.get("MYSQL_DB", os.environ.get("MYSQL_DATABASE", "officeiq_db"))
app.config["MYSQL_PORT"] = int(os.environ.get("MYSQL_PORT", 3306))

mysql = MySQL(app)
bcrypt = Bcrypt(app)

with app.app_context():
    cursor = mysql.connection.cursor()

    try:
        for role, count in [("Manager", 2), ("Employee", 3)]:
            for number in range(1, count + 1):
                print(f"\nCreate {role} {number}")
                name = input("Name: ").strip()
                email = input("Email: ").strip().lower()
                password = getpass("Password: ")
                confirm = getpass("Confirm password: ")

                if not name or not email or not password:
                    print("All fields are required. Skipping this account.")
                    continue

                if password != confirm:
                    print("Passwords do not match. Skipping this account.")
                    continue

                password_hash = bcrypt.generate_password_hash(
                    password
                ).decode("utf-8")

                try:
                    cursor.execute(
                        "INSERT INTO users (name, email, password_hash, role) "
                        "VALUES (%s, %s, %s, %s)",
                        (name, email, password_hash, role)
                    )
                    mysql.connection.commit()
                    print(f"{role} account created successfully!")
                except Exception:
                    mysql.connection.rollback()
                    print(
                        "Account not created. Check whether the email "
                        "already exists."
                    )

    finally:
        cursor.close()

print("\nUser setup finished.")
