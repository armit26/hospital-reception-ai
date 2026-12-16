import re
import warnings
from flask import Flask, jsonify, render_template, request
from scipy.optimize import OptimizeWarning

import database
from ai_agent import INTENT_LABELS, HospitalReceptionAgent

warnings.filterwarnings("ignore", category=OptimizeWarning)

app = Flask(__name__)

# Initialize SQLite database and train the NLP agent on startup
database.init_db()
agent = HospitalReceptionAgent()


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/bootstrap", methods=["GET"])
def api_bootstrap():
    """Load all initial hospital state for the kiosk UI in one request."""
    return jsonify(
        {
            "departments": database.get_all_departments(),
            "doctors": database.get_doctors(),
            "slots": database.get_available_slots(),
            "queue_summary": database.get_queue_summary(),
            "recent_patients": database.get_recent_patients(15),
            "recent_appointments": database.get_recent_appointments(15),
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
    """Run a text or voice query through the 5-Stage AI Operational Cycle."""
    data = request.get_json(silent=True) or {}
    query = str(data.get("query", "")).strip()
    sensor_type = str(data.get("sensor_type", "text")).strip().lower()
    if sensor_type not in ("text", "voice", "quick-action"):
        sensor_type = "text"

    result = agent.process_query(query, sensor_type=sensor_type)
    result["metrics"] = database.get_performance_metrics()
    return jsonify(result)


@app.route("/api/feedback", methods=["POST"])
def api_feedback():
    """Stage 5 Feedback: save a verified intent correction and retrain the agent."""
    data = request.get_json(silent=True) or {}
    user_query = str(data.get("user_query", "")).strip()
    predicted_intent = str(data.get("predicted_intent", "")).strip()
    corrected_intent = str(data.get("corrected_intent", "")).strip()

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
    """Fast Registration with validation for zero form errors."""
    data = request.get_json(silent=True) or {}

    full_name = str(data.get("full_name", "")).strip()
    gender = str(data.get("gender", "")).strip()
    phone = re.sub(r"\D", "", str(data.get("phone", "")))
    blood_group = str(data.get("blood_group", "")).strip().upper()
    emergency_contact = re.sub(r"\D", "", str(data.get("emergency_contact", "")))

    try:
        age = int(data.get("age", -1))
    except (TypeError, ValueError):
        age = -1

    # Strict validation rules
    if len(full_name) < 2:
        return jsonify({"ok": False, "error": "Please enter a valid full name (at least 2 characters)."}), 400
    if age < 0 or age > 120:
        return jsonify({"ok": False, "error": "Please enter a valid age between 0 and 120."}), 400
    if gender not in ("Male", "Female", "Other"):
        return jsonify({"ok": False, "error": "Please select a valid gender."}), 400
    if len(phone) != 10:
        return jsonify({"ok": False, "error": "Phone number must be exactly 10 digits."}), 400
    if blood_group not in ("A+", "A-", "B+", "B-", "AB+", "AB-", "O+", "O-", "Unknown"):
        return jsonify({"ok": False, "error": "Please select a valid blood group."}), 400
    if len(emergency_contact) != 10:
        return jsonify({"ok": False, "error": "Emergency contact must be exactly 10 digits."}), 400

    patient, already_exists = database.register_patient(
        full_name=full_name,
        age=age,
        gender=gender,
        phone=phone,
        blood_group=blood_group,
        emergency_contact=emergency_contact,
    )

    return jsonify(
        {
            "ok": True,
            "already_exists": already_exists,
            "message": (
                f"Existing record found for {patient['full_name']} ({patient['patient_code']})."
                if already_exists
                else f"Registration complete! Digital ID issued: {patient['patient_code']}."
            ),
            "patient": patient,
            "recent_patients": database.get_recent_patients(15),
            "metrics": database.get_performance_metrics(),
        }
    )


@app.route("/api/patients/lookup", methods=["GET"])
def api_lookup_patient():
    query = request.args.get("q", "").strip()
    if not query:
        return jsonify({"ok": False, "error": "Enter a Patient ID (PAT-XXXX) or 10-digit phone number."}), 400

    patient = database.find_patient(query)
    if not patient:
        return jsonify({"ok": False, "error": "No patient found with that ID or phone number."}), 404

    return jsonify({"ok": True, "patient": patient})


@app.route("/api/slots", methods=["GET"])
def api_slots():
    department_id = request.args.get("department_id", type=int)
    doctor_id = request.args.get("doctor_id", type=int)
    slots = database.get_available_slots(doctor_id=doctor_id, department_id=department_id)
    return jsonify({"slots": slots})


@app.route("/api/appointments", methods=["POST"])
def api_book_appointment():
    """Conflict-free slot booking + instant queue token generation."""
    data = request.get_json(silent=True) or {}
    patient_identifier = str(data.get("patient_identifier", "")).strip()
    symptoms = str(data.get("symptoms", "")).strip()

    try:
        slot_id = int(data.get("slot_id", 0))
    except (TypeError, ValueError):
        slot_id = 0

    if not patient_identifier:
        return jsonify({"ok": False, "error": "Please enter a registered Patient ID or phone number."}), 400
    if slot_id <= 0:
        return jsonify({"ok": False, "error": "Please select an available doctor time slot."}), 400

    patient = database.find_patient(patient_identifier)
    if not patient:
        return jsonify(
            {
                "ok": False,
                "error": "Patient not found. Complete Fast Registration first to get a Patient ID.",
            }
        ), 404

    receipt, err = database.book_appointment(
        patient_id=patient["id"],
        slot_id=slot_id,
        symptoms=symptoms,
    )
    if err:
        return jsonify({"ok": False, "error": err}), 409

    return jsonify(
        {
            "ok": True,
            "message": f"Appointment confirmed! Queue Token: {receipt['token_number']}",
            "receipt": receipt,
            "slots": database.get_available_slots(),
            "queue_summary": database.get_queue_summary(),
            "recent_appointments": database.get_recent_appointments(15),
            "metrics": database.get_performance_metrics(),
        }
    )


@app.route("/api/appointments/<token_number>", methods=["GET"])
def api_get_appointment(token_number):
    appt = database.get_appointment_by_token(token_number)
    if not appt:
        return jsonify({"ok": False, "error": f"Token '{token_number}' not found."}), 404
    return jsonify({"ok": True, "receipt": appt})


@app.route("/api/metrics", methods=["GET"])
def api_metrics():
    return jsonify(
        {
            "metrics": database.get_performance_metrics(),
            "queue_summary": database.get_queue_summary(),
            "recent_appointments": database.get_recent_appointments(15),
            "recent_patients": database.get_recent_patients(15),
            "feedback_history": database.get_all_feedback(),
            "model_stats": {
                "training_samples": agent.training_samples,
                "feedback_samples": agent.feedback_samples,
            },
        }
    )


if __name__ == "__main__":
    # Using port 5001 to avoid macOS AirPlay Receiver conflicts on port 5000
    app.run(host="127.0.0.1", port=5001, debug=True)