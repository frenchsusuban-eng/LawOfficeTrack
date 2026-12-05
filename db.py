"""Database helpers: connect to MySQL, run queries, write the audit log."""
import pathlib
import tomllib  # needs Python 3.11 or newer

import mysql.connector

SECRETS = pathlib.Path(__file__).parent / ".streamlit" / "secrets.toml"


def get_conn():
    """Open a new connection using the details in .streamlit/secrets.toml."""
    with open(SECRETS, "rb") as f:
        cfg = tomllib.load(f)["mysql"]
    return mysql.connector.connect(
        host=cfg["host"], port=int(cfg.get("port", 3306)),
        user=cfg["user"], password=cfg["password"], database=cfg["database"],
    )


def query(sql, params=None):
    """Run a SELECT and return a list of dictionaries (one per row)."""
    conn = get_conn()
    try:
        cur = conn.cursor(dictionary=True)
        cur.execute(sql, params)
        return cur.fetchall()
    finally:
        conn.close()


def execute(sql, params=None):
    """Run an INSERT or UPDATE. Returns the new row id (for INSERT)."""
    conn = get_conn()
    try:
        cur = conn.cursor()
        cur.execute(sql, params)
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()


def audit(user_id, action, table, record_id=None, details=""):
    """Write one row to audit_log: who did what, and when (BR25)."""
    execute(
        "INSERT INTO audit_log (user_id, action_type, table_name, record_id, details) "
        "VALUES (%s, %s, %s, %s, %s)",
        (user_id, action, table, record_id, details),
    )
