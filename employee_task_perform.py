# intent_handler.py
import sqlite3
from db_creation import DB_PATH
from langchain_groq import ChatGroq
from langchain.prompts import ChatPromptTemplate
from dotenv import load_dotenv
from datetime import datetime, timedelta
load_dotenv()

llm = ChatGroq(model="llama-3.3-70b-versatile",temperature=0)

def apply_leave(emp_id, start_date, end_date):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    new_start = datetime.fromisoformat(start_date)
    new_end = datetime.fromisoformat(end_date)

    # 1) Check leave balance
    cursor.execute("SELECT leave_balance FROM employees WHERE id=?", (emp_id,))
    row = cursor.fetchone()
    if not row or row[0] <= 0:
        conn.close()
        return "❌ Cannot apply leave: No leave balance left."

    # 2) Check overlapping applications (leave or wfh)
    cursor.execute('''
        SELECT type, start_date, end_date FROM applications
        WHERE emp_id=? AND status IN ('Pending', 'Approved')
    ''', (emp_id,))
    existing_apps = cursor.fetchall()

    for app in existing_apps:
        old_start = datetime.fromisoformat(app[1])
        old_end = datetime.fromisoformat(app[2])
        if new_start <= old_end and new_end >= old_start:
            conn.close()
            return f"❌ Cannot apply Leave: Overlaps with existing {app[0]} ({app[1]} to {app[2]})."

    # 3) Insert leave application
    cursor.execute('''INSERT INTO applications (emp_id, type, start_date, end_date, status)
                      VALUES (?, 'leave', ?, ?, 'Pending')''',
                   (emp_id, start_date, end_date))

    # 4) Reduce leave balance (1 day per date)
    days = (new_end - new_start).days + 1
    cursor.execute("UPDATE employees SET leave_balance = leave_balance - ? WHERE id=?", (days, emp_id))

    conn.commit()
    conn.close()
    return f"✅ Leave applied from {start_date} to {end_date}. Pending approval."


def apply_wfh(emp_id, start_date, end_date):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    new_start = datetime.fromisoformat(start_date)
    new_end = datetime.fromisoformat(end_date)

    # 1) Check WFH balance
    cursor.execute("SELECT wfh_balance FROM employees WHERE id=?", (emp_id,))
    row = cursor.fetchone()
    if not row or row[0] <= 0:
        conn.close()
        return "❌ Cannot apply WFH: No WFH balance left."

    # 2) Check overlapping applications (leave or wfh)
    cursor.execute('''
        SELECT type, start_date, end_date FROM applications
        WHERE emp_id=? AND status IN ('Pending', 'Approved')
    ''', (emp_id,))
    existing_apps = cursor.fetchall()

    for app in existing_apps:
        old_start = datetime.fromisoformat(app[1])
        old_end = datetime.fromisoformat(app[2])
        if new_start <= old_end and new_end >= old_start:
            conn.close()
            return f"❌ Cannot apply WFH: Overlaps with existing {app[0]} ({app[1]} to {app[2]})."

    # 3) Insert WFH application
    cursor.execute('''INSERT INTO applications (emp_id, type, start_date, end_date, status)
                      VALUES (?, 'wfh', ?, ?, 'Pending')''',
                   (emp_id, start_date, end_date))

    # 4) Reduce WFH balance (1 day per date)
    days = (new_end - new_start).days + 1
    cursor.execute("UPDATE employees SET wfh_balance = wfh_balance - ? WHERE id=?", (days, emp_id))

    conn.commit()
    conn.close()
    return f"✅ WFH applied from {start_date} to {end_date}. Pending approval."


def show_wfh_balance(emp_id):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT wfh_balance FROM employees WHERE id = ?", (emp_id,))
    result = cursor.fetchone()
    conn.close()
    if result:
        return f"🏠 Your remaining WFH balance is {result[0]} days."
    else:
        return "❌ Employee not found."


def show_leave_balance(emp_id):
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT leave_balance FROM employees WHERE id = ?", (emp_id,))
    result = cursor.fetchone()
    conn.close()
    if result:
        return f"✅ Your remaining leave balance is {result[0]} days."
    else:
        return "❌ Employee not found."


def show_employee_details(user_id: str):
    """Fetch and return details of the logged-in employee."""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    cursor.execute('''
        SELECT id, name, email, designation, manager_name, salary, leave_balance, wfh_balance
        FROM employees
        WHERE id = ?
    ''', (user_id,))
    row = cursor.fetchone()
    conn.close()

    if row:
        return {
            "Employee ID": row[0],
            "Name": row[1],
            "Email": row[2],
            "Designation": row[3],
            "Manager": row[4],
            "Salary": row[5],
            "Leave Balance": row[6],
            "WFH Balance": row[7]
        }
    else:
        return {"error": "Employee not found"}
    

def show_applied_leaves(emp_id):
    """Fetch all applied leave records for an employee"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute(
        "SELECT start_date, end_date, status FROM applications WHERE emp_id=? AND type='leave' ORDER BY app_id DESC",
        (emp_id,)
    )
    rows = cursor.fetchall()
    conn.close()

    if not rows:
        return "ℹ️ No leave applications found."
    result = "📅 Your Leave Applications:\n"
    for start, end, status in rows:
        result += f"- {start} → {end} | Status: {status}\n"
    return result


def show_applied_wfh(emp_id):
    """Fetch all applied WFH records for an employee"""
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute(
        "SELECT start_date, end_date, status FROM applications WHERE emp_id=? AND type='wfh' ORDER BY app_id DESC",
        (emp_id,)
    )
    rows = cursor.fetchall()
    conn.close()

    if not rows:
        return "ℹ️ No WFH applications found."
    result = "💻 Your WFH Applications:\n"
    for start, end, status in rows:
        result += f"- {start} → {end} | Status: {status}\n"
    return result

