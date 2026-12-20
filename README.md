# ⚖️ LawOfficeTrack

A client, case and fee management system for **Atty. Susuban Law Office** (Crossing, Libona, Bukidnon).
It replaces notebooks, a personal calendar and loose receipts with one database that the lawyer can open from a computer, phone or tablet.

Made for the *Fundamentals of Database Systems* class, Department of Computer Science, USTP.

## Documentation Link

 https://docs.google.com/document/d/18xSl5By8lU3Xp9f2wykhn6p1FVCWlHbqdZzpo6l3w10/edit?usp=sharing
 
 ---
 
## Live Application

(https://lawofficetrack.streamlit.app/) 
 
## Features

| Area | What it does |
|---|---|
| Clients | Register clients, search by name, see a one-page client profile |
| Consultations | Record a consultation, with or without a resulting case |
| Cases | Open cases with several clients, mark them Confidential, add hearings and deadlines, update status |
| Appointments | Schedule, reschedule, cancel or mark missed; warns when the lawyer has a hearing that day |
| Services and payments | Record services with a fee and due date, partial payments, receipts, and expenses |
| Home page | Today's appointments, hearing and deadline reminders, unpaid and overdue balances |
| Reports | Most requested services, revenue per service, monthly and yearly summaries, outstanding balances, notarial report (CSV download or browser print) |
| Security | Individual accounts with roles (Owner, Assistant, Financial), Confidential cases hidden from non-owners, audit trail of every change |

## Tech stack and why

- **Python + Streamlit** for the interface. Streamlit turns Python into a web app that opens in a browser, so the owner can use it on a phone or tablet without us building a separate mobile app. It is quick to learn for a team new to web development.
- **MySQL 8** for the database. It is a relational database with foreign keys and CHECK constraints, which enforce our business rules (for example, a payment amount must be above 0 and receipt numbers cannot repeat).
- **mysql-connector-python** to connect Python to MySQL, and **pandas** to show query results as tables.

## Database

16 tables in third normal form. The full script is in [`schema.sql`](schema.sql). Main tables: `client`, `legal_case`, `case_client`, `consultation`, `appointment`, `case_event`, `service`, `service_availment`, `payment`, `expense`, `document`, `user_account`, `role`, `audit_log`.
The balance of a fee is never stored. The view `v_fee_balance` calculates it as fee minus payments.

## How to run it

You need **Python 3.11 or newer** and **MySQL 8**.

1. Download or clone this repository and open a terminal in its folder.
2. Install the packages:
   ```
   pip install -r requirements.txt
   ```
3. Create the database (enter your MySQL root password when asked):
   ```
   mysql -u root -p < schema.sql
   ```
4. Copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml` and put your MySQL password in it.
5. Create the first (Owner) account:
   ```
   python create_owner.py
   ```
6. Optional: load fictional demo data (run once):
   ```
   mysql -u root -p lawofficetrack < sample_data.sql
   ```
7. Start the app:
   ```
   streamlit run app.py
   ```
   The login page shows a line such as "Database connected: MySQL 8.x | 4 client record(s)". That is the test query proving the app is connected.

**Open it from a phone or tablet** on the same Wi-Fi: run `streamlit run app.py --server.address 0.0.0.0`, then open `http://<the computer's IP address>:8501` on the phone.

**Backup:** `mysqldump -u root -p lawofficetrack > backup.sql`. Schedule this with Windows Task Scheduler or cron and copy the file to an external drive or cloud storage.

## Roles

| Role | Can do |
|---|---|
| Owner | Everything, including Confidential cases, finances, users and the audit trail |
| Assistant | Clients, consultations, appointments, schedules. No financial records or Confidential cases |
| Financial | Financial home page and reports only |


## Team

| Name | Role | GitHub |
|---|---|---|
| French Jay Susuban | Back-end, QA, Repo Moderator | frenchsusuban-eng |
| John Vladimir Jimenez | Front-end | Kitseee|
| Johnlie Aldevera | Database Lead | N\A |
| Kent Aranas | Design Documentor/Tester | Kxnt-CrytpoNazi |
| Risen Nangcas | Paper Lead | N\A |

## Notes

- All sample data is fictional. Real client information must never be committed to this repository.
- `.streamlit/secrets.toml` holds the database password and is ignored by Git. Never upload it.
