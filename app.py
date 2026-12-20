"""LawOfficeTrack: Atty. Susuban Law Office. Run with: streamlit run app.py"""
from datetime import date, datetime, time
from decimal import Decimal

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
    rows = db.query("SELECT c.client_id, c.client_type, " + NAME + " AS name FROM client c ORDER BY name")
    return {f"{r['name']}{' [Org]' if r['client_type'] == 'Organization' else ''} (#{r['client_id']})": r["client_id"]
            for r in rows}


def pick_client(label, key):
    options = client_options()
    if not options:
        st.info("Register a client first (Clients page).")
        return None
    return options[st.selectbox(label, list(options), key=key)]


def case_options():
    rows = db.query("SELECT case_id, case_number, title FROM legal_case ORDER BY case_number")
    return {f"{r['case_number']} - {r['title']}": r["case_id"] for r in rows}


# ---------------------------------------------------------------- clients: types, optional info, edit, receipt
TYPES = {"Individual / Government Name": "Individual", "Company / Organization Name": "Organization"}
TYPE_LABEL = {"Individual": "Individual", "Organization": "Company / Organization"}
MARITAL = ["", "Single", "Married", "Widowed", "Separated"]  # "" means not provided
# SQL for a client's display name (alias c): the organization name, or "Last, First"
NAME = "IF(c.client_type = 'Organization', c.organization_name, CONCAT(c.last_name, ', ', c.first_name))"
# Search by any part of a person's name or an organization's name (3 placeholders)
SEARCH = "(c.last_name LIKE %s OR c.first_name LIKE %s OR c.organization_name LIKE %s)"


def opt(text):
    """Optional text: blank becomes None (NULL in the database)."""
    return text.strip() or None


def full_name(c):
    """Name as written on a receipt or heading: 'First Middle Last' or the organization name."""
    if c["client_type"] == "Organization":
        return c["organization_name"]
    return " ".join(x for x in (c["first_name"], c["middle_name"], c["last_name"]) if x)


def client_details(c):
    """The client type plus whichever optional details were provided."""
    parts = [TYPE_LABEL[c["client_type"]]]
    if c.get("birthday"):
        parts.append(f"Born {c['birthday']} (age {c['age']})")
    for x in (c.get("marital_status"), c.get("address"), c.get("contact_no")):
        if x:
            parts.append(str(x))
    if len(parts) == 1:
        parts.append("No other details on file")
    return parts


def new_client_form(key, ctype):
    """Register a client. Only the name is required. Returns the new client_id, or None."""
    with st.form(f"{key}_new_{ctype}", clear_on_submit=True):
        if ctype == "Individual":
            c1, c2, c3 = st.columns(3)
            last = c1.text_input("Last name *")
            first = c2.text_input("First name *")
            middle = c3.text_input("Middle name (optional)")
            birthday = st.date_input("Birthday (optional)", value=None, min_value=date(1900, 1, 1),
                                     max_value=date.today())
            marital = st.selectbox("Marital status (optional)", MARITAL, format_func=lambda x: x or "Not provided")
        else:
            org = st.text_input("Company / organization name *")
        address = st.text_input("Address (optional)")
        contact = st.text_input("Contact number (optional)")
        same_ok = st.checkbox("Create even if a client with this name already exists")
        st.caption("Only the name is required. Address, contact number and birthday can be left blank and "
                   "added later with Edit Client.")
        if not st.form_submit_button("Save client"):
            return None
    if ctype == "Individual":
        if not last.strip() or not first.strip():
            st.error("Last name and first name are required.")
            return None
        dup = db.query("SELECT client_id FROM client WHERE client_type = 'Individual' AND LOWER(last_name) = "
                       "LOWER(%s) AND LOWER(first_name) = LOWER(%s)", (last.strip(), first.strip()))
        sql = ("INSERT INTO client (client_type, last_name, first_name, middle_name, birthday, marital_status, "
               "address, contact_no, created_by) VALUES ('Individual', %s, %s, %s, %s, %s, %s, %s, %s)")
        params = (last.strip(), first.strip(), opt(middle), birthday, marital or None, opt(address), opt(contact),
                  me()["user_id"])
    else:
        if not org.strip():
            st.error("The company / organization name is required.")
            return None
        dup = db.query("SELECT client_id FROM client WHERE client_type = 'Organization' AND "
                       "LOWER(organization_name) = LOWER(%s)", (org.strip(),))
        sql = ("INSERT INTO client (client_type, organization_name, address, contact_no, created_by) "
               "VALUES ('Organization', %s, %s, %s, %s)")
        params = (org.strip(), opt(address), opt(contact), me()["user_id"])
    if dup and not same_ok:
        st.error("A client with this name already exists. Select that profile, or tick the box to create another.")
        return None
    return save(sql, params, "client", "new client")


def edit_client_form(cid, key, picker_key=None):
    """Update an existing client in place (same client_id, so cases, services and receipts stay linked)."""
    c = db.query("SELECT *, TIMESTAMPDIFF(YEAR, birthday, CURDATE()) AS age FROM client WHERE client_id = %s",
                 (cid,))[0]
    labels = list(TYPES)
    current = next(k for k, v in TYPES.items() if v == c["client_type"])
    type_label = st.radio("Client type", labels, index=labels.index(current), key=f"{key}_etype_{cid}",
                          horizontal=True)
    ctype = TYPES[type_label]
    changed = ctype != c["client_type"]
    if changed:
        st.warning("Changing the client type replaces the name fields. The client's cases, services, payments "
                   "and receipts stay linked to this same client.")
    with st.form(f"{key}_edit_{cid}_{ctype}"):
        if ctype == "Individual":
            c1, c2, c3 = st.columns(3)
            last = c1.text_input("Last name *", c["last_name"] or "")
            first = c2.text_input("First name *", c["first_name"] or "")
            middle = c3.text_input("Middle name (optional)", c["middle_name"] or "")
            birthday = st.date_input("Birthday (optional)", value=c["birthday"], min_value=date(1900, 1, 1),
                                     max_value=date.today())
            marital = st.selectbox("Marital status (optional)", MARITAL, index=MARITAL.index(c["marital_status"] or ""),
                                   format_func=lambda x: x or "Not provided")
        else:
            org = st.text_input("Company / organization name *", c["organization_name"] or "")
        address = st.text_input("Address (optional)", c["address"] or "")
        contact = st.text_input("Contact number (optional)", c["contact_no"] or "")
        confirm = st.checkbox("Yes, change the client type") if changed else True
        saved = st.form_submit_button("Save changes")
    if not saved:
        return
    if ctype == "Individual" and (not last.strip() or not first.strip()):
        st.error("Last name and first name are required.")
        return
    if ctype == "Organization" and not org.strip():
        st.error("The company / organization name is required.")
        return
    if not confirm:
        st.error("Tick the box to confirm the change of client type.")
        return
    if ctype == "Individual":
        new = {"name": f"{last.strip()}, {first.strip()}", "birthday": birthday, "address": opt(address),
               "contact": opt(contact)}
        old = {"name": f"{c['last_name']}, {c['first_name']}" if c["client_type"] == "Individual" else None,
               "birthday": c["birthday"], "address": c["address"], "contact": c["contact_no"]}
        sql = ("UPDATE client SET client_type = 'Individual', last_name = %s, first_name = %s, middle_name = %s, "
               "organization_name = NULL, birthday = %s, marital_status = %s, address = %s, contact_no = %s "
               "WHERE client_id = %s")
        params = (last.strip(), first.strip(), opt(middle), birthday, marital or None, opt(address), opt(contact), cid)
        shown = f"{last.strip()}, {first.strip()}"
    else:
        new = {"name": org.strip(), "birthday": None, "address": opt(address), "contact": opt(contact)}
        old = {"name": c["organization_name"], "birthday": c["birthday"], "address": c["address"],
               "contact": c["contact_no"]}
        sql = ("UPDATE client SET client_type = 'Organization', organization_name = %s, last_name = NULL, "
               "first_name = NULL, middle_name = NULL, birthday = NULL, marital_status = NULL, address = %s, "
               "contact_no = %s WHERE client_id = %s")
        params = (org.strip(), opt(address), opt(contact), cid)
        shown = org.strip()
    fields = [k for k in new if new[k] != old[k]] + (["type"] if changed else [])
    try:
        db.execute(sql, params)
        db.audit(me()["user_id"], "UPDATE", "client", cid, "updated: " + (", ".join(fields) or "no changes"))
    except mysql.connector.Error as e:
        st.error(f"Could not update: {e.msg}")
        return
    st.session_state[f"{key}_editing_{cid}"] = False
    if picker_key:  # keep this client selected in the picker after a rename
        st.session_state[picker_key + "_pending"] = {
            "type_label": type_label, "label": f"{shown} (#{cid})",
            "search": org.strip() if ctype == "Organization" else last.strip()}
    st.session_state["flash"] = "Client information updated."
    st.rerun()


def edit_client_button(cid, key, picker_key=None):
    """A visible Edit Client button that opens the edit form."""
    flag = f"{key}_editing_{cid}"
    if st.button("✏️ Edit Client", key=f"{key}_editbtn_{cid}"):
        st.session_state[flag] = not st.session_state.get(flag, False)
    if st.session_state.get(flag):
        edit_client_form(cid, key, picker_key)


def client_picker(key, allow_new=True):
    """Choose the client type, search, and pick an existing client or create one on the spot."""
    pend = st.session_state.pop(key + "_pending", None)  # set by "new client" / "edit client" before a rerun
    if pend:
        st.session_state[key + "_type"] = pend["type_label"]
        st.session_state[key + "_search"] = pend["search"]
        st.session_state[key + "_pick"] = pend["label"]
    type_label = st.radio("Client type", list(TYPES), key=key + "_type", horizontal=True)
    ctype = TYPES[type_label]
    term = st.text_input("Search by " + ("person's name" if ctype == "Individual" else "organization name"),
                         key=key + "_search")
    like = f"%{term.strip()}%"
    rows = db.query("SELECT c.client_id, " + NAME + " AS name FROM client c WHERE c.client_type = %s AND "
                    + SEARCH + " ORDER BY name LIMIT 50", (ctype, like, like, like))
    options = {f"{r['name']} (#{r['client_id']})": r["client_id"] for r in rows}
    NEW = "➕ New client"
    choices = list(options) + ([NEW] if allow_new else [])
    if not choices:
        st.info("No client found.")
        return None
    pick = st.selectbox("Select the client", choices, key=key + "_pick")
    if pick == NEW:
        new_id = new_client_form(key, ctype)
        if new_id:
            row = db.query("SELECT c.last_name, c.organization_name, " + NAME + " AS name FROM client c "
                           "WHERE c.client_id = %s", (new_id,))[0]
            st.session_state[key + "_pending"] = {
                "type_label": type_label, "label": f"{row['name']} (#{new_id})",
                "search": row["organization_name"] or row["last_name"]}
            st.session_state["flash"] = "Client profile created. You can continue."
            st.rerun()
        return None
    cid = options[pick]
    c = db.query("SELECT *, TIMESTAMPDIFF(YEAR, birthday, CURDATE()) AS age FROM client WHERE client_id = %s",
                 (cid,))[0]
    st.caption(" | ".join(client_details(c)))
    edit_client_button(cid, key, picker_key=key)
    return cid


def render_receipt(pid):
    """Show one receipt. The client's type and name are read from the client profile."""
    rows = db.query(
        "SELECT p.receipt_no, p.payment_date, p.amount, p.reference_no, m.method_name, u.full_name AS issued_by, "
        "c.client_type, c.first_name, c.middle_name, c.last_name, c.organization_name, c.address, c.contact_no, "
        "s.service_name, sa.description, sa.quantity, sa.unit_price, v.fee_amount, v.total_paid, v.balance "
        "FROM payment p JOIN payment_method m ON m.method_id = p.method_id "
        "JOIN user_account u ON u.user_id = p.received_by "
        "JOIN service_availment sa ON sa.availment_id = p.availment_id "
        "JOIN client c ON c.client_id = sa.client_id JOIN service s ON s.service_id = sa.service_id "
        "JOIN v_fee_balance v ON v.availment_id = sa.availment_id WHERE p.payment_id = %s", (pid,))
    if not rows:
        return
    r = rows[0]
    with st.container(border=True):
        st.markdown("### Atty. Susuban Law Office")
        st.caption("Crossing, Libona, Bukidnon")
        a, b = st.columns(2)
        a.write(f"**Receipt No.:** {r['receipt_no']}")
        b.write(f"**Date:** {r['payment_date']}")
        st.write(f"**Received from:** {full_name(r)}")
        st.write(f"**Client type:** {TYPE_LABEL[r['client_type']]}")
        extra = [x for x in (r["address"], r["contact_no"]) if x]
        if extra:
            st.write(" | ".join(extra))
        what = (r["service_name"] + (f" - {r['description']}" if r["description"] else "")).replace("|", "/")
        unit = peso(r["unit_price"]) if r["unit_price"] is not None else "-"
        st.markdown("| Description | Qty | Unit price | Amount |\n|---|---:|---:|---:|\n"
                    f"| {what} | {int(r['quantity'])} | {unit} | {peso(r['fee_amount'])} |")
        st.write(f"**Total:** {peso(r['fee_amount'])}")
        st.write(f"**Amount received:** {peso(r['amount'])} ({r['method_name']}"
                 + (f", ref. {r['reference_no']}" if r["reference_no"] else "") + ")")
        st.write(f"**Total paid so far:** {peso(r['total_paid'])} | **Balance:** {peso(r['balance'])}")
        st.caption(f"Received by {r['issued_by']}")
    st.caption("To print this receipt, use your browser's Print (Ctrl+P).")


def money(x):
    """A number entered in the form as a 2-decimal Decimal (None stays None)."""
    return None if x is None else Decimal(str(x)).quantize(Decimal("0.01"))


def line_total(qty, unit_price, fee):
    """Receipt line total: Qty x Unit price when a unit price is entered; otherwise the fee as entered."""
    if unit_price is not None:
        return (Decimal(int(qty)) * money(unit_price)).quantize(Decimal("0.01"))
    return money(fee)


NEW_SERVICE = "➕ Add a new service"


def service_select(key, services, current=None):
    """Pick an existing service or choose to add a new one. Nothing is saved until the receipt is saved."""
    names = list(services) + [NEW_SERVICE]
    choice = st.selectbox("Service", names, index=names.index(current) if current in names else 0,
                          key=f"{key}_service")
    new_name = None
    if choice == NEW_SERVICE:
        new_name = st.text_input("New service name (for example Memorandum of Agreement (MOA))",
                                 key=f"{key}_newservice")
        st.caption("A new service is saved to the Services list and can be used in future receipts.")
    return choice, new_name


def resolve_service(choice, new_name, services):
    """Return (service_id, service_name). Creates a custom service if needed and never duplicates a name."""
    if choice != NEW_SERVICE:
        return services[choice], choice
    name = " ".join((new_name or "").split())
    if not name:
        st.error("Enter the name of the new service.")
        return None, None
    if len(name) > 60:
        st.error("The service name can have at most 60 characters.")
        return None, None
    found = db.query("SELECT service_id, service_name, is_active FROM service WHERE LOWER(service_name) = LOWER(%s)",
                     (name,))
    if found:  # already in the Services list: use it instead of creating a duplicate
        if not found[0]["is_active"]:
            db.execute("UPDATE service SET is_active = TRUE WHERE service_id = %s", (found[0]["service_id"],))
        st.info(f"\"{found[0]['service_name']}\" is already in the Services list, so the existing service was used.")
        return found[0]["service_id"], found[0]["service_name"]
    sid = save("INSERT INTO service (service_name) VALUES (%s)", (name,), "service", name)
    return (sid, name) if sid else (None, None)


def save_receipt_line(choice, new_name, services, availment_id, qty, unit, total, desc, details):
    """Update a receipt's service line and, if needed, create the custom service, in ONE transaction.
    If anything fails, everything is rolled back, so no unused custom service is left behind.
    Returns a notice when an existing service was reused instead of creating a duplicate."""
    name = None
    if choice == NEW_SERVICE:
        name = " ".join((new_name or "").split())
        if not name:
            raise ValueError("Enter the name of the new service.")
        if len(name) > 60:
            raise ValueError("The service name can have at most 60 characters.")
    uid = me()["user_id"]
    notice = None
    conn = db.get_conn()  # one connection for the whole change; nothing is saved until commit()
    try:
        cur = conn.cursor(dictionary=True)
        if name is None:
            service_id = services[choice]
        else:
            cur.execute("SELECT service_id, service_name, is_active FROM service "
                        "WHERE LOWER(service_name) = LOWER(%s)", (name,))
            found = cur.fetchall()
            if found:  # already in the Services list: reuse it, never duplicate
                service_id = found[0]["service_id"]
                if not found[0]["is_active"]:
                    cur.execute("UPDATE service SET is_active = TRUE WHERE service_id = %s", (service_id,))
                notice = f"\"{found[0]['service_name']}\" is already in the Services list, so it was used."
            else:
                cur.execute("INSERT INTO service (service_name) VALUES (%s)", (name,))
                service_id = cur.lastrowid
                cur.execute("INSERT INTO audit_log (user_id, action_type, table_name, record_id, details) "
                            "VALUES (%s, 'INSERT', 'service', %s, %s)", (uid, service_id, name))
        cur.execute("UPDATE service_availment SET service_id = %s, quantity = %s, unit_price = %s, "
                    "fee_amount = %s, description = %s WHERE availment_id = %s",
                    (service_id, qty, unit, total, desc, availment_id))
        cur.execute("INSERT INTO audit_log (user_id, action_type, table_name, record_id, details) "
                    "VALUES (%s, 'UPDATE', 'service_availment', %s, %s)", (uid, availment_id, details))
        conn.commit()
    except Exception:
        conn.rollback()  # undo the new service, the update and the audit rows together
        raise
    finally:
        conn.close()
    return notice


def save_service_record(client_id, case_id, choice, new_name, services, when, desc, qty, unit, total, due, pay=None):
    """Record a service in ONE transaction: the custom service (if any), the service line, the optional
    immediate payment and their audit rows. Any failure rolls everything back, so nothing is left orphaned.
    pay is None, or a dict with method_id, receipt_no and reference_no.
    Returns (availment_id, payment_id or None, notice or None)."""
    name = None
    if choice == NEW_SERVICE:
        name = " ".join((new_name or "").split())
        if not name:
            raise ValueError("Enter the name of the new service.")
        if len(name) > 60:
            raise ValueError("The service name can have at most 60 characters.")
    uid = me()["user_id"]
    audit_sql = ("INSERT INTO audit_log (user_id, action_type, table_name, record_id, details) "
                 "VALUES (%s, %s, %s, %s, %s)")
    notice = None
    conn = db.get_conn()  # one connection and one cursor for everything; nothing is saved until commit()
    try:
        cur = conn.cursor(dictionary=True)
        if name is None:
            service_id, label = services[choice], choice
        else:
            cur.execute("SELECT service_id, service_name, is_active FROM service "
                        "WHERE LOWER(service_name) = LOWER(%s)", (name,))
            found = cur.fetchall()
            if found:  # same name (any capitalization): reuse it, never create a duplicate
                service_id, label = found[0]["service_id"], found[0]["service_name"]
                if found[0]["is_active"]:
                    notice = f"\"{label}\" is already in the Services list, so it was used."
                else:
                    cur.execute("UPDATE service SET is_active = TRUE WHERE service_id = %s", (service_id,))
                    cur.execute(audit_sql, (uid, "UPDATE", "service", service_id, "service reactivated"))
                    notice = f"\"{label}\" was in the Services list as inactive, so it was reactivated and used."
            else:
                cur.execute("INSERT INTO service (service_name) VALUES (%s)", (name,))
                service_id, label = cur.lastrowid, name
                cur.execute(audit_sql, (uid, "INSERT", "service", service_id, name))
        cur.execute("INSERT INTO service_availment (client_id, case_id, service_id, availment_date, description, "
                    "quantity, unit_price, fee_amount, due_date, created_by) "
                    "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                    (client_id, case_id, service_id, when, desc, qty, unit, total, due, uid))
        availment_id = cur.lastrowid
        cur.execute(audit_sql, (uid, "INSERT", "service_availment", availment_id, label))
        payment_id = None
        if pay:
            cur.execute("SELECT 1 FROM payment WHERE receipt_no = %s", (pay["receipt_no"],))
            if cur.fetchall():
                raise ValueError("That receipt number is already used.")
            cur.execute("INSERT INTO payment (availment_id, method_id, payment_date, amount, receipt_no, "
                        "reference_no, received_by) VALUES (%s, %s, %s, %s, %s, %s, %s)",
                        (availment_id, pay["method_id"], when, total, pay["receipt_no"], pay["reference_no"], uid))
            payment_id = cur.lastrowid
            cur.execute(audit_sql, (uid, "INSERT", "payment", payment_id, pay["receipt_no"]))
        conn.commit()
    except Exception:
        conn.rollback()  # undo the service, the service line, the payment and the audit rows together
        raise
    finally:
        conn.close()
    return availment_id, payment_id, notice


def edit_receipt_line(pid):
    """Edit the service line behind a receipt: service, Qty, Unit price (this receipt only), amount, description."""
    rows = db.query("SELECT sa.availment_id, sa.service_id, s.service_name, sa.description, sa.quantity, "
                    "sa.unit_price, sa.fee_amount FROM payment p "
                    "JOIN service_availment sa ON sa.availment_id = p.availment_id "
                    "JOIN service s ON s.service_id = sa.service_id WHERE p.payment_id = %s", (pid,))
    if not rows:
        return
    r = rows[0]
    services = {x["service_name"]: x["service_id"] for x in
                db.query("SELECT service_id, service_name FROM service WHERE is_active = TRUE ORDER BY service_name")}
    services.setdefault(r["service_name"], r["service_id"])
    with st.expander("Edit this receipt's service line (service, Qty, Unit price, amount)"):
        paid = db.query("SELECT COALESCE(SUM(amount), 0) AS paid FROM payment WHERE availment_id = %s",
                        (r["availment_id"],))[0]["paid"]
        st.caption("This changes the fee of the service line. Payments already recorded and receipt numbers "
                   "are not changed. The balance is recalculated.")
        st.caption(f"Already paid on this service line: {peso(paid)}")
        choice, new_name = service_select(f"edit{pid}", services, current=r["service_name"])
        with st.form(f"edit_line_{pid}"):
            qty = st.number_input("Qty", min_value=1, value=int(r["quantity"]), step=1)
            unit = st.number_input("Unit price (optional, this receipt only)", min_value=0.0, step=10.0,
                                   value=float(r["unit_price"]) if r["unit_price"] is not None else None,
                                   format="%.2f")
            fee_in = st.number_input("Fee / total (PHP), used only when Unit price is blank", min_value=0.0,
                                     step=50.0, value=float(r["fee_amount"]), format="%.2f")
            desc = st.text_input("Description", r["description"] or "")
            gen = st.session_state.get(f"edit_gen_{pid}", 0)  # new key after each save, so the box starts unticked
            allow_low = st.checkbox("Confirm: allow the total to be lower than the amount already paid "
                                    "(needed only if the warning appears)", key=f"edit_ok_{pid}_{gen}")
            if st.form_submit_button("Save changes"):
                new_total = line_total(qty, unit, fee_in)
                # Check the payments again at save time, in case another receipt was recorded meanwhile
                paid_now = db.query("SELECT COALESCE(SUM(amount), 0) AS paid FROM payment WHERE availment_id = %s",
                                    (r["availment_id"],))[0]["paid"]
                below = new_total < paid_now
                if below and not allow_low:
                    st.warning(f"Warning: {peso(paid_now)} has already been paid on this service line, but the new "
                               f"total is {peso(new_total)}. Saving would put the payments {peso(paid_now - new_total)} "
                               "above the total. Payments and receipt numbers will not be changed, and the balance "
                               "will show as PHP 0.00. If this is intended, tick the confirmation box and click "
                               "Save changes again.")
                else:
                    try:
                        notice = save_receipt_line(
                            choice, new_name, services, r["availment_id"], int(qty), money(unit), new_total,
                            opt(desc), "receipt line edited" + ("; total set below amount paid (confirmed)"
                                                                if below else ""))
                    except ValueError as e:
                        st.error(str(e))
                        return
                    except mysql.connector.Error as e:
                        st.error(f"Could not update. Nothing was changed: {e.msg}")
                        return
                    st.session_state[f"edit_gen_{pid}"] = gen + 1
                    st.session_state["flash"] = "Receipt updated." + (f" {notice}" if notice else "")
                    st.rerun()


def show_last_receipt():
    pid = st.session_state.get("last_receipt")
    if pid:
        st.subheader("Last receipt issued")
        render_receipt(pid)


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
                "" + NAME + " AS client, a.purpose, a.status "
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
            "SELECT " + NAME + " AS client, s.service_name AS service, "
            "v.balance, v.due_date FROM v_fee_balance v "
            "JOIN service_availment sa ON sa.availment_id = v.availment_id "
            "JOIN client c ON c.client_id = v.client_id JOIN service s ON s.service_id = sa.service_id "
            "WHERE v.is_overdue = 1 ORDER BY v.due_date"), "No overdue fees.")


def page_clients():
    st.title("Clients")
    with st.expander("Register a new client"):
        type_label = st.radio("Client type", list(TYPES), key="reg_type", horizontal=True)
        if new_client_form("reg", TYPES[type_label]):
            st.session_state["flash"] = "Client registered."
            st.rerun()
    term = st.text_input("Search by person's name or organization name")
    like = f"%{term.strip()}%"
    rows = db.query("SELECT c.client_id AS id, " + NAME + " AS name, c.client_type AS type, c.birthday, "
                    "TIMESTAMPDIFF(YEAR, c.birthday, CURDATE()) AS age, c.address, c.contact_no "
                    "FROM client c WHERE " + SEARCH + " ORDER BY name", (like, like, like))
    for r in rows:
        r["type"] = TYPE_LABEL[r["type"]]
    show(rows, "No clients found.")
    if rows:
        st.subheader("Edit a client")
        options = {f"{r['name']} (#{r['id']})": r["id"] for r in rows}
        pick = st.selectbox("Choose a client to edit", list(options), key="clients_edit_pick")
        edit_client_button(options[pick], "clients")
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
    st.subheader(full_name(c))
    st.write(" | ".join(client_details(c)))
    edit_client_button(cid, "prof")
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
                "SELECT sa.availment_date, s.service_name AS service, sa.description, sa.quantity AS qty, "
                "sa.unit_price, v.fee_amount AS total, "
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
        "(SELECT GROUP_CONCAT(" + NAME + " SEPARATOR '; ') FROM case_client cc "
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
                    "" + NAME + " AS client, a.purpose, a.status "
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
    t1, t2, t3, t4 = st.tabs(["Record a service", "Record a payment", "Record an expense", "Receipts"])

    with t1:
        cid = client_picker("svc")
        if cid:
            services = {r["service_name"]: r["service_id"] for r in
                        db.query("SELECT service_id, service_name FROM service WHERE is_active = TRUE "
                                 "ORDER BY service_name")}
            cases = {"No case": None}
            for r in db.query("SELECT l.case_id, l.case_number, l.title FROM legal_case l "
                              "JOIN case_client cc ON cc.case_id = l.case_id WHERE cc.client_id = %s", (cid,)):
                cases[f"{r['case_number']} - {r['title']}"] = r["case_id"]
            methods = {r["method_name"]: r["method_id"] for r in
                       db.query("SELECT method_id, method_name FROM payment_method")}
            # Outside the form, so the new-service box and the payment fields appear right away
            choice, new_name = service_select("svc", services)
            paid_now = st.checkbox("Paid in full today (also record the payment)", key="svc_paid_now")
            with st.form("svc", clear_on_submit=True):
                case = st.selectbox("Case (optional)", list(cases))
                when = st.date_input("Date", date.today())
                desc = st.text_input("Description (for notarial work, the type of act, e.g. Affidavit)")
                q1, q2, q3 = st.columns(3)
                qty = q1.number_input("Qty", min_value=1, value=1, step=1)
                unit = q2.number_input("Unit price (optional, this receipt only)", min_value=0.0, step=10.0,
                                       value=None, format="%.2f")
                fee_in = q3.number_input("Fee / total (PHP)", min_value=0.0, step=50.0, format="%.2f")
                st.caption("Line total = Qty x Unit price. If Unit price is blank, the Fee / total is used as "
                           "entered. A unit price is saved only on this receipt, never on the service.")
                if paid_now:
                    st.write("**Payment details** (the full total is recorded as paid on the date above)")
                    p1, p2 = st.columns(2)
                    method = p1.selectbox("Method", list(methods))
                    receipt = p2.text_input("Receipt number")
                    ref = st.text_input("E-wallet reference number (optional)")
                else:
                    has_due = st.checkbox("Set a due date for the balance")
                    due = st.date_input("Due date", date.today())
                if st.form_submit_button("Save service"):
                    fee = line_total(qty, unit, fee_in)
                    if paid_now and (fee <= 0 or not receipt.strip()):
                        st.error("To record it as paid, the total must be above 0 and a receipt number is needed.")
                    elif paid_now and db.query("SELECT 1 FROM payment WHERE receipt_no = %s", (receipt.strip(),)):
                        st.error("That receipt number is already used.")
                    elif not paid_now and has_due and due < when:
                        st.error("The due date cannot be earlier than the service date.")
                    else:
                        pay = ({"method_id": methods[method], "receipt_no": receipt.strip(),
                                "reference_no": ref.strip() or None} if paid_now else None)
                        try:
                            _, pid, notice = save_service_record(
                                cid, cases[case], choice, new_name, services, when, desc or None, int(qty),
                                money(unit), fee, None if paid_now else (due if has_due else None), pay)
                        except ValueError as e:
                            st.error(str(e))
                        except mysql.connector.Error as e:
                            st.error(f"Could not save. Nothing was changed: {e.msg}")
                        else:
                            st.success("Saved.")
                            if notice:
                                st.info(notice)
                            if pid:
                                st.session_state["last_receipt"] = pid
        show_last_receipt()

    with t2:
        cid = client_picker("pay", allow_new=False)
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
                            pid = save("INSERT INTO payment (availment_id, method_id, payment_date, amount, "
                                       "receipt_no, reference_no, received_by) "
                                       "VALUES (%s, %s, %s, %s, %s, %s, %s)",
                                       (fees[fee], methods[method], paid_on, round(amount, 2), receipt.strip(),
                                        ref.strip() or None, me()["user_id"]), "payment", receipt.strip())
                            if pid:
                                st.session_state["last_receipt"] = pid
        show_last_receipt()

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

    with t4:
        term = st.text_input("Search by receipt number or client name", key="rcpt_search")
        like = f"%{term.strip()}%"
        found = db.query("SELECT p.payment_id, p.receipt_no, p.payment_date, p.amount, " + NAME + " AS client "
                         "FROM payment p JOIN service_availment sa ON sa.availment_id = p.availment_id "
                         "JOIN client c ON c.client_id = sa.client_id "
                         "WHERE p.receipt_no LIKE %s OR " + SEARCH + " "
                         "ORDER BY p.payment_date DESC, p.payment_id DESC LIMIT 50", (like, like, like, like))
        if not found:
            st.info("No receipts found.")
        else:
            options = {f"{r['receipt_no']} - {r['client']} - {peso(r['amount'])} ({r['payment_date']})": r["payment_id"]
                       for r in found}
            chosen = options[st.selectbox("Choose a receipt", list(options), key="rcpt_pick")]
            render_receipt(chosen)
            edit_receipt_line(chosen)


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
        "(SELECT COALESCE(SUM(x.quantity), 0) FROM service_availment x WHERE x.service_id = s.service_id) "
        "AS total_quantity, COALESCE(SUM(p.amount), 0) AS revenue_collected FROM service s "
        "LEFT JOIN service_availment sa ON sa.service_id = s.service_id "
        "LEFT JOIN payment p ON p.availment_id = sa.availment_id "
        "GROUP BY s.service_id, s.service_name ORDER BY total_quantity DESC, times_availed DESC"), "services.csv")
    report("Monthly summary", summary_by("%Y-%m"), "monthly_summary.csv")
    report("Yearly summary", summary_by("%Y"), "yearly_summary.csv")
    report("Outstanding balances", db.query(
        "SELECT " + NAME + " AS client, s.service_name AS service, v.fee_amount, "
        "v.total_paid, v.balance, v.due_date, IF(v.is_overdue, 'OVERDUE', '') AS flag FROM v_fee_balance v "
        "JOIN service_availment sa ON sa.availment_id = v.availment_id "
        "JOIN client c ON c.client_id = v.client_id JOIN service s ON s.service_id = sa.service_id "
        "WHERE v.balance > 0 ORDER BY v.due_date IS NULL, v.due_date"), "balances.csv")
    st.subheader("Notarial report")
    c1, c2 = st.columns(2)
    year = c1.number_input("Year", 2020, 2100, date.today().year)
    month = c2.number_input("Month", 1, 12, date.today().month)
    rows = db.query(
        "SELECT sa.availment_date AS date, " + NAME + " AS client, "
        "sa.description AS type_of_act, sa.quantity AS qty, sa.fee_amount AS total FROM service_availment sa "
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
    if "flash" in st.session_state:
        st.success(st.session_state.pop("flash"))
    PAGES[choice]()


main()
