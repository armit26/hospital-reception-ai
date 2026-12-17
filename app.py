import hmac
import os
import re
import secrets
import warnings
from flask import Flask, jsonify, render_template, request, session
from scipy.optimize import OptimizeWarning

import database
from ai_agent import INTENT_LABELS, HospitalReceptionAgent

warnings.filterwarnings("ignore", category=OptimizeWarning)

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", secrets.token_hex(32))
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SEND_FILE_MAX_AGE_DEFAULT"] = 0
app.config["MAX_CONTENT_LENGTH"] = 256 * 1024

STAFF_PIN = os.environ.get("STAFF_PIN", "1234").strip() or "1234"

database.init_db()
agent = HospitalReceptionAgent()


def get_json_body():
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else {}


def safe_str(value, max_len=500):
    if value is None or isinstance(value, (dict, list)):
        return ""
    return str(value).strip()[:max_len]


def is_staff_session():
    return bool(session.get("is_staff"))


def anonymize_receipt(receipt):
    return {
        "id": receipt["id"],
        "token_number": receipt["token_number"],
        "slot_time": receipt["slot_time"],
        "symptoms": "",
        "status": receipt["status"],
        "booked_at": receipt["booked_at"],
        "patient_code": "Protected",
        "patient_name": database.mask_name(receipt["patient_name"]),
        "age": "—",
        "gender": "—",
        "phone": database.mask_phone(receipt["phone"]),
        "blood_group": "Protected",
        "doctor_name": receipt["doctor_name"],
        "qualification": receipt["qualification"],
        "room_no": receipt["room_no"],
        "department_name": receipt["department_name"],
        "floor": receipt["floor"],
        "wing": receipt["wing"],
        "directions": receipt["directions"],
        "consultation_fee": receipt["consultation_fee"],
        "masked": True,
    }


@app.after_request
def add_security_headers(response):
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; "
        "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
        "font-src 'self' https://fonts.gstatic.com; "
        "script-src 'self'; "
        "img-src 'self' data:;"
    )
    if response.mimetype in ("text/html", "application/json"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.errorhandler(400)
def handle_400(_err):
    return jsonify({"ok": False, "error": "Invalid request payload."}), 400


@app.errorhandler(404)
def handle_404(_err):
    if request.path.startswith("/api/"):
        return jsonify({"ok": False, "error": "API endpoint not found."}), 404
    return render_template("index.html"), 404


@app.errorhandler(405)
def handle_405(_err):
    return jsonify({"ok": False, "error": "Method not allowed."}), 405


@app.errorhandler(413)
def handle_413(_err):
    return jsonify({"ok": False, "error": "Request payload too large."}), 413


@app.errorhandler(500)
def handle_500(_err):
    return jsonify({"ok": False, "error": "Unexpected internal error handled safely."}), 500


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/staff/login", methods=["POST"])
def api_staff_login():
    data = get_json_body()
    pin = safe_str(data.get("pin"), 32)
    if not pin or not hmac.compare_digest(pin, STAFF_PIN):
        return jsonify({"ok": False, "error": "Invalid Reception Staff PIN."}), 401

    session["is_staff"] = True
    return jsonify(
        {
            "ok": True,
            "is_staff": True,
            "message": "Staff Mode unlocked. Full patient directory and admin controls enabled.",
            "recent_patients": database.get_recent_patients(200),
            "recent_appointments": database.get_recent_appointments(100, include_pii=True),
            "metrics": database.get_performance_metrics(),
        }
    )


@app.route("/api/staff/logout", methods=["POST"])
def api_staff_logout():
    session.pop("is_staff", None)
    return jsonify(
        {
            "ok": True,
            "is_staff": False,
            "message": "Kiosk locked back to Public Privacy Mode.",
            "recent_patients": [],
            "recent_appointments": database.get_recent_appointments(100, include_pii=False),
            "metrics": database.get_performance_metrics(),
        }
    )


@app.route("/api/bootstrap", methods=["GET"])
def api_bootstrap():
    staff = is_staff_session()
    return jsonify(
        {
            "is_staff": staff,
            "departments": database.get_all_departments(),
            "doctors": database.get_doctors(),
            "slots": database.get_available_slots(),
            "queue_summary": database.get_queue_summary(),
            "recent_patients": database.get_recent_patients(200) if staff else [],
            "recent_appointments": database.get_recent_appointments(100, include_pii=staff),
            "metrics": database.get_performance_metrics(),
            "feedback_history": database.get_all_feedback(),
            "intent_labels": INTENT_LABELS,
            "model_stats": {
                "training_samples": agent.training_samples,
                "feedback_samples": agent.feedback_samples,
            },
        }
    )


@app.route("/api/chat", methods=["POST"])
def api_chat():
    data = get_json_body()
    raw = data.get("query")
    if isinstance(raw, (dict, list)):
        return jsonify({"ok": False, "error": "Query must be text."}), 400
    raw_str = "" if raw is None else str(raw).strip()
    if len(raw_str) > 500:
        return jsonify({"ok": False, "error": "Query is too long (maximum 500 characters)."}), 400

    sensor_type = safe_str(data.get("sensor_type", "text"), 24).lower()
    if sensor_type not in ("text", "voice", "quick-action"):
        sensor_type = "text"

    result = agent.process_query(raw_str, sensor_type=sensor_type)
    result["metrics"] = database.get_performance_metrics()
    result["model_stats"] = {
        "training_samples": agent.training_samples,
        "feedback_samples": agent.feedback_samples,
    }
    return jsonify(result)


@app.route("/api/feedback", methods=["POST"])
def api_feedback():
    data = get_json_body()
    user_query = safe_str(data.get("user_query"), 500)
    predicted_intent = safe_str(data.get("predicted_intent"), 64)
    corrected_intent = safe_str(data.get("corrected_intent"), 64)

    if not user_query or not corrected_intent:
        return jsonify({"ok": False, "error": "Query and corrected intent are required."}), 400

    ok, message = agent.record_feedback(user_query, predicted_intent, corrected_intent)
    if not ok:
        return jsonify({"ok": False, "error": message}), 400

    return jsonify(
        {
            "ok": True,
            "message": message,
            "metrics": database.get_performance_metrics(),
            "feedback_history": database.get_all_feedback(),
            "model_stats": {
                "training_samples": agent.training_samples,
                "feedback_samples": agent.feedback_samples,
            },
        }
    )


@app.route("/api/patients", methods=["POST"])
def api_register_patient():
    data = get_json_body()

    if data.get("consent") is not True:
        return jsonify(
            {"ok": False, "error": "Patient consent is required under DPDP data protection guidelines."}
        ), 400

    full_name = re.sub(r"\s+", " ", safe_str(data.get("full_name"), 100))
    gender = safe_str(data.get("gender"), 20)
    phone = re.sub(r"\D", "", safe_str(data.get("phone"), 24))
    blood_group = safe_str(data.get("blood_group"), 16).upper()
    emergency_contact = re.sub(r"\D", "", safe_str(data.get("emergency_contact"), 24))

    raw_age = data.get("age")
    if isinstance(raw_age, bool) or isinstance(raw_age, (dict, list)) or raw_age is None:
        age = -1
    else:
        raw_age_str = str(raw_age).strip()
        age = int(raw_age_str) if re.fullmatch(r"\d{1,3}", raw_age_str) else -1

    if len(full_name) < 2 or len(full_name) > 80 or not re.match(r"^[A-Za-z .'-]+$", full_name) or len(re.findall(r"[A-Za-z]", full_name)) < 2:
        return jsonify({"ok": False, "error": "Enter a valid full name (letters and spaces, 2-80 chars)."}), 400
    if age < 0 or age > 120:
        return jsonify({"ok": False, "error": "Age must be a whole number between 0 and 120."}), 400
    if gender not in ("Male", "Female", "Other"):
        return jsonify({"ok": False, "error": "Please select Male, Female, or Other."}), 400
    if len(phone) != 10 or len(set(phone)) == 1:
        return jsonify({"ok": False, "error": "Mobile number must be a valid 10-digit number."}), 400
    if blood_group not in ("A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-", "UNKNOWN"):
        return jsonify({"ok": False, "error": "Please select a valid blood group."}), 400
    if blood_group == "UNKNOWN":
        blood_group = "Unknown"
    if len(emergency_contact) != 10 or len(set(emergency_contact)) == 1:
        return jsonify({"ok": False, "error": "Emergency contact must be a valid 10-digit number."}), 400
    if emergency_contact == phone:
        return jsonify({"ok": False, "error": "Emergency contact must be a different number from your own mobile."}), 400

    patient, already_exists = database.register_patient(
        full_name=full_name,
        age=age,
        gender=gender,
        phone=phone,
        blood_group=blood_group,
        emergency_contact=emergency_contact,
    )

    staff = is_staff_session()
    if already_exists and not staff:
        return jsonify(
            {
                "ok": False,
                "already_exists": True,
                "error": "This mobile number is already registered. Proceed to Smart Booking with your Patient ID or contact Reception Staff.",
            }
        ), 409

    return jsonify(
        {
            "ok": True,
            "already_exists": already_exists,
            "message": (
                f"Existing record found for {patient['patient_code']}."
                if already_exists
                else f"Check-in complete! Digital Pass issued: {patient['patient_code']}."
            ),
            "patient": patient,
            "recent_patients": database.get_recent_patients(200) if staff else [],
            "metrics": database.get_performance_metrics(),
        }
    )


@app.route("/api/patients/lookup", methods=["GET"])
def api_lookup_patient():
    query = safe_str(request.args.get("q"), 64)
    if not query:
        return jsonify({"ok": False, "error": "Enter a Patient ID (PAT-XXXX) or 10-digit mobile number."}), 400

    patient = database.find_patient(query)
    if not patient:
        return jsonify({"ok": False, "error": "No patient found with that ID or mobile number."}), 404

    if is_staff_session():
        return jsonify({"ok": True, "masked": False, "patient": patient})

    return jsonify(
        {
            "ok": True,
            "masked": True,
            "patient": {
                "patient_code": patient["patient_code"],
                "full_name": database.mask_name(patient["full_name"]),
                "phone": database.mask_phone(patient["phone"]),
            },
        }
    )


@app.route("/api/patients/<patient_code>", methods=["DELETE"])
def api_staff_delete_patient(patient_code):
    if not is_staff_session():
        return jsonify({"ok": False, "error": "Staff authentication required to delete patient records."}), 401

    ok, message = database.delete_patient(patient_code)
    if not ok:
        return jsonify({"ok": False, "error": message}), 404

    return jsonify(
        {
            "ok": True,
            "message": message,
            "recent_patients": database.get_recent_patients(200),
            "slots": database.get_available_slots(),
            "queue_summary": database.get_queue_summary(),
            "recent_appointments": database.get_recent_appointments(100, include_pii=True),
            "metrics": database.get_performance_metrics(),
        }
    )


@app.route("/api/patients/erase", methods=["POST"])
def api_patient_self_erase():
    data = get_json_body()
    patient_code = safe_str(data.get("patient_code"), 32)
    phone = re.sub(r"\D", "", safe_str(data.get("phone"), 24))

    if not patient_code or len(phone) != 10:
        return jsonify(
            {"ok": False, "error": "Enter both your Patient ID (e.g. PAT-1001) and 10-digit registered mobile number."}
        ), 400

    ok, message = database.delete_patient(patient_code, verify_phone=phone)
    if not ok:
        return jsonify({"ok": False, "error": message}), 403

    staff = is_staff_session()
    return jsonify(
        {
            "ok": True,
            "message": message,
            "recent_patients": database.get_recent_patients(200) if staff else [],
            "slots": database.get_available_slots(),
            "queue_summary": database.get_queue_summary(),
            "recent_appointments": database.get_recent_appointments(100, include_pii=staff),
            "metrics": database.get_performance_metrics(),
        }
    )


@app.route("/api/slots", methods=["GET"])
def api_slots():
    department_id = request.args.get("department_id", type=int)
    doctor_id = request.args.get("doctor_id", type=int)
    slots = database.get_available_slots(doctor_id=doctor_id, department_id=department_id)
    return jsonify({"slots": slots})


@app.route("/api/appointments", methods=["POST"])
def api_book_appointment():
    data = get_json_body()
    patient_identifier = safe_str(data.get("patient_identifier"), 64)
    symptoms = safe_str(data.get("symptoms"), 250)

    raw_slot = data.get("slot_id")
    if isinstance(raw_slot, bool) or isinstance(raw_slot, (dict, list)) or raw_slot is None:
        slot_id = 0
    else:
        raw_slot_str = str(raw_slot).strip()
        slot_id = int(raw_slot_str) if re.fullmatch(r"\d{1,6}", raw_slot_str) else 0

    if not patient_identifier:
        return jsonify({"ok": False, "error": "Please enter a registered Patient ID or mobile number."}), 400
    if slot_id <= 0:
        return jsonify({"ok": False, "error": "Please select an available doctor time slot."}), 400

    patient = database.find_patient(patient_identifier)
    if not patient:
        return jsonify(
            {
                "ok": False,
                "error": "Patient not found. Complete Fast Check-In first to get a Patient ID.",
            }
        ), 404

    receipt, err = database.book_appointment(
        patient_id=patient["id"],
        slot_id=slot_id,
        symptoms=symptoms,
    )
    if err:
        return jsonify({"ok": False, "error": err}), 409

    staff = is_staff_session()
    return jsonify(
        {
            "ok": True,
            "message": f"Appointment confirmed! Queue Token: {receipt['token_number']}",
            "receipt": receipt,
            "slots": database.get_available_slots(),
            "queue_summary": database.get_queue_summary(),
            "recent_appointments": database.get_recent_appointments(100, include_pii=staff),
            "metrics": database.get_performance_metrics(),
        }
    )


@app.route("/api/appointments/cancelled", methods=["DELETE"])
def api_clear_cancelled_appointments():
    if not is_staff_session():
        return jsonify({"ok": False, "error": "Staff PIN required to clear cancelled records."}), 401

    count = database.clear_cancelled_appointments()
    return jsonify(
        {
            "ok": True,
            "deleted_count": count,
            "message": f"Cleared {count} cancelled booking record(s).",
            "slots": database.get_available_slots(),
            "queue_summary": database.get_queue_summary(),
            "recent_appointments": database.get_recent_appointments(100, include_pii=True),
            "metrics": database.get_performance_metrics(),
        }
    )


@app.route("/api/appointments/<token_number>", methods=["GET"])
def api_get_appointment(token_number):
    appt = database.get_appointment_by_token(token_number)
    if not appt:
        return jsonify({"ok": False, "error": f"Token '{token_number}' not found."}), 404

    if is_staff_session():
        return jsonify({"ok": True, "receipt": appt})

    return jsonify({"ok": True, "receipt": anonymize_receipt(appt)})


@app.route("/api/appointments/<token_number>", methods=["DELETE"])
def api_delete_appointment(token_number):
    if not is_staff_session():
        return jsonify({"ok": False, "error": "Staff PIN required to delete booking records."}), 401

    ok, msg = database.delete_appointment(token_number)
    if not ok:
        return jsonify({"ok": False, "error": msg}), 404
    return jsonify(
        {
            "ok": True,
            "message": msg,
            "slots": database.get_available_slots(),
            "queue_summary": database.get_queue_summary(),
            "recent_appointments": database.get_recent_appointments(100, include_pii=True),
            "metrics": database.get_performance_metrics(),
        }
    )


@app.route("/api/appointments/<token_number>/cancel", methods=["POST"])
def api_cancel_appointment(token_number):
    if not is_staff_session():
        return jsonify({"ok": False, "error": "Staff PIN required to cancel appointments."}), 401

    ok, msg = database.cancel_appointment(token_number)
    if not ok:
        return jsonify({"ok": False, "error": msg}), 400
    return jsonify(
        {
            "ok": True,
            "message": msg,
            "slots": database.get_available_slots(),
            "queue_summary": database.get_queue_summary(),
            "recent_appointments": database.get_recent_appointments(100, include_pii=True),
            "metrics": database.get_performance_metrics(),
        }
    )


@app.route("/api/metrics", methods=["GET"])
def api_metrics():
    staff = is_staff_session()
    return jsonify(
        {
            "is_staff": staff,
            "metrics": database.get_performance_metrics(),
            "queue_summary": database.get_queue_summary(),
            "recent_appointments": database.get_recent_appointments(100, include_pii=staff),
            "recent_patients": database.get_recent_patients(200) if staff else [],
            "feedback_history": database.get_all_feedback(),
            "model_stats": {
                "training_samples": agent.training_samples,
                "feedback_samples": agent.feedback_samples,
            },
        }
    )


if __name__ == "__main__":
    try:
        port = int(os.environ.get("PORT", "5001").strip())
        if not (1024 <= port <= 65535):
            port = 5001
    except ValueError:
        port = 5001
    app.run(host="127.0.0.1", port=port, debug=True)
