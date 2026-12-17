import sqlite3
from datetime import datetime
from pathlib import Path

DB_PATH = Path(__file__).parent / "hospital.db"


def get_connection(db_path=None):
    target = Path(db_path) if db_path else DB_PATH
    conn = sqlite3.connect(target, timeout=10.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA journal_mode = WAL;")
    return conn


def mask_name(full_name):
    parts = [p for p in str(full_name or "").split() if p]
    if not parts:
        return "Protected"
    return " ".join(p[0] + "*" * max(len(p) - 1, 2) for p in parts)


def mask_phone(phone):
    digits = "".join(ch for ch in str(phone or "") if ch.isdigit())
    if len(digits) < 4:
        return "••••••••••"
    return "•" * (len(digits) - 4) + digits[-4:]


def init_db(db_path=None):
    conn = get_connection(db_path)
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
            slot_id INTEGER NOT NULL,
            slot_time TEXT NOT NULL,
            symptoms TEXT,
            status TEXT NOT NULL DEFAULT 'Confirmed',
            booked_at TEXT NOT NULL,
            FOREIGN KEY (patient_id) REFERENCES patients(id),
            FOREIGN KEY (doctor_id) REFERENCES doctors(id),
            FOREIGN KEY (department_id) REFERENCES departments(id),
            FOREIGN KEY (slot_id) REFERENCES slots(id)
        );

        CREATE UNIQUE INDEX IF NOT EXISTS idx_active_slot_booking
        ON appointments(slot_id)
        WHERE status = 'Confirmed';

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

    table_sql_row = cur.execute(
        "SELECT sql FROM sqlite_master WHERE type='table' AND name='appointments'"
    ).fetchone()
    if table_sql_row and "slot_id INTEGER UNIQUE NOT NULL" in table_sql_row["sql"]:
        cur.executescript(
            """
            PRAGMA foreign_keys = OFF;
            CREATE TABLE appointments_new (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                token_number TEXT UNIQUE NOT NULL,
                patient_id INTEGER NOT NULL,
                doctor_id INTEGER NOT NULL,
                department_id INTEGER NOT NULL,
                slot_id INTEGER NOT NULL,
                slot_time TEXT NOT NULL,
                symptoms TEXT,
                status TEXT NOT NULL DEFAULT 'Confirmed',
                booked_at TEXT NOT NULL,
                FOREIGN KEY (patient_id) REFERENCES patients(id),
                FOREIGN KEY (doctor_id) REFERENCES doctors(id),
                FOREIGN KEY (department_id) REFERENCES departments(id),
                FOREIGN KEY (slot_id) REFERENCES slots(id)
            );
            INSERT INTO appointments_new SELECT * FROM appointments;
            DROP TABLE appointments;
            ALTER TABLE appointments_new RENAME TO appointments;
            CREATE UNIQUE INDEX IF NOT EXISTS idx_active_slot_booking
            ON appointments(slot_id)
            WHERE status = 'Confirmed';
            PRAGMA foreign_keys = ON;
            """
        )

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
            "09:30 AM", "10:00 AM", "10:30 AM", "11:00 AM", "11:30 AM",
            "02:00 PM", "02:30 PM", "03:00 PM", "04:00 PM",
        ]
        emergency_slots = [
            "Immediate - Bay 1", "Immediate - Bay 2",
            "Immediate - Bay 3", "Immediate - Bay 4",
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
    if not name:
        return None
    conn = get_connection()
    cleaned = str(name).strip()
    row = conn.execute(
        "SELECT * FROM departments WHERE LOWER(name) = LOWER(?)",
        (cleaned,),
    ).fetchone()
    if not row:
        row = conn.execute(
            "SELECT * FROM departments WHERE LOWER(name) LIKE LOWER(?)",
            (f"%{cleaned}%",),
        ).fetchone()
    conn.close()
    return dict(row) if row else None


def get_doctors(department_id=None):
    conn = get_connection()
    if department_id is not None:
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
    if doctor_id is not None:
        query += " AND d.id = ?"
        params.append(doctor_id)
    if department_id is not None:
        query += " AND dep.id = ?"
        params.append(department_id)
    query += " ORDER BY dep.id, d.id, s.id"

    rows = conn.execute(query, params).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def register_patient(full_name, age, gender, phone, blood_group, emergency_contact):
    conn = get_connection()
    try:
        conn.execute("BEGIN IMMEDIATE")
        cur = conn.cursor()

        existing = cur.execute(
            "SELECT * FROM patients WHERE phone = ?", (phone,)
        ).fetchone()
        if existing:
            conn.rollback()
            return dict(existing), True

        seq_row = cur.execute(
            "SELECT seq FROM sqlite_sequence WHERE name = 'patients'"
        ).fetchone()
        max_id = seq_row["seq"] if seq_row else (
            cur.execute("SELECT COALESCE(MAX(id), 0) FROM patients").fetchone()[0]
        )
        patient_code = f"PAT-{max_id + 1001}"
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
        return new_patient, False
    finally:
        conn.close()


def find_patient(identifier):
    if not identifier:
        return None
    conn = get_connection()
    cleaned = str(identifier).strip()
    digits = "".join(ch for ch in cleaned if ch.isdigit())
    row = conn.execute(
        """
        SELECT * FROM patients
        WHERE LOWER(patient_code) = LOWER(?) OR phone = ? OR (LENGTH(?) = 10 AND phone = ?)
        """,
        (cleaned, cleaned, digits, digits),
    ).fetchone()
    conn.close()
    return dict(row) if row else None


def delete_patient(patient_code, verify_phone=None):
    conn = get_connection()
    try:
        conn.execute("BEGIN IMMEDIATE")
        cur = conn.cursor()
        patient = cur.execute(
            "SELECT * FROM patients WHERE LOWER(patient_code) = LOWER(?)",
            (str(patient_code or "").strip(),),
        ).fetchone()

        if not patient:
            conn.rollback()
            if verify_phone is not None:
                return False, "Verification failed: Patient ID and registered mobile number do not match."
            return False, f"Patient '{patient_code}' not found."

        if verify_phone is not None:
            cleaned_phone = "".join(ch for ch in str(verify_phone) if ch.isdigit())
            if patient["phone"] != cleaned_phone:
                conn.rollback()
                return False, "Verification failed: Patient ID and registered mobile number do not match."

        active_slots = cur.execute(
            "SELECT slot_id FROM appointments WHERE patient_id = ? AND status = 'Confirmed'",
            (patient["id"],),
        ).fetchall()
        released_count = 0
        for row in active_slots:
            cur.execute("UPDATE slots SET is_booked = 0 WHERE id = ?", (row["slot_id"],))
            released_count += cur.rowcount

        cur.execute("DELETE FROM appointments WHERE patient_id = ?", (patient["id"],))
        cur.execute("DELETE FROM patients WHERE id = ?", (patient["id"],))
        conn.commit()

        slot_note = (
            f" and released {released_count} booked slot(s)" if released_count else ""
        )
        return True, f"Permanently erased patient record {patient['patient_code']}{slot_note}."
    finally:
        conn.close()


def get_recent_patients(limit=50):
    conn = get_connection()
    rows = conn.execute(
        "SELECT * FROM patients ORDER BY id DESC LIMIT ?", (limit,)
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def book_appointment(patient_id, slot_id, symptoms=""):
    conn = get_connection()
    try:
        conn.execute("BEGIN IMMEDIATE")
        cur = conn.cursor()

        if not cur.execute("SELECT id FROM patients WHERE id = ?", (patient_id,)).fetchone():
            conn.rollback()
            return None, "Patient record no longer exists. Please register again."

        cur.execute(
            "UPDATE slots SET is_booked = 1 WHERE id = ? AND is_booked = 0",
            (slot_id,),
        )
        if cur.rowcount == 0:
            conn.rollback()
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

        # Prevent same patient holding two confirmed appointments at the exact same clock time
        if not str(slot_info["slot_time"]).startswith("Immediate"):
            overlap = cur.execute(
                """
                SELECT token_number, slot_time FROM appointments
                WHERE patient_id = ? AND slot_time = ? AND status = 'Confirmed'
                """,
                (patient_id, slot_info["slot_time"]),
            ).fetchone()
            if overlap:
                conn.rollback()
                return None, (
                    f"You already have a confirmed booking at {overlap['slot_time']} "
                    f"({overlap['token_number']}). Please pick a different time slot."
                )

        existing_tokens = cur.execute(
            "SELECT token_number FROM appointments WHERE department_id = ?",
            (slot_info["department_id"],),
        ).fetchall()
        max_num = 0
        for r in existing_tokens:
            try:
                num = int(r["token_number"].split("-")[-1])
                if num > max_num:
                    max_num = num
            except ValueError:
                pass
        token_number = f"{slot_info['token_prefix']}-{max_num + 1:03d}"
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
        return receipt, None
    except sqlite3.IntegrityError:
        conn.rollback()
        return None, "Booking conflict detected. Please select another open slot."
    finally:
        conn.close()


def cancel_appointment(token_number):
    conn = get_connection()
    try:
        conn.execute("BEGIN IMMEDIATE")
        cur = conn.cursor()
        row = cur.execute(
            "SELECT id, slot_id, status, token_number FROM appointments WHERE UPPER(token_number) = UPPER(?)",
            (str(token_number or "").strip(),),
        ).fetchone()

        if not row:
            conn.rollback()
            return False, f"Token '{token_number}' not found."

        if row["status"] != "Confirmed":
            conn.rollback()
            return False, f"Token {row['token_number']} is already {row['status'].lower()}."

        cur.execute("UPDATE appointments SET status = 'Cancelled' WHERE id = ?", (row["id"],))
        cur.execute("UPDATE slots SET is_booked = 0 WHERE id = ?", (row["slot_id"],))
        conn.commit()
        return True, f"Token {row['token_number']} cancelled and slot released back to the open pool."
    finally:
        conn.close()


def delete_appointment(token_number):
    conn = get_connection()
    try:
        conn.execute("BEGIN IMMEDIATE")
        cur = conn.cursor()
        row = cur.execute(
            "SELECT id, slot_id, status, token_number FROM appointments WHERE UPPER(token_number) = UPPER(?)",
            (str(token_number or "").strip(),),
        ).fetchone()

        if not row:
            conn.rollback()
            return False, f"Token '{token_number}' not found."

        if row["status"] == "Confirmed":
            cur.execute("UPDATE slots SET is_booked = 0 WHERE id = ?", (row["slot_id"],))

        cur.execute("DELETE FROM appointments WHERE id = ?", (row["id"],))
        conn.commit()
        return True, f"Deleted booking record {row['token_number']}."
    finally:
        conn.close()


def clear_cancelled_appointments():
    conn = get_connection()
    try:
        conn.execute("BEGIN IMMEDIATE")
        cur = conn.cursor()
        cur.execute("DELETE FROM appointments WHERE status = 'Cancelled'")
        deleted = cur.rowcount
        conn.commit()
        return deleted
    finally:
        conn.close()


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
        (str(token_number or "").strip(),),
    ).fetchone()
    if own_conn:
        conn.close()
    return dict(row) if row else None


def get_recent_appointments(limit=25, include_pii=False):
    conn = get_connection()
    if include_pii:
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
    else:
        rows = conn.execute(
            """
            SELECT a.id, a.token_number, a.slot_time, a.status, a.booked_at,
                   d.name AS doctor_name, d.room_no,
                   dep.name AS department_name, dep.floor, dep.wing
            FROM appointments a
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
        SELECT
            dep.id,
            dep.name AS department_name,
            dep.floor,
            dep.wing,
            dep.token_prefix,
            (
                SELECT COUNT(*)
                FROM appointments a
                WHERE a.department_id = dep.id AND a.status = 'Confirmed'
            ) AS active_tokens,
            (
                SELECT COUNT(*)
                FROM slots s
                JOIN doctors d ON s.doctor_id = d.id
                WHERE d.department_id = dep.id AND s.is_booked = 0
            ) AS open_slots,
            (
                SELECT COUNT(*)
                FROM slots s
                JOIN doctors d ON s.doctor_id = d.id
                WHERE d.department_id = dep.id
            ) AS total_slots
        FROM departments dep
        ORDER BY dep.id
        """
    ).fetchall()
    conn.close()

    summary = []
    for r in rows:
        item = dict(r)
        item["est_wait_mins"] = (
            0 if item["department_name"] == "Emergency & Trauma" else item["active_tokens"] * 6
        )
        summary.append(item)
    return summary


def save_feedback(user_query, predicted_intent, corrected_intent):
    conn = get_connection()
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    cleaned = str(user_query or "").strip()
    existing = conn.execute(
        "SELECT id FROM feedback WHERE LOWER(user_query) = LOWER(?)",
        (cleaned,),
    ).fetchone()
    if existing:
        conn.execute(
            "UPDATE feedback SET predicted_intent = ?, corrected_intent = ?, created_at = ? WHERE id = ?",
            (predicted_intent, corrected_intent, now, existing["id"]),
        )
    else:
        conn.execute(
            """
            INSERT INTO feedback (user_query, predicted_intent, corrected_intent, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (cleaned, predicted_intent, corrected_intent, now),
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
        "INSERT INTO interaction_logs (user_query, predicted_intent, confidence, response_time_ms, created_at) VALUES (?, ?, ?, ?, ?)",
        (user_query, predicted_intent, confidence, response_time_ms, now),
    )
    conn.commit()
    conn.close()


def get_performance_metrics():
    conn = get_connection()
    total_patients = conn.execute("SELECT COUNT(*) FROM patients").fetchone()[0]
    active_bookings = conn.execute("SELECT COUNT(*) FROM appointments WHERE status = 'Confirmed'").fetchone()[0]
    open_slots = conn.execute("SELECT COUNT(*) FROM slots WHERE is_booked = 0").fetchone()[0]
    total_slots = conn.execute("SELECT COUNT(*) FROM slots").fetchone()[0]
    total_queries = conn.execute("SELECT COUNT(*) FROM interaction_logs").fetchone()[0]
    avg_response_ms = conn.execute("SELECT COALESCE(AVG(response_time_ms), 0) FROM interaction_logs").fetchone()[0]
    feedback_count = conn.execute("SELECT COUNT(*) FROM feedback").fetchone()[0]
    conn.close()

    return {
        "total_patients": total_patients,
        "total_bookings": active_bookings,
        "open_slots": open_slots,
        "total_slots": total_slots,
        "total_queries": total_queries,
        "avg_response_ms": round(avg_response_ms, 2),
        "feedback_corrections": feedback_count,
    }
