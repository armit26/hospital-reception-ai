import re
import time
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline

import database

# Supported intents for both classification and the Feedback correction dropdown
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

# Base training corpus for the NLP intent classifier
BASE_TRAINING_DATA = [
    # Greeting
    ("hi", "greeting"),
    ("hello", "greeting"),
    ("hey there", "greeting"),
    ("good morning", "greeting"),
    ("good afternoon", "greeting"),
    ("good evening", "greeting"),
    ("namaste", "greeting"),
    ("hello reception", "greeting"),

    # Emergency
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

    # Symptom triage
    ("i have high fever and body ache", "symptom_triage"),
    ("cough cold sore throat since two days", "symptom_triage"),
    ("my knee hurts after falling joint pain", "symptom_triage"),
    ("i fell down the stairs and hurt my leg", "symptom_triage"),
    ("twisted my ankle while walking swollen foot", "symptom_triage"),
    ("back pain and shoulder fracture check", "symptom_triage"),
    ("i think my arm or wrist is broken", "symptom_triage"),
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

    # Book appointment
    ("i want to book an appointment", "book_appointment"),
    ("schedule a doctor visit today", "book_appointment"),
    ("check available slots for cardiology", "book_appointment"),
    ("can i get an appointment with ortho doctor", "book_appointment"),
    ("book slot for general medicine", "book_appointment"),
    ("any free time slots for ent today", "book_appointment"),
    ("need a token for dermatology consultation", "book_appointment"),
    ("reserve appointment for pediatrics", "book_appointment"),

    # Wayfinding
    ("where is cardiology department", "wayfinding"),
    ("directions to orthopedics room", "wayfinding"),
    ("how do i get to pediatrics floor", "wayfinding"),
    ("which floor is neurology on", "wayfinding"),
    ("locate ent wing and room number", "wayfinding"),
    ("guide me to dermatology clinic", "wayfinding"),
    ("where is general medicine opd", "wayfinding"),
    ("route to pharmacy and reception", "wayfinding"),

    # Doctor info
    ("who are the doctors in cardiology", "doctor_info"),
    ("list all available doctors", "doctor_info"),
    ("is dr ananya rao available", "doctor_info"),
    ("which doctor handles neurology", "doctor_info"),
    ("show me pediatricians on duty", "doctor_info"),
    ("doctor details and room numbers", "doctor_info"),

    # Token status
    ("check my token status GEN-001", "token_status"),
    ("what is the current waiting time", "token_status"),
    ("how long is the queue in cardiology", "token_status"),
    ("my token number is CAR-001", "token_status"),
    ("show live queue status", "token_status"),
    ("wait time for orthopedics", "token_status"),

    # Hospital FAQ
    ("what are the hospital visiting hours", "hospital_faq"),
    ("how much is the consultation fee", "hospital_faq"),
    ("is pharmacy open 24 hours", "hospital_faq"),
    ("do you accept health insurance", "hospital_faq"),
    ("where is parking and ambulance contact", "hospital_faq"),
    ("what are opd timings and fees", "hospital_faq"),

    # Register patient
    ("i am a new patient how to register", "register_patient"),
    ("register me at reception", "register_patient"),
    ("create patient id card", "register_patient"),
    ("first time visit onboarding form", "register_patient"),
    ("need to sign up as a patient", "register_patient"),
]

# Keyword map for routing symptoms and names to hospital departments
DEPARTMENT_KEYWORDS = {
    "Emergency & Trauma": [
        "emergency", "trauma", "accident", "bleeding", "unconscious",
        "fainted", "collapsed", "heart attack", "stroke", "cannot breathe",
        "can't breathe", "breathing trouble", "severe chest pain", "burn",
        "head injury", "urgent",
    ],
    "Cardiology": [
        "cardiology", "cardiologist", "heart", "chest", "blood pressure",
        "bp", "palpitation", "ecg", "cardiac",
    ],
    "Orthopedics": [
        "orthopedic", "orthopedics", "ortho", "bone", "fracture", "broken",
        "joint", "knee", "back pain", "spine", "shoulder", "sprain", "x-ray",
        "fell", "fall", "falling", "stairs", "slipped", "ankle", "wrist",
        "leg", "arm", "twisted", "swollen", "injury", "injured",
    ],
    "Pediatrics": [
        "pediatric", "pediatrics", "pediatrician", "child", "baby",
        "infant", "kid", "toddler", "vaccination",
    ],
    "Dermatology": [
        "dermatology", "dermatologist", "skin", "rash", "itch", "itching",
        "allergy", "acne", "hair", "eczema", "spots",
    ],
    "ENT": [
        "ent", "ear", "nose", "throat", "sinus", "hearing", "tonsil", "voice",
    ],
    "Neurology": [
        "neurology", "neurologist", "neuro", "migraine", "headache",
        "seizure", "dizzy", "dizziness", "nerve", "numbness", "brain",
    ],
    "General Medicine": [
        "general medicine", "general", "fever", "cold", "cough", "flu",
        "body ache", "weakness", "stomach", "vomit", "vomiting", "nausea",
        "infection", "checkup", "opd",
    ],
}

EMERGENCY_TRIGGERS = [
    "heart attack", "heavy bleeding", "unconscious", "fainted", "collapsed",
    "cannot breathe", "can't breathe", "stroke", "severe chest pain",
    "head injury", "accident", "trauma", "emergency",
]


class HospitalReceptionAgent:
    def __init__(self):
        self.pipeline = None
        self.training_samples = 0
        self.feedback_samples = 0
        self.train()

    def train(self):
        """Train (or retrain) the NLP intent classifier using base data + verified feedback."""
        texts = [text for text, _ in BASE_TRAINING_DATA]
        labels = [label for _, label in BASE_TRAINING_DATA]

        feedback_rows = database.get_all_feedback()
        self.feedback_samples = len(feedback_rows)

        # Upweight verified human feedback so corrections take effect immediately
        for row in feedback_rows:
            for _ in range(6):
                texts.append(row["user_query"])
                labels.append(row["corrected_intent"])

        self.pipeline = Pipeline(
            [
                ("tfidf", TfidfVectorizer(ngram_range=(1, 2), lowercase=True)),
                ("clf", LogisticRegression(max_iter=1000, C=4.0)),
            ]
        )
        self.pipeline.fit(texts, labels)
        self.training_samples = len(texts)

    def _detect_department(self, text_lower):
        for dept_name, keywords in DEPARTMENT_KEYWORDS.items():
            for kw in keywords:
                if kw in text_lower:
                    return dept_name
        return None

    def _extract_token(self, text):
        match = re.search(r"\b([A-Za-z]{3}-\d{3})\b", text)
        return match.group(1).upper() if match else None

    def _predict_intent(self, text):
        text_lower = text.lower().strip()

        # High-priority deterministic overrides (safety + exact token codes)
        if any(trigger in text_lower for trigger in EMERGENCY_TRIGGERS):
            return "emergency", 0.99

        if self._extract_token(text):
            return "token_status", 0.98

        probs = self.pipeline.predict_proba([text_lower])[0]
        classes = self.pipeline.classes_
        best_idx = int(probs.argmax())
        intent = str(classes[best_idx])
        confidence = round(float(probs[best_idx]), 2)

        # If ML confidence is low but a clinical department/injury keyword matched, route smartly
        if confidence < 0.35:
            dept = self._detect_department(text_lower)
            if dept == "Emergency & Trauma":
                return "emergency", 0.85
            if dept:
                return "symptom_triage", 0.72

        return intent, confidence

    def process_query(self, raw_query, sensor_type="text"):
        """Execute the 5-Stage AI Operational Cycle: Input -> Processing -> Decision -> Action -> Feedback."""
        start_time = time.perf_counter()
        cleaned_query = raw_query.strip()

        if not cleaned_query:
            return {
                "reply": "Please type or speak your request so I can assist you.",
                "intent": "greeting",
                "confidence": 1.0,
                "suggested_tab": None,
                "department": None,
                "slots": [],
                "cycle": [],
            }

        # STAGE 1: INPUT (Perceive)
        stage_1 = {
            "stage": "01 Input",
            "detail": f"Captured via {sensor_type} sensor: \"{cleaned_query}\"",
        }

        # STAGE 2: PROCESSING (Understand)
        intent, confidence = self._predict_intent(cleaned_query)
        detected_dept_name = self._detect_department(cleaned_query.lower())
        detected_token = self._extract_token(cleaned_query)

        entities = []
        if detected_dept_name:
            entities.append(f"Department={detected_dept_name}")
        if detected_token:
            entities.append(f"Token={detected_token}")

        stage_2 = {
            "stage": "02 Processing",
            "detail": (
                f"Classified intent as '{intent}' ({int(confidence * 100)}% confidence)"
                + (f" | Entities: {', '.join(entities)}" if entities else "")
            ),
        }

        # STAGE 3 & 4: DECISION (Check live DB) & ACTION (Formulate response + UI trigger)
        reply = ""
        suggested_tab = None
        dept_info = None
        open_slots = []
        decision_detail = ""
        action_detail = ""

        if confidence < 0.25 and not detected_dept_name and not detected_token:
            decision_detail = "Confidence below 25% threshold with no clear entity; avoided guessing."
            reply = (
                "I'm not fully sure how to route that request yet. Could you share your symptoms "
                "(e.g., fever, leg injury, chest pain), the department you need, or whether you want "
                "to book a slot or find directions? You can also tag the correct category in Stage 5 Feedback so I learn this phrase."
            )
            action_detail = "Requested clarification and invited Stage 5 feedback training."

        elif intent == "greeting":
            decision_detail = "No database lock needed; ready to route patient to reception modules."
            reply = (
                "Welcome to Hospital Reception Assistant AI. I can help you register as a patient, "
                "route symptoms to the right department, book a live doctor slot, check queue wait times, "
                "or guide you to any wing. How can I help you today?"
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
                f"Note: This is reception routing only, not a medical diagnosis. "
                f"You can switch to Smart Booking to lock a slot right away."
            )
            suggested_tab = "booking"
            action_detail = f"Recommended {dept_info['name']} and surfaced {min(len(open_slots), 4)} open slots."

        elif intent == "book_appointment":
            if detected_dept_name:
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
                        f"Open the Smart Booking tab to confirm your slot and get an instant queue token."
                    )
                else:
                    reply = f"All slots in {dept_info['name']} are currently booked. Please check another department or desk."
            else:
                all_open = database.get_available_slots()
                open_slots = all_open[:6]
                decision_detail = f"Checked hospital-wide schedule: {len(all_open)} total open slots across 8 departments."
                reply = (
                    f"There are {len(all_open)} open doctor slots across our departments right now. "
                    f"Tell me your symptoms or preferred department (e.g., Cardiology, General Medicine, Orthopedics), "
                    f"or open the Smart Booking tab to pick a doctor and time."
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
                reply = f"Here is our hospital directory: {floors}. Ask for any specific department for step-by-step directions."
            suggested_tab = "wayfinding"
            action_detail = "Rendered turn-by-turn wayfinding guidance."

        elif intent == "doctor_info":
            if detected_dept_name:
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
                reply = f"We currently have {len(docs)} doctors on duty, including: {doc_list}. Ask about a specific department to see exact slots."
            suggested_tab = "booking"
            action_detail = "Displayed verified doctor roster and room assignments."

        elif intent == "token_status":
            if detected_token:
                appt = database.get_appointment_by_token(detected_token)
                decision_detail = f"Looked up token {detected_token} in appointments table."
                if appt:
                    reply = (
                        f"Token {appt['token_number']} is {appt['status']} for {appt['patient_name']} "
                        f"with {appt['doctor_name']} ({appt['department_name']}) at {appt['slot_time']}. "
                        f"Please proceed to {appt['floor']}, {appt['wing']}, Room {appt['room_no']}."
                    )
                else:
                    reply = f"I could not find token {detected_token}. Please verify the token format (e.g., GEN-001) or check the Queue Board."
            else:
                queue = database.get_queue_summary()
                decision_detail = "Computed real-time wait estimates across all departments."
                summary_text = "; ".join(
                    f"{q['department_name']}: ~{q['est_wait_mins']} min ({q['active_tokens']} waiting)"
                    for q in queue[:4]
                )
                reply = f"Live queue snapshot — {summary_text}. Check the Live Queue & Metrics tab for every department."
            suggested_tab = "dashboard"
            action_detail = "Returned live token lookup / wait-time metrics."

        elif intent == "register_patient":
            decision_detail = "Verified digital onboarding requirements (Name, Age, Gender, Phone, Blood Group)."
            reply = (
                "You can register in under 30 seconds using the Fast Registration tab. "
                "Enter your full name, age, gender, 10-digit phone number, blood group, and emergency contact "
                "to get an instant digital Patient ID (PAT-XXXX)."
            )
            suggested_tab = "register"
            action_detail = "Guided patient to Fast Registration form."

        else:  # hospital_faq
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
        stage_5 = {
            "stage": "05 Feedback",
            "detail": (
                f"Ready for user verification (model trained on {self.training_samples} samples, "
                f"{self.feedback_samples} verified corrections)."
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
        """Stage 5 Feedback: persist verified correction and immediately retrain the ML model."""
        if corrected_intent not in INTENT_LABELS:
            return False, "Invalid intent label."
        database.save_feedback(user_query, predicted_intent, corrected_intent)
        self.train()
        return True, (
            f"Feedback saved! Agent retrained with {self.feedback_samples} verified "
            f"correction(s) ({self.training_samples} total training samples)."
        )


if __name__ == "__main__":
    database.init_db()
    agent = HospitalReceptionAgent()

    test_queries = [
        "I fell down the stairs",
        "I have a migraine and feel dizzy",
        "Where is the cardiology department?",
        "Severe chest pain and cannot breathe!",
        "random gibberish xyz",
    ]

    for q in test_queries:
        res = agent.process_query(q)
        print(f"\nQuery: {q}")
        print(f"Intent: {res['intent']} (confidence: {res['confidence']})")
        print(f"Reply: {res['reply']}")
