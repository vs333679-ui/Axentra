
import os
from getpass import getpass
from dotenv import load_dotenv
from flask import Flask
from flask_mysqldb import MySQL
from flask_bcrypt import Bcrypt

load_dotenv()  # .env project ke root folder mein hai

app = Flask(__name__)
app.config["MYSQL_HOST"] = os.environ.get("MYSQL_HOST", "localhost")
app.config["MYSQL_USER"] = os.environ.get("MYSQL_USER", "root")
app.config["MYSQL_PASSWORD"] = os.environ.get("MYSQL_PASSWORD")
app.config["MYSQL_DB"] = os.environ.get("MYSQL_DB", os.environ.get("MYSQL_DATABASE", "officeiq_db"))
app.config["MYSQL_PORT"] = int(os.environ.get("MYSQL_PORT", 3306))

mysql = MySQL(app)
bcrypt = Bcrypt(app)

email = input("Admin email: ").strip().lower()
name = input("Admin name: ").strip()
password = getpass("Create Admin password: ")
confirm = getpass("Confirm Admin password: ")

if not email or not name or not password:
    raise SystemExit("All fields are required.")

if password != confirm:
    raise SystemExit("Passwords do not match.")

password_hash = bcrypt.generate_password_hash(password).decode("utf-8")

with app.app_context():
    cursor = mysql.connection.cursor()
    try:
        cursor.execute(
            "INSERT INTO users (name, email, password_hash, role) "
            "VALUES (%s, %s, %s, 'Admin')",
            (name, email, password_hash)
        )
        mysql.connection.commit()
        print("Admin account created successfully!")
    except Exception as error:
        mysql.connection.rollback()
        print("Could not create Admin. Check whether this email already exists.")
        print("Error:", error)
    finally:
        cursor.close()
