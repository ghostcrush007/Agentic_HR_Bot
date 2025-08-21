# init_db.py
import sqlite3

DB_PATH = "employee_data.db"

def init_db():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    # Employees table
    cursor.execute('''CREATE TABLE IF NOT EXISTS employees (
        id TEXT PRIMARY KEY,
        password TEXT NOT NULL,
        name TEXT,
        email TEXT,
        designation TEXT,
        manager_name TEXT,
        salary REAL,
        leave_balance INTEGER,
        wfh_balance INTEGER
    )''')

    # Unified applications table
    cursor.execute('''CREATE TABLE IF NOT EXISTS applications (
        app_id INTEGER PRIMARY KEY AUTOINCREMENT,
        emp_id TEXT,
        type TEXT CHECK(type IN ('leave','wfh')),
        start_date TEXT,
        end_date TEXT,
        status TEXT,
        FOREIGN KEY(emp_id) REFERENCES employees(id)
    )''')

    # Insert some dummy employees (only if empty)
    cursor.execute("SELECT COUNT(*) FROM employees")
    if cursor.fetchone()[0] == 0:
        employees = [
            ("E001", "pass123", "Bibek Kumar Jena", "bibek@company.com", "Data Analyst", "John Doe", 50000, 120, 80),
            ("E002", "pass123", "Alice Smith", "alice@company.com", "ML Engineer", "John Doe", 60000, 100, 50),
            ("E003", "pass123", "Bob Johnson", "bob@company.com", "HR Manager", "Mary Lee", 70000, 150, 100),
        ]
        cursor.executemany('''INSERT INTO employees VALUES (?,?,?,?,?,?,?,?,?)''', employees)

    conn.commit()
    conn.close()
    print("✅ Database initialized with unified applications table.")

if __name__ == "__main__":
    init_db()
