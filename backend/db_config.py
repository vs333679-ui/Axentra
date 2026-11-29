"""Shared AXENTRA database settings.

Reads the project-root .env no matter which folder the command was started from.
Passes TiDB SSL options through to the MySQL driver, supporting both PyMySQL
and native mysqlclient across Windows, Linux (Render), and macOS.
"""

import os
import sys

from dotenv import load_dotenv

# Ensure PyMySQL acts as MySQLdb for broad compatibility and seamless SSL on Windows & Render
try:
    import pymysql
    pymysql.install_as_MySQLdb()
    import pymysql.constants
    import pymysql.cursors
    import pymysql.converters
    import pymysql.err

    sys.modules["MySQLdb"] = pymysql
    sys.modules["_mysql"] = pymysql
    sys.modules["MySQLdb.constants"] = pymysql.constants
    sys.modules["MySQLdb.cursors"] = pymysql.cursors
    sys.modules["MySQLdb.converters"] = pymysql.converters
    sys.modules["MySQLdb.err"] = pymysql.err
    sys.modules["MySQLdb._exceptions"] = pymysql.err
except Exception:
    pass


def project_root():
    return os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))


def load_project_env():
    # Load from project_root/.env and backend/.env with override=True
    root_env = os.path.join(project_root(), ".env")
    backend_env = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
    if os.path.exists(root_env):
        load_dotenv(root_env, override=True)
    if os.path.exists(backend_env):
        load_dotenv(backend_env, override=True)
    return root_env


def is_production():
    # Render sets RENDER=true automatically in production
    if os.environ.get("RENDER") == "true":
        return True
    env = (os.environ.get("ENVIRONMENT") or os.environ.get("FLASK_ENV") or "").lower()
    return env == "production" and os.environ.get("RENDER") == "true"


def require_secret_key():
    secret = os.environ.get("OFFICEIQ_SECRET_KEY") or os.environ.get("SECRET_KEY")
    if secret:
        return secret
    if is_production():
        raise RuntimeError("OFFICEIQ_SECRET_KEY must be set in the environment.")
    # Fallback random key on local start when .env has no secret
    return os.urandom(32).hex()


def _flag(name):
    value = os.environ.get(name)
    if value is None:
        return None
    return value.strip().lower() in ("true", "1", "yes")


def _ca_bundle():
    configured = os.environ.get("MYSQL_SSL_CA")
    if configured and os.path.exists(configured):
        return configured
    try:
        import certifi
        bundle = certifi.where()
        if bundle and os.path.exists(bundle):
            return bundle
    except ImportError:
        pass
    for candidate in (
        "/etc/ssl/certs/ca-certificates.crt",
        "/etc/pki/tls/certs/ca-bundle.crt",
        "/etc/ssl/ca-bundle.pem",
    ):
        if os.path.exists(candidate):
            return candidate
    return None


def is_using_pymysql():
    try:
        import MySQLdb
        return getattr(MySQLdb, "__name__", "") == "pymysql"
    except Exception:
        return False


def mysql_connect_options():
    """Options for database connection. Password is included only for the driver."""
    host = os.environ.get("MYSQL_HOST", "localhost")
    port = int(os.environ.get("MYSQL_PORT", "3306"))
    database = os.environ.get("MYSQL_DB") or os.environ.get("MYSQL_DATABASE") or "axentra"
    use_ssl = _flag("MYSQL_USE_SSL")
    if use_ssl is None:
        use_ssl = host not in ("localhost", "127.0.0.1")

    options = {
        "host": host,
        "user": os.environ.get("MYSQL_USER", "root"),
        "passwd": os.environ.get("MYSQL_PASSWORD") or "",
        "db": database,
        "port": port,
        "charset": "utf8mb4",
    }
    if use_ssl:
        ssl_options = {}
        ca_bundle = _ca_bundle()
        if ca_bundle:
            ssl_options["ca"] = ca_bundle
        options["ssl"] = ssl_options
        if not is_using_pymysql():
            options["ssl_mode"] = "VERIFY_IDENTITY" if ca_bundle else "REQUIRED"
    return options


def apply_flask_mysql(app):
    options = mysql_connect_options()
    app.config["MYSQL_HOST"] = options["host"]
    app.config["MYSQL_USER"] = options["user"]
    app.config["MYSQL_PASSWORD"] = options["passwd"]
    app.config["MYSQL_DB"] = options["db"]
    app.config["MYSQL_PORT"] = options["port"]
    app.config["MYSQL_CHARSET"] = options["charset"]

    custom = {}
    if "ssl" in options:
        custom["ssl"] = options["ssl"]
        if not is_using_pymysql() and "ssl_mode" in options:
            custom["ssl_mode"] = options["ssl_mode"]
    app.config["MYSQL_CUSTOM_OPTIONS"] = custom or None
