import re
import threading
import time
import warnings
from scipy.optimize import OptimizeWarning
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline

import database

warnings.filterwarnings("ignore", category=OptimizeWarning)

INTENT_LABELS = {
    "greeting": "Greeting / Welcome",
    "symptom_triage": "Symptom Routing & Department Suggestion",
    "book_appointment": "Appointment Booking & Slot Check",
    "wayfinding": "Department Directions & Wayfinding",
    "doctor_info": "Doctor Availability & Profiles",
    "token_status": "Queue & Token Status",
    "hospital_faq": "Hospital Hours, Fees & Facilities",
    "register_patient": "Patient Registration Help",
    "emergency": "Emergency & Trauma Alert",
}

BASE_TRAINING_DATA = [
    ("hi", "greeting"),
    ("hello", "greeting"),
    ("hey there", "greeting"),
    ("good morning", "greeting"),
    ("good afternoon", "greeting"),
    ("good evening", "greeting"),
    ("namaste", "greeting"),
    ("hello reception", "greeting"),
    ("thanks thank you", "greeting"),

    ("severe chest pain cannot breathe", "emergency"),
    ("heavy bleeding accident emergency", "emergency"),
    ("patient fainted unconscious right now", "emergency"),
    ("heart attack symptoms urgent help", "emergency"),
    ("stroke numbness slurred speech emergency", "emergency"),
    ("severe burn injury trauma", "emergency"),
    ("call emergency doctor immediately", "emergency"),
    ("where is emergency room trauma bay", "emergency"),
    ("bad road accident head injury bleeding", "emergency"),
    ("collapsed on the floor not responding", "emergency"),

    ("i have high fever and body ache", "symptom_triage"),
    ("cough cold sore throat since two days", "symptom_triage"),
    ("my knee hurts after falling joint pain", "symptom_triage"),
    ("i fell down the stairs and hurt my leg", "symptom_triage"),
    ("twisted my ankle while walking swollen foot", "symptom_triage"),
    ("back pain and shoulder fracture check", "symptom_triage"),
    ("i think my arm or wrist is broken", "symptom_triage"),
    ("need x-ray for possible wrist fracture", "symptom_triage"),
    ("acidity stomach burn loose motion", "symptom_triage"),
    ("skin rash itching allergy red spots", "symptom_triage"),
    ("acne hair fall dermatologist needed", "symptom_triage"),
    ("ear pain hearing problem sinus blockage", "symptom_triage"),
    ("frequent migraine severe headache dizziness", "symptom_triage"),
    ("my baby has fever child specialist", "symptom_triage"),
    ("mild chest tightness blood pressure palpitations", "symptom_triage"),
    ("which department should i visit for stomach pain", "symptom_triage"),
    ("i feel dizzy and have numbness in fingers", "symptom_triage"),
    ("feeling nauseous vomiting and weak", "symptom_triage"),
    ("slipped and hurt my back badly", "symptom_triage"),
    ("sore throat earache blocked nose", "symptom_triage"),

    ("i want to book an appointment", "book_appointment"),
    ("schedule a doctor visit today", "book_appointment"),
    ("check available slots for cardiology", "book_appointment"),
    ("can i get an appointment with ortho doctor", "book_appointment"),
    ("book slot for general medicine", "book_appointment"),
    ("any free time slots for ent today", "book_appointment"),
    ("need a token for dermatology consultation", "book_appointment"),
    ("reserve appointment for pediatrics", "book_appointment"),
    ("how do i book a doctor slot", "book_appointment"),

    ("where is cardiology department", "wayfinding"),
    ("directions to orthopedics room", "wayfinding"),
    ("how do i get to pediatrics floor", "wayfinding"),
    ("which floor is neurology on", "wayfinding"),
    ("locate ent wing and room number", "wayfinding"),
    ("guide me to dermatology clinic", "wayfinding"),
    ("where is general medicine opd", "wayfinding"),
    ("route to pharmacy and reception", "wayfinding"),
    ("show me the hospital floor map", "wayfinding"),

    ("who are the doctors in cardiology", "doctor_info"),
    ("list all available doctors", "doctor_info"),
    ("is dr ananya rao available", "doctor_info"),
    ("which doctor handles neurology", "doctor_info"),
    ("show me pediatricians on duty", "doctor_info"),
    ("doctor details and room numbers", "doctor_info"),
    ("who is on duty today", "doctor_info"),

    ("check my token status GEN-001", "token_status"),
    ("what is the current waiting time", "token_status"),
    ("how long is the queue in cardiology", "token_status"),
    ("my token number is CAR-001", "token_status"),
    ("show live queue status", "token_status"),
    ("wait time for orthopedics", "token_status"),

    ("what are the hospital visiting hours", "hospital_faq"),
    ("how much is the consultation fee", "hospital_faq"),
    ("is pharmacy open 24 hours", "hospital_faq"),
    ("do you accept health insurance", "hospital_faq"),
    ("where is parking and ambulance contact", "hospital_faq"),
    ("what are opd timings and fees", "hospital_faq"),
    ("fees", "hospital_faq"),
    ("fees for doctor", "hospital_faq"),
    ("doctor consultation fees and charges", "hospital_faq"),
    ("how much does a doctor visit cost", "hospital_faq"),
    ("consultation price and opd charges", "hospital_faq"),
    ("hospital timings and open hours", "hospital_faq"),

    ("i am a new patient how to register", "register_patient"),
    ("register me at reception", "register_patient"),
    ("create patient id card", "register_patient"),
    ("first time visit onboarding form", "register_patient"),
    ("need to sign up as a patient", "register_patient"),
]

DEPARTMENT_KEYWORDS = {
    "Emergency & Trauma": [
        "emergency", "trauma", "accident", "heavy bleeding", "bleeding",
        "unconscious", "fainted", "collapsed", "heart attack", "stroke",
        "cannot breathe", "can't breathe", "breathing trouble",
        "severe chest pain", "severe burn", "head injury", "trauma bay",
    ],
    "Cardiology": [
        "cardiology", "cardiologist", "heart", "heartbeat", "chest pain", "chest tightness",
        "blood pressure", "bp", "palpitation", "palpitations", "ecg", "cardiac",
    ],
    "Orthopedics": [
        "orthopedic", "orthopedics", "ortho", "bone", "fracture", "broken",
        "joint", "joint pain", "knee", "back pain", "spine", "shoulder", "hip",
        "sprain", "x-ray", "xray", "fell", "fell down", "stairs", "slipped",
        "ankle", "wrist", "leg", "arm", "twisted", "swollen", "swelling", "injury", "injured",
    ],
    "Pediatrics": [
        "pediatric", "pediatrics", "pediatrician", "child", "child specialist",
        "baby", "infant", "newborn", "kid", "toddler", "vaccination",
    ],
    "Dermatology": [
        "dermatology", "dermatologist", "skin", "rash", "itch", "itchy", "itching",
        "allergy", "acne", "hair fall", "dandruff", "eczema", "red spots", "pimples",
    ],
    "ENT": [
        "ent", "ear", "ear pain", "earache", "nose", "blocked nose",
        "throat", "sore throat", "sinus", "hearing", "tonsil", "tonsils", "voice",
    ],
    "Neurology": [
        "neurology", "neurologist", "neuro", "migraine", "headache",
        "seizure", "dizzy", "dizziness", "nerve", "numbness", "tingling", "brain",
    ],
    "General Medicine": [
        "general medicine", "general", "fever", "cold", "cough", "flu",
        "body ache", "body pain", "weakness", "weak", "stomach", "stomach pain", "stomach ache", "acidity", "loose motion", "vomit",
        "vomiting", "nausea", "nauseous", "infection", "checkup", "opd",
    ],
}

PEDIATRIC_SUBJECT_CUES = ("baby", "infant", "newborn", "toddler", "child", "kid")
CANCEL_CUES = ("cancel", "cancellation", "reschedule")
PRIVACY_CUES = ("delete my", "erase my", "remove my", "privacy", "dpdp", "erasure")

FAQ_CUES = (
    "fee", "fees", "cost", "charge", "charges", "price", "pricing",
    "tariff", "bill", "insurance", "ambulance", "pharmacy", "park", "parking",
    "visiting hours", "opd timings", "open hours",
)

EMERGENCY_TRIGGERS = [
    "heart attack", "heavy bleeding", "unconscious", "fainted", "collapsed",
    "cannot breathe", "can't breathe", "stroke", "severe chest pain",
    "head injury", "severe burn", "road accident", "trauma", "emergency",
]

STOPWORD_FRAGMENTS = {
    "i", "me", "my", "the", "a", "an", "from", "to", "in", "on", "at", "of",
    "is", "are", "was", "have", "has", "had", "do", "does", "can", "could",
    "please", "want", "need", "help", "main", "and", "or", "but", "this", "that",
}


def _word_match(text_lower, phrase):
    pattern = r"(?<!\w)" + re.escape(phrase) + r"(?!\w)"
    return re.search(pattern, text_lower) is not None


class HospitalReceptionAgent:
    def __init__(self):
        self._lock = threading.RLock()
        self.pipeline = None
        self.training_samples = 0
        self.feedback_samples = 0
        self.feedback_map = {}
        self.train()

    def train(self):
        with self._lock:
            texts = [text for text, _ in BASE_TRAINING_DATA]
            labels = [label for _, label in BASE_TRAINING_DATA]

            feedback_rows = database.get_all_feedback()
            self.feedback_samples = len(feedback_rows)
            self.feedback_map = {r['user_query'].lower().strip(): r['corrected_intent'] for r in reversed(feedback_rows)}

            for row in feedback_rows:
                for _ in range(8):
                    texts.append(row["user_query"])
                    labels.append(row["corrected_intent"])

            pipeline = Pipeline(
                [
                    ("tfidf", TfidfVectorizer(ngram_range=(1, 2), lowercase=True)),
                    ("clf", LogisticRegression(max_iter=1000, C=6.0, class_weight="balanced")),
                ]
            )
            pipeline.fit(texts, labels)
            self.pipeline = pipeline
            self.training_samples = len(texts)

    def _detect_doctor(self, text_lower):
        for doc in database.get_doctors():
            full_lower = doc["name"].lower()
            parts = [p for p in re.split(r"[\s.]+", full_lower) if len(p) >= 3 and p != "dr"]
            if full_lower in text_lower or any(_word_match(text_lower, p) for p in parts):
                return doc
        return None

    def _detect_department(self, text_lower):
        scores = {}
        for dept_name, keywords in DEPARTMENT_KEYWORDS.items():
            score = 0
            for kw in keywords:
                if _word_match(text_lower, kw):
                    score += 2 if " " in kw else 1
            if score > 0:
                scores[dept_name] = score
        if not scores:
            return None
        if "Pediatrics" in scores and "Emergency & Trauma" not in scores:
            if any(_word_match(text_lower, cue) for cue in PEDIATRIC_SUBJECT_CUES):
                scores["Pediatrics"] += 4
        return max(scores, key=lambda d: scores[d])

    def _extract_token(self, text):
        match = re.search(r"\b([A-Za-z]{3}-\d{3})\b", text)
        return match.group(1).upper() if match else None

    def _is_meaningless_fragment(self, text_lower):
        words = re.findall(r"[a-z0-9]+", text_lower)
        if not words:
            return True
        if all(w in STOPWORD_FRAGMENTS for w in words):
            return True
        return False

    def _predict_intent(self, text):
        text_lower = text.lower().strip()

        if any(_word_match(text_lower, trigger) for trigger in EMERGENCY_TRIGGERS):
            return "emergency", 0.99

        if self._extract_token(text):
            return "token_status", 0.98

        if text_lower in self.feedback_map:
            return self.feedback_map[text_lower], 0.96

        if any(_word_match(text_lower, cue) for cue in PRIVACY_CUES):
            return "register_patient", 0.95

        if any(_word_match(text_lower, cue) for cue in CANCEL_CUES):
            return "token_status", 0.94

        if any(_word_match(text_lower, cue) for cue in FAQ_CUES):
            return "hospital_faq", 0.94

        if self._is_meaningless_fragment(text_lower):
            return "hospital_faq", 0.0

        with self._lock:
            vec = self.pipeline.named_steps["tfidf"].transform([text_lower])
            if vec.nnz == 0:
                dept = self._detect_department(text_lower)
                if dept == "Emergency & Trauma":
                    return "emergency", 0.88
                if dept:
                    return "symptom_triage", 0.74
                return "hospital_faq", 0.0
            probs = self.pipeline.predict_proba([text_lower])[0]
            classes = self.pipeline.classes_

        best_idx = int(probs.argmax())
        intent = str(classes[best_idx])
        confidence = round(float(probs[best_idx]), 2)

        non_symptom_cues = (
            "where", "floor", "wing", "direction", "directions", "locate", "route", "map",
            "book", "slot", "slots", "appointment", "schedule", "reserve",
            "doctor", "doctors", "dr", "wait", "waiting", "queue", "token",
            "fee", "fees", "hours", "timing", "timings", "register", "sign up",
        )
        has_non_symptom_cue = any(_word_match(text_lower, cue) for cue in non_symptom_cues)
        if confidence < 0.25 and not has_non_symptom_cue:
            dept = self._detect_department(text_lower)
            if dept == "Emergency & Trauma":
                return "emergency", 0.88
            if dept:
                return "symptom_triage", 0.74

        return intent, confidence

    def process_query(self, raw_query, sensor_type="text"):
        start_time = time.perf_counter()
        cleaned_query = str(raw_query or "").strip()[:500]

        if not cleaned_query:
            return {
                "query": "",
                "reply": "Please type or speak your request so I can assist you.",
                "intent": "greeting",
                "intent_label": INTENT_LABELS["greeting"],
                "confidence": 1.0,
                "response_time_ms": 0.0,
                "suggested_tab": None,
                "department": None,
                "slots": [],
                "cycle": [],
            }

        stage_1 = {
            "stage": "01 Input",
            "detail": f'Captured via {sensor_type} sensor: "{cleaned_query}"',
        }

        intent, confidence = self._predict_intent(cleaned_query)
        text_lower = cleaned_query.lower()
        detected_doc = self._detect_doctor(text_lower)
        detected_dept_name = self._detect_department(text_lower)
        if not detected_dept_name and detected_doc:
            detected_dept_name = detected_doc["department_name"]
        detected_token = self._extract_token(cleaned_query)

        entities = []
        if detected_dept_name:
            entities.append(f"Department={detected_dept_name}")
        if detected_doc:
            entities.append(f"Doctor={detected_doc['name']}")
        if detected_token:
            entities.append(f"Token={detected_token}")

        stage_2 = {
            "stage": "02 Processing",
            "detail": (
                f"Classified intent as '{intent}' ({int(confidence * 100)}% confidence)"
                + (f" | Entities: {', '.join(entities)}" if entities else "")
            ),
        }

        reply = ""
        suggested_tab = None
        dept_info = None
        open_slots = []
        decision_detail = ""
        action_detail = ""

        if confidence < 0.28 and not detected_dept_name and not detected_token and not detected_doc:
            decision_detail = "Low-confidence or incomplete phrase; requested clarification instead of guessing."
            reply = (
                "Could you share a bit more detail? Tell me your symptoms (e.g., fever, leg injury, migraine), "
                "the department or doctor you need, or whether you want to book a slot or find directions. "
                "You can also teach me this phrase in Stage 5 Live Retraining."
            )
            action_detail = "Prompted patient for clarification and enabled Stage 5 feedback."

        elif intent == "greeting":
            decision_detail = "No database lock needed; ready to route patient to reception modules."
            reply = (
                "Welcome to Hospital Reception Assistant AI. I can help you check in fast, "
                "route symptoms to the right department, lock a conflict-free doctor slot, check wait times, "
                "or trace routes on our interactive floor map. How can I assist you?"
            )
            action_detail = "Displayed welcome prompt and quick-action options."

        elif intent == "emergency":
            dept_info = database.get_department_by_name("Emergency & Trauma")
            open_slots = database.get_available_slots(department_id=dept_info["id"])
            decision_detail = f"Triggered high-priority Emergency protocol. {len(open_slots)} trauma bays open."
            reply = (
                f"EMERGENCY ALERT: Please proceed immediately to {dept_info['name']} "
                f"({dept_info['floor']}, {dept_info['wing']} — {dept_info['room_range']}). "
                f"Directions: {dept_info['directions']} "
                f"Consultation triage fee is waived for immediate care. "
                f"Currently {len(open_slots)} trauma bay slots are ready."
            )
            suggested_tab = "wayfinding"
            action_detail = "Issued priority Emergency wayfinding alert and highlighted Trauma Bay."

        elif intent == "symptom_triage":
            target_dept = detected_dept_name or "General Medicine"
            dept_info = database.get_department_by_name(target_dept)
            open_slots = database.get_available_slots(department_id=dept_info["id"])
            decision_detail = (
                f"Mapped symptoms to {dept_info['name']}; checked live DB and found "
                f"{len(open_slots)} open appointment slots."
            )
            next_slot_text = (
                f"Next available slot: {open_slots[0]['slot_time']} with {open_slots[0]['doctor_name']} "
                f"(Room {open_slots[0]['room_no']})."
                if open_slots
                else "All slots for today are currently full."
            )
            reply = (
                f"Based on your query, the recommended department is {dept_info['name']} "
                f"({dept_info['floor']}, {dept_info['wing']}). {next_slot_text} "
                f"Consultation fee: ₹{dept_info['consultation_fee']}. "
                f"Note: This is reception routing only, not a medical diagnosis."
            )
            suggested_tab = "booking"
            action_detail = f"Recommended {dept_info['name']} and surfaced {min(len(open_slots), 4)} open slots."

        elif intent == "book_appointment":
            if detected_doc:
                dept_info = database.get_department_by_name(detected_doc["department_name"])
                open_slots = database.get_available_slots(doctor_id=detected_doc["id"])
                decision_detail = f"Queried live slots for {detected_doc['name']}: {len(open_slots)} open."
                if open_slots:
                    preview = ", ".join(s["slot_time"] for s in open_slots[:4])
                    reply = (
                        f"{detected_doc['name']} ({detected_doc['department_name']}, Room {detected_doc['room_no']}) "
                        f"has {len(open_slots)} open slots today: {preview}. "
                        f"Click below to open Smart Booking and lock your time."
                    )
                else:
                    reply = f"{detected_doc['name']} has no open slots left today. Check other doctors in {detected_doc['department_name']}."
            elif detected_dept_name:
                dept_info = database.get_department_by_name(detected_dept_name)
                open_slots = database.get_available_slots(department_id=dept_info["id"])
                decision_detail = f"Queried live slots for {dept_info['name']}: {len(open_slots)} available."
                if open_slots:
                    preview = ", ".join(
                        f"{s['slot_time']} ({s['doctor_name']})" for s in open_slots[:3]
                    )
                    reply = (
                        f"I found {len(open_slots)} open slots in {dept_info['name']}. "
                        f"Earliest options: {preview}. "
                        f"Open Smart Booking below to confirm your slot and get an instant queue token."
                    )
                else:
                    reply = f"All slots in {dept_info['name']} are currently booked. Please check another department."
            else:
                all_open = database.get_available_slots()
                open_slots = all_open[:6]
                decision_detail = f"Checked hospital-wide schedule: {len(all_open)} total open slots across 8 departments."
                if all_open:
                    reply = (
                        f"There are {len(all_open)} open doctor slots across all 8 departments right now. "
                        f"Tell me your symptoms or preferred department (e.g., Cardiology, General Medicine, Orthopedics), "
                        f"or open Smart Booking below to pick a doctor and time."
                    )
                else:
                    reply = (
                        "All regular and trauma slots across our 8 departments are currently booked. "
                        "Please check back shortly or contact Reception Staff for urgent walk-in assistance."
                    )
            suggested_tab = "booking"
            action_detail = "Prepared live slot availability and directed user to Smart Booking."

        elif intent == "wayfinding":
            if detected_dept_name:
                dept_info = database.get_department_by_name(detected_dept_name)
                decision_detail = f"Fetched verified floor plan & route for {dept_info['name']}."
                reply = (
                    f"{dept_info['name']} is located on the {dept_info['floor']}, {dept_info['wing']} "
                    f"({dept_info['room_range']}). Route: {dept_info['directions']} "
                    f"Hours: {dept_info['open_hours']}."
                )
            else:
                depts = database.get_all_departments()
                decision_detail = f"Loaded directory for all {len(depts)} hospital departments."
                floors = "; ".join(f"{d['name']} ({d['floor']}, {d['wing']})" for d in depts)
                reply = f"Hospital directory: {floors}. Open the Floor Blueprint to trace live routes."
            suggested_tab = "wayfinding"
            action_detail = "Rendered turn-by-turn wayfinding guidance."

        elif intent == "doctor_info":
            if detected_doc:
                dept_info = database.get_department_by_name(detected_doc["department_name"])
                open_slots = database.get_available_slots(doctor_id=detected_doc["id"])
                decision_detail = f"Fetched profile & {len(open_slots)} live slots for {detected_doc['name']}."
                reply = (
                    f"{detected_doc['name']} ({detected_doc['qualification']}) is in {detected_doc['department_name']}, "
                    f"Room {detected_doc['room_no']} ({detected_doc['floor']}, {detected_doc['wing']}). "
                    f"Consultation fee: ₹{detected_doc['consultation_fee']}. Open slots today: {len(open_slots)}."
                )
            elif detected_dept_name:
                dept_info = database.get_department_by_name(detected_dept_name)
                docs = database.get_doctors(department_id=dept_info["id"])
                decision_detail = f"Fetched {len(docs)} doctors on duty in {dept_info['name']}."
                doc_list = "; ".join(
                    f"{d['name']} ({d['qualification']}, Room {d['room_no']})" for d in docs
                )
                reply = f"Doctors in {dept_info['name']}: {doc_list}."
            else:
                docs = database.get_doctors()
                decision_detail = f"Fetched full roster of {len(docs)} on-duty doctors."
                doc_list = "; ".join(
                    f"{d['name']} — {d['department_name']} (Room {d['room_no']})" for d in docs[:5]
                )
                reply = f"We currently have {len(docs)} doctors on duty, including: {doc_list}. Ask about a specific department to view exact slots."
            suggested_tab = "booking"
            action_detail = "Displayed verified doctor roster and room assignments."

        elif intent == "token_status":
            if detected_token:
                appt = database.get_appointment_by_token(detected_token)
                decision_detail = f"Looked up token {detected_token} in appointments table."
                if appt:
                    reply = (
                        f"Token {appt['token_number']} is {appt['status']} for {appt['department_name']} "
                        f"with {appt['doctor_name']} at {appt['slot_time']}. "
                        f"Location: {appt['floor']}, {appt['wing']}, Room {appt['room_no']}. "
                        f"(Personal patient details are hidden on the public kiosk for privacy.)"
                    )
                else:
                    reply = f"I could not find token {detected_token}. Please verify the format (e.g., GEN-001) or check the Queue Board."
            elif any(_word_match(text_lower, cue) for cue in CANCEL_CUES):
                decision_detail = "Detected cancellation/reschedule request; enforced RBAC policy."
                reply = (
                    "To protect patient bookings, cancellations and slot releases are handled by Reception Staff. "
                    "Please ask the front-desk staff (or unlock Staff Mode in the left rail) to cancel a token and release its slot."
                )
                suggested_tab = "dashboard"
                action_detail = "Directed user to Staff Queue Control for appointment cancellation."
            else:
                queue = database.get_queue_summary()
                decision_detail = "Computed real-time wait estimates across all departments."
                summary_text = "; ".join(
                    f"{q['department_name']}: ~{q['est_wait_mins']} min ({q['active_tokens']} waiting)"
                    for q in queue[:4]
                )
                reply = f"Live queue snapshot — {summary_text}. Open Live Queue for every department."
            suggested_tab = "dashboard"
            action_detail = "Returned live token lookup / wait-time metrics."

        elif intent == "register_patient":
            if any(_word_match(text_lower, cue) for cue in PRIVACY_CUES):
                decision_detail = "Matched DPDP Privacy & Right-to-Erasure self-service workflow."
                reply = (
                    "Your personal data is hidden on public screens under Privacy-by-Design. "
                    "To permanently delete your record and release booked slots, open Fast Check-In and expand "
                    "'Right to Erasure — Delete My Record' using your Patient ID and registered mobile number."
                )
                suggested_tab = "register"
                action_detail = "Directed patient to Right-to-Erasure self-service drawer."
            else:
                decision_detail = "Verified digital onboarding requirements (Name, Age, Gender, Phone, Blood Group)."
                reply = (
                    "You can check in under 30 seconds in Fast Check-In. "
                    "Enter your full name, age, gender, 10-digit mobile, blood group, and emergency contact "
                    "to receive an instant 3D digital Patient Pass (PAT-XXXX)."
                )
                suggested_tab = "register"
                action_detail = "Guided patient to Fast Check-In."

        else:
            fee_asked = any(_word_match(text_lower, w) for w in ("fee", "fees", "cost", "charge", "charges", "price", "pricing", "tariff"))
            if fee_asked and detected_dept_name:
                dept_info = database.get_department_by_name(detected_dept_name)
                fee_str = "Waived (Free 24/7 Triage)" if dept_info["consultation_fee"] == 0 else f"₹{dept_info['consultation_fee']}"
                decision_detail = f"Fetched verified consultation fee for {dept_info['name']} from live DB."
                reply = (
                    f"Consultation fee for {dept_info['name']} is {fee_str}. "
                    f"Location: {dept_info['floor']}, {dept_info['wing']} ({dept_info['room_range']}). "
                    f"OPD Hours: {dept_info['open_hours']}."
                )
                suggested_tab = "booking"
                action_detail = f"Displayed live fee for {dept_info['name']}."
            elif fee_asked:
                depts = database.get_all_departments()
                decision_detail = f"Fetched live consultation fee schedule for all {len(depts)} departments."
                fee_list = " | ".join(
                    f"{d['name']}: {'Free Triage' if d['consultation_fee'] == 0 else '₹' + str(d['consultation_fee'])}"
                    for d in depts
                )
                reply = (
                    f"Consultation Fees by Department — {fee_list}. "
                    f"Cashless health insurance desk is on the Ground Floor (East Wing)."
                )
                suggested_tab = "booking"
                action_detail = "Displayed live hospital-wide doctor consultation fee schedule."
            else:
                decision_detail = "Matched query against verified hospital policy & facility knowledge base."
                reply = (
                    "Hospital Info: Standard OPD hours are 08:00 AM – 08:00 PM (Emergency & Pharmacy open 24/7). "
                    "Consultation fees range from ₹400 (General Medicine) to ₹850 (Neurology). "
                    "Cashless health insurance desk is on the Ground Floor next to East Wing. "
                    "24/7 Ambulance Helpline: 108 / +91-80-2200-1080."
                )
                suggested_tab = "wayfinding"
                action_detail = "Delivered verified hospital FAQ details."

        elapsed_ms = round((time.perf_counter() - start_time) * 1000, 2)
        database.log_interaction(cleaned_query, intent, confidence, elapsed_ms)

        stage_3 = {"stage": "03 Decision", "detail": decision_detail}
        stage_4 = {"stage": "04 Action", "detail": f"{action_detail} ({elapsed_ms} ms)"}
        corr_word = "correction" if self.feedback_samples == 1 else "corrections"
        stage_5 = {
            "stage": "05 Feedback",
            "detail": (
                f"Ready for verification (model trained on {self.training_samples} samples, "
                f"{self.feedback_samples} verified {corr_word})."
            ),
        }

        return {
            "query": cleaned_query,
            "reply": reply,
            "intent": intent,
            "intent_label": INTENT_LABELS.get(intent, intent),
            "confidence": confidence,
            "response_time_ms": elapsed_ms,
            "suggested_tab": suggested_tab,
            "department": dept_info,
            "slots": open_slots[:4],
            "cycle": [stage_1, stage_2, stage_3, stage_4, stage_5],
        }

    def record_feedback(self, user_query, predicted_intent, corrected_intent):
        cleaned = str(user_query or "").strip()[:500]
        if not cleaned:
            return False, "Cannot save feedback for an empty query."
        if corrected_intent not in INTENT_LABELS:
            return False, "Invalid intent label."
        database.save_feedback(cleaned, predicted_intent, corrected_intent)
        self.train()
        corr_word = "correction" if self.feedback_samples == 1 else "corrections"
        return True, (
            f"Feedback saved! Agent retrained with {self.feedback_samples} verified "
            f"{corr_word} ({self.training_samples} total training samples)."
        )
