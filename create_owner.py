"""Run once after creating the database: python create_owner.py
Creates the first account (the Owner) so you can log in."""
import getpass

import auth
import db

full_name = input("Full name: ").strip()
username = input("Username: ").strip()
password = getpass.getpass("Password (at least 6 characters): ")
if len(password) < 6 or not full_name or not username:
    raise SystemExit("Name, username and a password of 6+ characters are required.")

role = db.query("SELECT role_id FROM role WHERE role_name = 'Owner'")
db.execute(
    "INSERT INTO user_account (role_id, full_name, username, password_hash) VALUES (%s, %s, %s, %s)",
    (role[0]["role_id"], full_name, username, auth.hash_password(password)),
)
print("Owner account created. You can now run: streamlit run app.py")
