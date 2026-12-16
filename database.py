import sqlite3
from datetime import datetime
from pathlib import Path

DB_PATH = Path(__file__).parent / "hospital.db"


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db():
    conn = get_connection()
    cur = conn.cursor()

    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS departments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL,
            token_prefix TEXT NOT NULL,
            floor TEXT NOT NULL,
            wing TEXT NOT NULL,
            room_range TEXT NOT NULL,
            directions TEXT NOT NULL,
            consultation_fee INTEGER NOT NULL,
            open_hours TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS doctors (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            department_id INTEGER NOT NULL,
            qualification TEXT NOT NULL,
            room_no TEXT NOT NULL,
            FOREIGN KEY (department_id) REFERENCES departments(id)
        );

        CREATE TABLE IF NOT EXISTS slots (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            doctor_id INTEGER NOT NULL,
            slot_time TEXT NOT NULL,
            is_booked INTEGER NOT NULL DEFAULT 0,
            FOREIGN KEY (doctor_id) REFERENCES doctors(id)
        );

        CREATE TABLE IF NOT EXISTS patients (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            patient_code TEXT UNIQUE NOT NULL,
            full_name TEXT NOT NULL,
            age INTEGER NOT NULL,
            gender TEXT NOT NULL,
            phone TEXT UNIQUE NOT NULL,
            blood_group TEXT NOT NULL,
            emergency_contact TEXT NOT NULL,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS appointments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            token_number TEXT UNIQUE NOT NULL,
            patient_id INTEGER NOT NULL,
            doctor_id INTEGER NOT NULL,
            department_id INTEGER NOT NULL,
            slot_id INTEGER UNIQUE NOT NULL,
            slot_time TEXT NOT NULL,
            symptoms TEXT,
            status TEXT NOT NULL DEFAULT 'Confirmed',
            booked_at TEXT NOT NULL,
            FOREIGN KEY (patient_id) REFERENCES patients(id),
            FOREIGN KEY (doctor_id) REFERENCES doctors(id),
            FOREIGN KEY (department_id) REFERENCES departments(id),
            FOREIGN KEY (slot_id) REFERENCES slots(id)
        );

        CREATE TABLE IF NOT EXISTS feedback (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_query TEXT NOT NULL,
            predicted_intent TEXT NOT NULL,
            corrected_intent TEXT NOT NULL,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS interaction_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_query TEXT NOT NULL,
            predicted_intent TEXT NOT NULL,
            confidence REAL NOT NULL,
            response_time_ms REAL NOT NULL,
            created_at TEXT NOT NULL
        );
        """
    )

    # Seed initial hospital data only once
    cur.execute("SELECT COUNT(*) AS count FROM departments")
    if cur.fetchone()["count"] == 0:
        departments_seed = [
            (
                "General Medicine",
                "GEN",
                "Ground Floor",
                "East Wing",
                "Rooms G-101 to G-106",
                "Walk straight past the main lobby desk, take the first right into East Wing; OPD counters are on your left.",
                400,
                "08:00 AM - 08:00 PM",
            ),
            (
                "Cardiology",
                "CAR",
                "2nd Floor",
                "North Wing",
                "Rooms 201 to 208",
                "Take Central Elevator A to the 2nd Floor, exit left, and follow the red floor markers to the Heart Care Desk.",
                800,
                "09:00 AM - 05:00 PM",
            ),
            (
                "Orthopedics",
                "ORT",
                "1st Floor",
                "West Wing",
                "Rooms 110 to 116",
                "Take the ramp or Elevator B to the 1st Floor, turn right into West Wing; X-Ray and Cast Room are adjacent.",
                600,
                "09:00 AM - 06:00 PM",
            ),
            (
                "Pediatrics",
                "PED",
                "1st Floor",
                "East Wing",
                "Rooms 101 to 107",
                "Take Elevator A to the 1st Floor and turn left toward the bright blue Children's Care corridor.",
                500,
                "08:30 AM - 07:00 PM",
            ),
            (
                "Dermatology",
                "DER",
                "3rd Floor",
                "East Wing",
                "Rooms 301 to 305",
                "Take Elevator A to the 3rd Floor, exit right, and walk 20 meters down East Wing.",
                550,
                "10:00 AM - 05:00 PM",
            ),
            (
                "ENT",
                "ENT",
                "2nd Floor",
                "South Wing",
                "Rooms 212 to 216",
                "Take Elevator B to the 2nd Floor and walk straight into South Wing past the Audiology Lab.",
                500,
                "09:30 AM - 05:30 PM",
            ),
            (
                "Neurology",
                "NEU",
                "3rd Floor",
                "North Wing",
                "Rooms 310 to 315",
                "Take Central Elevator A to the 3rd Floor, exit left, and follow signs for Neuro & Diagnostics.",
                850,
                "09:30 AM - 04:30 PM",
            ),
            (
                "Emergency & Trauma",
                "EMR",
                "Ground Floor",
                "South Entrance",
                "Trauma Bay E-01 to E-06",
                "Immediate access: turn sharp left from the main reception desk through the red double doors. Open 24/7.",
                0,
                "Open 24/7",
            ),
        ]

        cur.executemany(
            """
            INSERT INTO departments
            (name, token_prefix, floor, wing, room_range, directions, consultation_fee, open_hours)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            departments_seed,
        )

        cur.execute("SELECT id, name FROM departments")
        dept_map = {row["name"]: row["id"] for row in cur.fetchall()}

        doctors_seed = [
            ("Dr. Ananya Rao", dept_map["General Medicine"], "MBBS, MD (Internal Medicine)", "G-102"),
            ("Dr. Rohan Kulkarni", dept_map["General Medicine"], "MBBS, MD (General Medicine)", "G-104"),
            ("Dr. Vikramaditya Nair", dept_map["Cardiology"], "MD, DM (Cardiology)", "203"),
            ("Dr. Meera Subramanian", dept_map["Cardiology"], "MD, FACC", "205"),
            ("Dr. Karthik Hegde", dept_map["Orthopedics"], "MBBS, MS (Ortho)", "112"),
            ("Dr. Priya Deshmukh", dept_map["Pediatrics"], "MBBS, MD (Pediatrics)", "103"),
            ("Dr. Sneha Iyer", dept_map["Dermatology"], "MBBS, MD (Dermatology)", "302"),
            ("Dr. Arjun Menon", dept_map["ENT"], "MBBS, MS (ENT)", "214"),
            ("Dr. Siddharth Verma", dept_map["Neurology"], "MD, DM (Neurology)", "311"),
            ("Dr. Kavitha Shetty", dept_map["Emergency & Trauma"], "MBBS, MD (Emergency Medicine)", "Trauma Bay E-01"),
        ]

        cur.executemany(
            """
            INSERT INTO doctors (name, department_id, qualification, room_no)
            VALUES (?, ?, ?, ?)
            """,
            doctors_seed,
        )

        cur.execute("SELECT id, department_id FROM doctors")
        doctors = cur.fetchall()

        standard_slots = [
            "09:30 AM",
            "10:00 AM",
            "10:30 AM",
            "11:00 AM",
            "11:30 AM",
            "02:00 PM",
            "02:30 PM",
            "03:00 PM",
            "04:00 PM",
        ]
        emergency_slots = [
            "Immediate - Bay 1",
            "Immediate - Bay 2",
            "Immediate - Bay 3",
            "Immediate - Bay 4",
        ]

        slot_rows = []
        for doc in doctors:
            times = (
                emergency_slots
                if doc["department_id"] == dept_map["Emergency & Trauma"]
                else standard_slots
            )
            for t in times:
                slot_rows.append((doc["id"], t, 0))

        cur.executemany(
            "INSERT INTO slots (doctor_id, slot_time, is_booked) VALUES (?, ?, ?)",
            slot_rows,
        )

    conn.commit()
    conn.close()


def get_all_departments():
    conn = get_connection()
    rows = conn.execute("SELECT * FROM departments ORDER BY id").fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_department_by_name(name):
    conn = get_connection()
    row = conn.execute(
        "SELECT * FROM departments WHERE LOWER(name) LIKE LOWER(?)",
        (f"%{name}%",),
    ).fetchone()
    conn.close()
    return dict(row) if row else None


def get_doctors(department_id=None):
    conn = get_connection()
    if department_id:
        rows = conn.execute(
            """
            SELECT d.*, dep.name AS department_name, dep.floor, dep.wing, dep.consultation_fee
            FROM doctors d
            JOIN departments dep ON d.department_id = dep.id
            WHERE d.department_id = ?
            ORDER BY d.id
            """,
            (department_id,),
        ).fetchall()
    else:
        rows = conn.execute(
            """
            SELECT d.*, dep.name AS department_name, dep.floor, dep.wing, dep.consultation_fee
            FROM doctors d
            JOIN departments dep ON d.department_id = dep.id
            ORDER BY dep.id, d.id
            """
        ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_available_slots(doctor_id=None, department_id=None):
    conn = get_connection()
    query = """
        SELECT s.id AS slot_id, s.slot_time, s.is_booked,
               d.id AS doctor_id, d.name AS doctor_name, d.room_no, d.qualification,
               dep.id AS department_id, dep.name AS department_name,
               dep.floor, dep.wing, dep.directions, dep.consultation_fee
        FROM slots s
        JOIN doctors d ON s.doctor_id = d.id
        JOIN departments dep ON d.department_id = dep.id
        WHERE s.is_booked = 0
    """
    params = []
    if doctor_id:
        query += " AND d.id = ?"
        params.append(doctor_id)
    if department_id:
        query += " AND dep.id = ?"
        params.append(department_id)
    query += " ORDER BY s.id"

    rows = conn.execute(query, params).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def register_patient(full_name, age, gender, phone, blood_group, emergency_contact):
    conn = get_connection()
    cur = conn.cursor()

    existing = cur.execute(
        "SELECT * FROM patients WHERE phone = ?", (phone,)
    ).fetchone()
    if existing:
        conn.close()
        return dict(existing), True  # already registered

    next_num = cur.execute(
        "SELECT COALESCE(MAX(id), 0) + 1001 AS next_num FROM patients"
    ).fetchone()["next_num"]
    patient_code = f"PAT-{next_num}"
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    cur.execute(
        """
        INSERT INTO patients
        (patient_code, full_name, age, gender, phone, blood_group, emergency_contact, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (patient_code, full_name, age, gender, phone, blood_group, emergency_contact, now),
    )
    conn.commit()
    new_patient = dict(
        cur.execute("SELECT * FROM patients WHERE id = ?", (cur.lastrowid,)).fetchone()
    )
    conn.close()
    return new_patient, False


def find_patient(identifier):
    conn = get_connection()
    row = conn.execute(
        """
        SELECT * FROM patients
        WHERE LOWER(patient_code) = LOWER(?) OR phone = ?
        """,
        (identifier.strip(), identifier.strip()),
    ).fetchone()
    conn.close()
    return dict(row) if row else None


def get_recent_patients(limit=25):
    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM patients ORDER BY id DESC LIMIT ?", (limit,)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def book_appointment(patient_id, slot_id, symptoms=""):
    conn = get_connection()
    cur = conn.cursor()

    # Atomic check-and-lock for conflict-free booking
    cur.execute(
        "UPDATE slots SET is_booked = 1 WHERE id = ? AND is_booked = 0",
        (slot_id,),
    )
    if cur.rowcount == 0:
        conn.rollback()
        conn.close()
        return None, "Slot is already booked or invalid. Please pick another slot."

    slot_info = cur.execute(
        """
        SELECT s.id AS slot_id, s.slot_time,
               d.id AS doctor_id, d.name AS doctor_name, d.room_no,
               dep.id AS department_id, dep.name AS department_name,
               dep.token_prefix, dep.floor, dep.wing, dep.directions, dep.consultation_fee
        FROM slots s
        JOIN doctors d ON s.doctor_id = d.id
        JOIN departments dep ON d.department_id = dep.id
        WHERE s.id = ?
        """,
        (slot_id,),
    ).fetchone()

    dept_count = cur.execute(
        "SELECT COUNT(*) AS count FROM appointments WHERE department_id = ?",
        (slot_info["department_id"],),
    ).fetchone()["count"]
    token_number = f"{slot_info['token_prefix']}-{dept_count + 1:03d}"
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    cur.execute(
        """
        INSERT INTO appointments
        (token_number, patient_id, doctor_id, department_id, slot_id, slot_time, symptoms, status, booked_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, 'Confirmed', ?)
        """,
        (
            token_number,
            patient_id,
            slot_info["doctor_id"],
            slot_info["department_id"],
            slot_id,
            slot_info["slot_time"],
            symptoms,
            now,
        ),
    )
    conn.commit()

    receipt = get_appointment_by_token(token_number, conn=conn)
    conn.close()
    return receipt, None


def get_appointment_by_token(token_number, conn=None):
    own_conn = conn is None
    if own_conn:
        conn = get_connection()
    row = conn.execute(
        """
        SELECT a.id, a.token_number, a.slot_time, a.symptoms, a.status, a.booked_at,
               p.patient_code, p.full_name AS patient_name, p.age, p.gender, p.phone, p.blood_group,
               d.name AS doctor_name, d.qualification, d.room_no,
               dep.name AS department_name, dep.floor, dep.wing, dep.directions, dep.consultation_fee
        FROM appointments a
        JOIN patients p ON a.patient_id = p.id
        JOIN doctors d ON a.doctor_id = d.id
        JOIN departments dep ON a.department_id = dep.id
        WHERE UPPER(a.token_number) = UPPER(?)
        """,
        (token_number.strip(),),
    ).fetchone()
    if own_conn:
        conn.close()
    return dict(row) if row else None


def get_recent_appointments(limit=25):
    conn = get_connection()
    rows = conn.execute(
        """
        SELECT a.id, a.token_number, a.slot_time, a.symptoms, a.status, a.booked_at,
               p.patient_code, p.full_name AS patient_name, p.phone,
               d.name AS doctor_name, d.room_no,
               dep.name AS department_name, dep.floor, dep.wing
        FROM appointments a
        JOIN patients p ON a.patient_id = p.id
        JOIN doctors d ON a.doctor_id = d.id
        JOIN departments dep ON a.department_id = dep.id
        ORDER BY a.id DESC
        LIMIT ?
        """,
        (limit,),
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_queue_summary():
    conn = get_connection()
    rows = conn.execute(
        """
        SELECT dep.id, dep.name AS department_name, dep.floor, dep.wing, dep.token_prefix,
               COUNT(DISTINCT a.id) AS active_tokens,
               SUM(CASE WHEN s.is_booked = 0 THEN 1 ELSE 0 END) AS open_slots
        FROM departments dep
        LEFT JOIN doctors d ON d.department_id = dep.id
        LEFT JOIN slots s ON s.doctor_id = d.id
        LEFT JOIN appointments a ON a.department_id = dep.id AND a.status = 'Confirmed'
        GROUP BY dep.id
        ORDER BY dep.id
        """
    ).fetchall()
    conn.close()

    summary = []
    for r in rows:
        item = dict(r)
        # Estimate ~6 mins wait per active token (0 for Emergency triage)
        item["est_wait_mins"] = (
            0 if item["department_name"] == "Emergency & Trauma" else item["active_tokens"] * 6
        )
        summary.append(item)
    return summary


def save_feedback(user_query, predicted_intent, corrected_intent):
    conn = get_connection()
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn.execute(
        """
        INSERT INTO feedback (user_query, predicted_intent, corrected_intent, created_at)
        VALUES (?, ?, ?, ?)
        """,
        (user_query, predicted_intent, corrected_intent, now),
    )
    conn.commit()
    conn.close()


def get_all_feedback():
    conn = get_connection()
    rows = conn.execute("SELECT * FROM feedback ORDER BY id DESC").fetchall()
    conn.close()
    return [dict(r) for r in rows]


def log_interaction(user_query, predicted_intent, confidence, response_time_ms):
    conn = get_connection()
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    conn.execute(
        """
        INSERT INTO interaction_logs
        (user_query, predicted_intent, confidence, response_time_ms, created_at)
        VALUES (?, ?, ?, ?, ?)
        """,
        (user_query, predicted_intent, confidence, response_time_ms, now),
    )
    conn.commit()
    conn.close()


def get_performance_metrics():
    conn = get_connection()
    total_patients = conn.execute("SELECT COUNT(*) FROM patients").fetchone()[0]
    total_bookings = conn.execute("SELECT COUNT(*) FROM appointments").fetchone()[0]
    open_slots = conn.execute("SELECT COUNT(*) FROM slots WHERE is_booked = 0").fetchone()[0]
    total_slots = conn.execute("SELECT COUNT(*) FROM slots").fetchone()[0]
    total_queries = conn.execute("SELECT COUNT(*) FROM interaction_logs").fetchone()[0]
    avg_response_ms = conn.execute(
        "SELECT COALESCE(AVG(response_time_ms), 0) FROM interaction_logs"
    ).fetchone()[0]
    feedback_count = conn.execute("SELECT COUNT(*) FROM feedback").fetchone()[0]
    conn.close()

    return {
        "total_patients": total_patients,
        "total_bookings": total_bookings,
        "open_slots": open_slots,
        "total_slots": total_slots,
        "total_queries": total_queries,
        "avg_response_ms": round(avg_response_ms, 2),
        "feedback_corrections": feedback_count,
    }


if __name__ == "__main__":
    init_db()
    print("Database initialized successfully!")
    print(f"Departments seeded: {len(get_all_departments())}")
    print(f"Doctors seeded: {len(get_doctors())}")
    print(f"Open slots available: {len(get_available_slots())}")