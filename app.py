"""LawOfficeTrack: Atty. Susuban Law Office. Run with: streamlit run app.py"""
from datetime import date, datetime, time

import mysql.connector
import pandas as pd
import streamlit as st

import auth
import db

st.set_page_config(page_title="LawOfficeTrack", page_icon="⚖️", layout="wide")

# Which menu items each role can open (see "Users" in the paper)
ROLE_PAGES = {
    "Owner": ["Home", "Clients", "Client Profile", "Cases", "Appointments",
              "Services and Payments", "Reports", "Users and Audit Trail"],
    "Assistant": ["Home", "Clients", "Client Profile", "Appointments"],
    "Financial": ["Home", "Reports"],
}


# ---------------------------------------------------------------- helpers
def me():
    return st.session_state.user


def is_owner():
    return me()["role"] == "Owner"


def peso(x):
    return f"PHP {float(x or 0):,.2f}"


def show(rows, empty="Nothing to show yet."):
    if rows:
        st.dataframe(pd.DataFrame(rows), hide_index=True)
    else:
        st.info(empty)


def save(sql, params, table, details):
    """Insert a row, write the audit log, and show a message."""
    try:
        new_id = db.execute(sql, params)
        db.audit(me()["user_id"], "INSERT", table, new_id or None, details)
        st.success("Saved.")
        return new_id
    except mysql.connector.Error as e:
        st.error(f"Could not save: {e.msg}")
        return None


def update(sql, params, table, record_id, details):
    try:
        db.execute(sql, params)
        db.audit(me()["user_id"], "UPDATE", table, record_id, details)
        st.success("Updated.")
    except mysql.connector.Error as e:
        st.error(f"Could not update: {e.msg}")


def delete_row(sql, params, table, record_id, details):
    """Delete a row and write the audit log (BR25)."""
    try:
        db.execute(sql, params)
        db.audit(me()["user_id"], "DELETE", table, record_id, details)
        st.success("Deleted.")
        st.rerun()
    except mysql.connector.Error as e:
        st.error(f"Could not delete: {e.msg}")


def client_options():
    rows = db.query("SELECT client_id, last_name, first_name FROM client ORDER BY last_name, first_name")
    return {f"{r['last_name']}, {r['first_name']} (#{r['client_id']})": r["client_id"] for r in rows}


def pick_client(label, key):
    options = client_options()
    if not options:
        st.info("Register a client first (Clients page).")
        return None
    return options[st.selectbox(label, list(options), key=key)]


def case_options():
    rows = db.query("SELECT case_id, case_number, title FROM legal_case ORDER BY case_number")
    return {f"{r['case_number']} - {r['title']}": r["case_id"] for r in rows}


# ---------------------------------------------------------------- login
def login_screen():
    st.title("⚖️ LawOfficeTrack")
    st.caption("Atty. Susuban Law Office, Crossing, Libona, Bukidnon")
    with st.form("login"):
        username = st.text_input("Username")
        password = st.text_input("Password", type="password")
        submitted = st.form_submit_button("Log in")
    if submitted:
        try:
            rows = db.query(
                "SELECT u.user_id, u.full_name, u.password_hash, r.role_name "
                "FROM user_account u JOIN role r ON r.role_id = u.role_id "
                "WHERE u.username = %s AND u.is_active = TRUE", (username,))
        except Exception as e:
            st.error(f"Cannot reach the database: {e}")
            return
        if rows and auth.verify_password(password, rows[0]["password_hash"]):
            st.session_state.user = {"user_id": rows[0]["user_id"], "full_name": rows[0]["full_name"],
                                     "role": rows[0]["role_name"]}
            db.audit(rows[0]["user_id"], "LOGIN", "user_account", rows[0]["user_id"], "login")
            st.rerun()
        else:
            st.error("Wrong username or password.")
    # Test query for Part D: proves the app is connected to the database
    try:
        info = db.query("SELECT VERSION() AS version, (SELECT COUNT(*) FROM client) AS clients")[0]
        st.caption(f"Database connected: MySQL {info['version']} | {info['clients']} client record(s)")
    except Exception as e:
        st.error(f"Database not connected: {e}")


# ---------------------------------------------------------------- pages
def page_home():
    st.title("Home")
    role = me()["role"]
    conf = "" if is_owner() else " AND l.is_confidential = 0"

    if role in ("Owner", "Assistant"):
        left, right = st.columns(2)
        with left:
            st.subheader("Today's appointments")
            show(db.query(
                "SELECT TIME_FORMAT(a.appointment_datetime, '%H:%i') AS time, "
                "CONCAT(c.last_name, ', ', c.first_name) AS client, a.purpose, a.status "
                "FROM appointment a JOIN client c ON c.client_id = a.client_id "
                "WHERE DATE(a.appointment_datetime) = CURDATE() ORDER BY a.appointment_datetime"),
                "No appointments today.")
        with right:
            st.subheader("Hearings and deadlines (next 30 days)")
            events = db.query(
                "SELECT e.event_date, e.event_type, l.case_number, l.title, e.remind_days_before, "
                "DATEDIFF(e.event_date, CURDATE()) AS days_left "
                "FROM case_event e JOIN legal_case l ON l.case_id = e.case_id "
                "WHERE e.status = 'Upcoming' AND e.event_date BETWEEN CURDATE() "
                "AND DATE_ADD(CURDATE(), INTERVAL 30 DAY)" + conf + " ORDER BY e.event_date")
            for e in events:  # reminder when the event is within its reminder days (BR8)
                if e["days_left"] <= e["remind_days_before"]:
                    st.warning(f"{e['event_type']} for case {e['case_number']} in {e['days_left']} day(s).")
            show([{k: e[k] for k in ("event_date", "event_type", "case_number", "title", "days_left")}
                  for e in events], "No hearings or deadlines in the next 30 days.")

    if role in ("Owner", "Financial"):
        st.subheader("Money")
        m = db.query("SELECT COALESCE(SUM(balance), 0) AS owed, COALESCE(SUM(is_overdue), 0) AS overdue "
                     "FROM v_fee_balance")[0]
        month = db.query("SELECT COALESCE(SUM(amount), 0) AS paid FROM payment "
                         "WHERE payment_date >= DATE_FORMAT(CURDATE(), '%Y-%m-01')")[0]
        c1, c2, c3 = st.columns(3)
        c1.metric("Collected this month", peso(month["paid"]))
        c2.metric("Unpaid balances", peso(m["owed"]))
        c3.metric("Overdue fees", int(m["overdue"]))
        st.write("**Clients who owe money past the due date**")
        show(db.query(
            "SELECT CONCAT(c.last_name, ', ', c.first_name) AS client, s.service_name AS service, "
            "v.balance, v.due_date FROM v_fee_balance v "
            "JOIN service_availment sa ON sa.availment_id = v.availment_id "
            "JOIN client c ON c.client_id = v.client_id JOIN service s ON s.service_id = sa.service_id "
            "WHERE v.is_overdue = 1 ORDER BY v.due_date"), "No overdue fees.")


def page_clients():
    st.title("Clients")
    with st.expander("Register a new client"):
        with st.form("new_client", clear_on_submit=True):
            c1, c2, c3 = st.columns(3)
            last = c1.text_input("Last name")
            first = c2.text_input("First name")
            middle = c3.text_input("Middle name")
            birthday = c1.date_input("Birthday", value=date(1990, 1, 1), min_value=date(1900, 1, 1),
                                     max_value=date.today())
            contact = c2.text_input("Contact number")
            marital = c3.selectbox("Marital status", ["Single", "Married", "Widowed", "Separated"])
            address = st.text_input("Address")
            if st.form_submit_button("Save client"):
                if not last.strip() or not first.strip():
                    st.error("Last name and first name are required.")
                else:
                    save("INSERT INTO client (last_name, first_name, middle_name, birthday, address, contact_no, "
                         "marital_status, created_by) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
                         (last.strip(), first.strip(), middle.strip() or None, birthday, address.strip() or None,
                          contact.strip() or None, marital, me()["user_id"]), "client", "new client")
    term = st.text_input("Search by name")
    like = f"%{term}%"
    show(db.query("SELECT client_id AS id, last_name, first_name, birthday, "
                  "TIMESTAMPDIFF(YEAR, birthday, CURDATE()) AS age, address, contact_no FROM client "
                  "WHERE last_name LIKE %s OR first_name LIKE %s ORDER BY last_name, first_name", (like, like)),
         "No clients found.")
    if is_owner():
        with st.expander("Delete a client (only if the client has no other records)"):
            cid = pick_client("Client to delete", "del_client")
            if cid:
                used = db.query(
                    "SELECT (SELECT COUNT(*) FROM case_client WHERE client_id = %s) "
                    "+ (SELECT COUNT(*) FROM consultation WHERE client_id = %s) "
                    "+ (SELECT COUNT(*) FROM appointment WHERE client_id = %s) "
                    "+ (SELECT COUNT(*) FROM service_availment WHERE client_id = %s) AS n",
                    (cid, cid, cid, cid))[0]["n"]
                if used:  # BR27: a client with records cannot be deleted
                    st.warning(f"This client has {used} linked record(s) (cases, consultations, appointments or "
                               "services), so the client cannot be deleted.")
                else:
                    sure = st.checkbox("Yes, delete this client", key="del_client_ok")
                    if st.button("Delete client"):
                        if sure:
                            delete_row("DELETE FROM client WHERE client_id = %s", (cid,), "client", cid,
                                       "client deleted")
                        else:
                            st.error("Tick the box to confirm.")


def page_profile():
    st.title("Client Profile")
    cid = pick_client("Choose a client", "prof_client")
    if cid is None:
        return
    c = db.query("SELECT *, TIMESTAMPDIFF(YEAR, birthday, CURDATE()) AS age FROM client "
                 "WHERE client_id = %s", (cid,))[0]
    st.subheader(f"{c['first_name']} {c['last_name']}")
    st.write(" | ".join(str(x) for x in [f"Age {c['age']}" if c["age"] is not None else "",
                                         f"Born {c['birthday']}" if c["birthday"] else "", c["marital_status"],
                                         c["address"], c["contact_no"]] if x))
    conf = "" if is_owner() else " AND l.is_confidential = 0"
    names = ["Cases", "Consultations"] + (["Services and payments"] if is_owner() else [])
    tabs = st.tabs(names)

    with tabs[0]:
        show(db.query(
            "SELECT l.case_number, l.title, l.status, l.date_opened, "
            "(SELECT MIN(e.event_date) FROM case_event e WHERE e.case_id = l.case_id "
            "AND e.status = 'Upcoming' AND e.event_date >= CURDATE()) AS next_hearing_or_deadline "
            "FROM case_client cc JOIN legal_case l ON l.case_id = cc.case_id "
            "WHERE cc.client_id = %s" + conf + " ORDER BY l.date_opened DESC", (cid,)), "No cases for this client.")

    with tabs[1]:
        show(db.query("SELECT consultation_date, concern, outcome FROM consultation "
                      "WHERE client_id = %s ORDER BY consultation_date DESC", (cid,)), "No consultations yet.")
        with st.form("new_consult", clear_on_submit=True):
            when = st.date_input("Date", date.today())
            concern = st.text_input("Main concern")
            outcome = st.selectbox("Outcome", ["Advice only", "Case opened"])
            if st.form_submit_button("Save consultation"):
                save("INSERT INTO consultation (client_id, consultation_date, concern, outcome, created_by) "
                     "VALUES (%s, %s, %s, %s, %s)", (cid, when, concern.strip() or None, outcome, me()["user_id"]),
                     "consultation", "new consultation")

    if is_owner():
        with tabs[2]:
            show(db.query(
                "SELECT sa.availment_date, s.service_name AS service, sa.description, v.fee_amount AS fee, "
                "v.total_paid, v.balance, v.due_date, IF(v.is_overdue, 'OVERDUE', '') AS flag "
                "FROM service_availment sa JOIN service s ON s.service_id = sa.service_id "
                "JOIN v_fee_balance v ON v.availment_id = sa.availment_id "
                "WHERE sa.client_id = %s ORDER BY sa.availment_date DESC", (cid,)), "No services recorded yet.")


def page_cases():
    st.title("Cases")
    clients = client_options()
    with st.expander("Open a new case"):
        with st.form("new_case", clear_on_submit=True):
            n = db.query("SELECT COUNT(*) AS n FROM legal_case")[0]["n"]
            number = st.text_input("Case number", value=f"{date.today().year}-{n + 1:03d}")
            title = st.text_input("Title")
            c1, c2, c3 = st.columns(3)
            case_type = c1.text_input("Case type")
            status = c2.selectbox("Status", ["Open", "Ongoing", "Closed", "Dismissed"])
            opened = c3.date_input("Date opened", date.today())
            background = st.text_area("Background")
            narration = st.text_area("Narration summary (no privileged communications)")
            basis = st.text_area("Legal basis")
            confidential = st.checkbox("Confidential (only the owner can open it)")
            members = st.multiselect("Clients in this case", list(clients))
            party = st.text_input("Party role of these clients", "Complainant")
            if st.form_submit_button("Save case"):
                if not number.strip() or not title.strip() or not members:
                    st.error("Case number, title and at least one client are required.")
                else:
                    case_id = save(
                        "INSERT INTO legal_case (case_number, title, case_type, background, narration_summary, "
                        "legal_basis, status, date_opened, is_confidential, created_by) "
                        "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                        (number.strip(), title.strip(), case_type or None, background or None, narration or None,
                         basis or None, status, opened, confidential, me()["user_id"]), "legal_case", "new case")
                    if case_id:
                        for m in members:
                            save("INSERT INTO case_client (case_id, client_id, party_role) VALUES (%s, %s, %s)",
                                 (case_id, clients[m], party or None), "case_client", "client added to case")

    cases = case_options()
    if cases:
        with st.expander("Add a hearing or deadline"):
            with st.form("new_event", clear_on_submit=True):
                case = st.selectbox("Case", list(cases))
                c1, c2, c3 = st.columns(3)
                kind = c1.selectbox("Type", ["Hearing", "Deadline", "Other"])
                day = c2.date_input("Date", date.today())
                at = c3.time_input("Time", time(9, 0))
                order = st.text_area("Court order (fill in after the hearing)")
                remind = st.number_input("Remind me this many days before", 0, 30, 3)
                if st.form_submit_button("Save"):
                    save("INSERT INTO case_event (case_id, event_type, event_date, event_time, court_order_summary, "
                         "remind_days_before, created_by) VALUES (%s, %s, %s, %s, %s, %s, %s)",
                         (cases[case], kind, day, at, order or None, int(remind), me()["user_id"]),
                         "case_event", kind)
        with st.expander("Update a case status"):
            with st.form("case_status"):
                case = st.selectbox("Case", list(cases), key="status_case")
                new_status = st.selectbox("New status", ["Open", "Ongoing", "Closed", "Dismissed"])
                if st.form_submit_button("Update"):
                    update("UPDATE legal_case SET status = %s WHERE case_id = %s", (new_status, cases[case]),
                           "legal_case", cases[case], "status changed")
    show(db.query(
        "SELECT l.case_number, l.title, l.status, l.date_opened, IF(l.is_confidential, 'Yes', 'No') AS confidential, "
        "(SELECT GROUP_CONCAT(CONCAT(c.last_name, ', ', c.first_name) SEPARATOR '; ') FROM case_client cc "
        "JOIN client c ON c.client_id = cc.client_id WHERE cc.case_id = l.case_id) AS clients "
        "FROM legal_case l ORDER BY l.date_opened DESC"), "No cases yet.")


def page_appointments():
    st.title("Appointments")
    with st.expander("Schedule an appointment", expanded=True):
        cid = pick_client("Client", "appt_client")
        if cid:
            with st.form("new_appt", clear_on_submit=True):
                c1, c2 = st.columns(2)
                day = c1.date_input("Date", date.today())
                at = c2.time_input("Time", time(14, 0))
                purpose = st.text_input("Purpose")
                if st.form_submit_button("Save appointment"):
                    # BR11: warn (do not block) if the lawyer has a hearing that day
                    hearings = db.query("SELECT event_id FROM case_event WHERE event_type = 'Hearing' "
                                        "AND event_date = %s AND status = 'Upcoming'", (day,))
                    if hearings:
                        st.warning("Warning: the lawyer has a hearing on this date. The appointment was still saved.")
                    save("INSERT INTO appointment (client_id, appointment_datetime, purpose, created_by) "
                         "VALUES (%s, %s, %s, %s)", (cid, datetime.combine(day, at), purpose or None,
                                                     me()["user_id"]), "appointment", "new appointment")
    rows = db.query("SELECT a.appointment_id AS id, a.appointment_datetime AS when_, "
                    "CONCAT(c.last_name, ', ', c.first_name) AS client, a.purpose, a.status "
                    "FROM appointment a JOIN client c ON c.client_id = a.client_id "
                    "WHERE a.appointment_datetime >= CURDATE() ORDER BY a.appointment_datetime")
    show(rows, "No upcoming appointments.")
    if rows:
        with st.form("appt_status"):
            ids = st.selectbox("Appointment id", [r["id"] for r in rows])
            new_status = st.selectbox("New status", ["Scheduled", "Rescheduled", "Cancelled", "Missed", "Completed"])
            if st.form_submit_button("Update status"):
                update("UPDATE appointment SET status = %s WHERE appointment_id = %s", (new_status, ids),
                       "appointment", ids, "status changed")
    if rows and is_owner():
        with st.expander("Delete an appointment (for mistakes; use Cancelled for real cancellations)"):
            rid = st.selectbox("Appointment id", [r["id"] for r in rows], key="del_appt")
            sure = st.checkbox("Yes, delete it", key="del_appt_ok")
            if st.button("Delete appointment"):
                if sure:
                    delete_row("DELETE FROM appointment WHERE appointment_id = %s", (rid,), "appointment", rid,
                               "appointment deleted")
                else:
                    st.error("Tick the box to confirm.")


def page_money():
    st.title("Services and Payments")
    t1, t2, t3 = st.tabs(["Record a service", "Record a payment", "Record an expense"])

    with t1:
        cid = pick_client("Client", "svc_client")
        if cid:
            services = {r["service_name"]: r["service_id"] for r in
                        db.query("SELECT service_id, service_name FROM service WHERE is_active = TRUE")}
            cases = {"No case": None}
            for r in db.query("SELECT l.case_id, l.case_number, l.title FROM legal_case l "
                              "JOIN case_client cc ON cc.case_id = l.case_id WHERE cc.client_id = %s", (cid,)):
                cases[f"{r['case_number']} - {r['title']}"] = r["case_id"]
            methods = {r["method_name"]: r["method_id"] for r in
                       db.query("SELECT method_id, method_name FROM payment_method")}
            # Outside the form, so the payment fields appear as soon as it is ticked
            paid_now = st.checkbox("Paid in full today (also record the payment)", key="svc_paid_now")
            with st.form("svc", clear_on_submit=True):
                service = st.selectbox("Service", list(services))
                case = st.selectbox("Case (optional)", list(cases))
                when = st.date_input("Date", date.today())
                desc = st.text_input("Description (for notarial work, the type of act, e.g. Affidavit)")
                fee = st.number_input("Fee (PHP)", min_value=0.0, step=50.0, format="%.2f")
                if paid_now:
                    st.write("**Payment details** (the full fee is recorded as paid on the date above)")
                    p1, p2 = st.columns(2)
                    method = p1.selectbox("Method", list(methods))
                    receipt = p2.text_input("Receipt number")
                    ref = st.text_input("E-wallet reference number (optional)")
                else:
                    has_due = st.checkbox("Set a due date for the balance")
                    due = st.date_input("Due date", date.today())
                if st.form_submit_button("Save service"):
                    if paid_now and (fee <= 0 or not receipt.strip()):
                        st.error("To record it as paid, enter a fee above 0 and a receipt number.")
                    elif paid_now and db.query("SELECT 1 FROM payment WHERE receipt_no = %s", (receipt.strip(),)):
                        st.error("That receipt number is already used.")
                    elif not paid_now and has_due and due < when:
                        st.error("The due date cannot be earlier than the service date.")
                    else:
                        new_id = save(
                            "INSERT INTO service_availment (client_id, case_id, service_id, availment_date, "
                            "description, fee_amount, due_date, created_by) "
                            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
                            (cid, cases[case], services[service], when, desc or None, round(fee, 2),
                             None if paid_now else (due if has_due else None), me()["user_id"]),
                            "service_availment", service)
                        if new_id and paid_now:
                            save("INSERT INTO payment (availment_id, method_id, payment_date, amount, receipt_no, "
                                 "reference_no, received_by) VALUES (%s, %s, %s, %s, %s, %s, %s)",
                                 (new_id, methods[method], when, round(fee, 2), receipt.strip(),
                                  ref.strip() or None, me()["user_id"]), "payment", receipt.strip())

    with t2:
        cid = pick_client("Client", "pay_client")
        if cid:
            fees = {}
            for r in db.query("SELECT v.availment_id, sa.availment_date, s.service_name, v.fee_amount, v.balance "
                              "FROM v_fee_balance v JOIN service_availment sa ON sa.availment_id = v.availment_id "
                              "JOIN service s ON s.service_id = sa.service_id WHERE v.client_id = %s "
                              "ORDER BY sa.availment_date DESC", (cid,)):
                fees[f"{r['availment_date']} - {r['service_name']} (fee {peso(r['fee_amount'])}, "
                     f"balance {peso(r['balance'])})"] = r["availment_id"]
            methods = {r["method_name"]: r["method_id"] for r in
                       db.query("SELECT method_id, method_name FROM payment_method")}
            if not fees:
                st.info("This client has no recorded services yet.")
            else:
                with st.form("pay", clear_on_submit=True):
                    fee = st.selectbox("Pay for", list(fees))
                    c1, c2 = st.columns(2)
                    amount = c1.number_input("Amount (PHP)", min_value=0.0, step=50.0, format="%.2f")
                    paid_on = c2.date_input("Payment date", date.today())
                    method = c1.selectbox("Method", list(methods))
                    receipt = c2.text_input("Receipt number")
                    ref = st.text_input("E-wallet reference number (optional)")
                    if st.form_submit_button("Save payment"):
                        if amount <= 0 or not receipt.strip():
                            st.error("Enter an amount above 0 and a receipt number.")
                        else:
                            save("INSERT INTO payment (availment_id, method_id, payment_date, amount, receipt_no, "
                                 "reference_no, received_by) VALUES (%s, %s, %s, %s, %s, %s, %s)",
                                 (fees[fee], methods[method], paid_on, round(amount, 2), receipt.strip(),
                                  ref.strip() or None, me()["user_id"]), "payment", receipt.strip())

    with t3:
        cats = {r["category_name"]: r["category_id"] for r in
                db.query("SELECT category_id, category_name FROM expense_category")}
        with st.form("exp", clear_on_submit=True):
            cat = st.selectbox("Category", list(cats))
            c1, c2 = st.columns(2)
            day = c1.date_input("Date", date.today())
            amount = c2.number_input("Amount (PHP)", min_value=0.0, step=50.0, format="%.2f")
            desc = st.text_input("Description")
            ref = st.text_input("Receipt reference")
            if st.form_submit_button("Save expense"):
                if amount <= 0:
                    st.error("Amount must be above 0.")
                else:
                    save("INSERT INTO expense (category_id, expense_date, description, amount, receipt_ref, "
                         "recorded_by) VALUES (%s, %s, %s, %s, %s, %s)",
                         (cats[cat], day, desc or None, round(amount, 2), ref or None, me()["user_id"]),
                         "expense", cat)
        st.subheader("Recent expenses")
        recent = db.query("SELECT expense_id AS id, expense_date, description, amount FROM expense "
                          "ORDER BY expense_date DESC, expense_id DESC LIMIT 20")
        show(recent, "No expenses yet.")
        if recent:
            with st.expander("Delete an expense (for mistakes)"):
                eid = st.selectbox("Expense id", [r["id"] for r in recent], key="del_exp")
                sure = st.checkbox("Yes, delete it", key="del_exp_ok")
                if st.button("Delete expense"):
                    if sure:
                        delete_row("DELETE FROM expense WHERE expense_id = %s", (eid,), "expense", eid,
                                   "expense deleted")
                    else:
                        st.error("Tick the box to confirm.")


def report(title, rows, filename):
    st.subheader(title)
    show(rows)
    if rows:
        st.download_button("Download CSV", pd.DataFrame(rows).to_csv(index=False), filename, "text/csv", key=filename)


def summary_by(fmt):
    """Fees charged, payments collected and expenses, shown separately (BR22)."""
    data = {}

    def add(rows, field):
        for r in rows:
            data.setdefault(r["period"], {"period": r["period"], "fees_charged": 0.0,
                                          "payments_collected": 0.0, "expenses": 0.0})[field] = float(r["total"])
    add(db.query(f"SELECT DATE_FORMAT(availment_date, '{fmt}') AS period, SUM(fee_amount) AS total "
                 "FROM service_availment GROUP BY period"), "fees_charged")
    add(db.query(f"SELECT DATE_FORMAT(payment_date, '{fmt}') AS period, SUM(amount) AS total "
                 "FROM payment GROUP BY period"), "payments_collected")
    add(db.query(f"SELECT DATE_FORMAT(expense_date, '{fmt}') AS period, SUM(amount) AS total "
                 "FROM expense GROUP BY period"), "expenses")
    return sorted(data.values(), key=lambda r: r["period"], reverse=True)


def page_reports():
    st.title("Reports")
    st.caption("Use the Download button for a spreadsheet, or your browser's Print (Ctrl+P) to print this page.")
    report("Most requested services and revenue per service", db.query(
        "SELECT s.service_name AS service, COUNT(DISTINCT sa.availment_id) AS times_availed, "
        "COALESCE(SUM(p.amount), 0) AS revenue_collected FROM service s "
        "LEFT JOIN service_availment sa ON sa.service_id = s.service_id "
        "LEFT JOIN payment p ON p.availment_id = sa.availment_id "
        "GROUP BY s.service_name ORDER BY times_availed DESC"), "services.csv")
    report("Monthly summary", summary_by("%Y-%m"), "monthly_summary.csv")
    report("Yearly summary", summary_by("%Y"), "yearly_summary.csv")
    report("Outstanding balances", db.query(
        "SELECT CONCAT(c.last_name, ', ', c.first_name) AS client, s.service_name AS service, v.fee_amount, "
        "v.total_paid, v.balance, v.due_date, IF(v.is_overdue, 'OVERDUE', '') AS flag FROM v_fee_balance v "
        "JOIN service_availment sa ON sa.availment_id = v.availment_id "
        "JOIN client c ON c.client_id = v.client_id JOIN service s ON s.service_id = sa.service_id "
        "WHERE v.balance > 0 ORDER BY v.due_date IS NULL, v.due_date"), "balances.csv")
    st.subheader("Notarial report")
    c1, c2 = st.columns(2)
    year = c1.number_input("Year", 2020, 2100, date.today().year)
    month = c2.number_input("Month", 1, 12, date.today().month)
    rows = db.query(
        "SELECT sa.availment_date AS date, CONCAT(c.last_name, ', ', c.first_name) AS client, "
        "sa.description AS type_of_act, sa.fee_amount AS fee FROM service_availment sa "
        "JOIN client c ON c.client_id = sa.client_id JOIN service s ON s.service_id = sa.service_id "
        "WHERE s.service_name = 'Notarial service' AND YEAR(sa.availment_date) = %s "
        "AND MONTH(sa.availment_date) = %s ORDER BY sa.availment_date", (int(year), int(month)))
    show(rows, "No notarial services in this month.")
    if rows:
        st.download_button("Download CSV", pd.DataFrame(rows).to_csv(index=False), "notarial_report.csv",
                           "text/csv", key="notarial")


def page_users():
    st.title("Users and Audit Trail")
    roles = {r["role_name"]: r["role_id"] for r in db.query("SELECT role_id, role_name FROM role")}
    with st.expander("Create a user account"):
        with st.form("new_user", clear_on_submit=True):
            name = st.text_input("Full name")
            username = st.text_input("Username")
            role = st.selectbox("Role", list(roles))
            password = st.text_input("Password (at least 6 characters)", type="password")
            if st.form_submit_button("Create account"):
                if not name.strip() or not username.strip() or len(password) < 6:
                    st.error("Name, username and a password of 6+ characters are required.")
                else:
                    save("INSERT INTO user_account (role_id, full_name, username, password_hash) "
                         "VALUES (%s, %s, %s, %s)", (roles[role], name.strip(), username.strip(),
                                                     auth.hash_password(password)), "user_account", "new user")
    st.subheader("Users")
    show(db.query("SELECT u.username, u.full_name, r.role_name AS role, u.is_active FROM user_account u "
                  "JOIN role r ON r.role_id = u.role_id ORDER BY u.username"))
    st.subheader("Latest 100 actions")
    show(db.query("SELECT l.action_time, u.username, l.action_type, l.table_name, l.record_id, l.details "
                  "FROM audit_log l JOIN user_account u ON u.user_id = l.user_id "
                  "ORDER BY l.log_id DESC LIMIT 100"))


PAGES = {"Home": page_home, "Clients": page_clients, "Client Profile": page_profile, "Cases": page_cases,
         "Appointments": page_appointments, "Services and Payments": page_money, "Reports": page_reports,
         "Users and Audit Trail": page_users}


def main():
    if "user" not in st.session_state:
        login_screen()
        return
    st.sidebar.title("⚖️ LawOfficeTrack")
    st.sidebar.caption("Atty. Susuban Law Office")
    st.sidebar.write(f"**{me()['full_name']}** ({me()['role']})")
    choice = st.sidebar.radio("Menu", ROLE_PAGES.get(me()["role"], ["Home"]))
    if st.sidebar.button("Log out"):
        del st.session_state["user"]
        st.rerun()
    PAGES[choice]()


main()
