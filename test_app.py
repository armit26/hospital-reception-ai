import tempfile
import unittest
from pathlib import Path

import database
import app as flask_app


class HospitalReceptionTestSuite(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory()
        database.DB_PATH = Path(self.tmp_dir.name) / "test_hospital.db"
        database.init_db()
        flask_app.agent = flask_app.HospitalReceptionAgent()
        flask_app.app.config["TESTING"] = True
        self.client = flask_app.app.test_client()

    def tearDown(self):
        self.tmp_dir.cleanup()

    def _register(self, name, phone, age=22, gender="Male", blood="O+", consent=True):
        return self.client.post(
            "/api/patients",
            json={
                "full_name": name,
                "age": age,
                "gender": gender,
                "phone": phone,
                "blood_group": blood,
                "emergency_contact": "9123456789",
                "consent": consent,
            },
        )

    def test_01_bootstrap_and_security_headers(self):
        res = self.client.get("/api/bootstrap")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.headers.get("X-Content-Type-Options"), "nosniff")
        self.assertEqual(res.headers.get("X-Frame-Options"), "DENY")
        data = res.get_json()
        self.assertFalse(data["is_staff"])
        self.assertEqual(data["recent_patients"], [])
        self.assertEqual(len(data["departments"]), 8)
        self.assertEqual(len(data["doctors"]), 10)
        self.assertEqual(len(data["slots"]), 85)

    def test_02_word_boundary_and_fragment_guards(self):
        res = self.client.post("/api/chat", json={"query": "I want to book an appointment"}).get_json()
        self.assertEqual(res["intent"], "book_appointment")
        self.assertIsNone(res["department"])

        res2 = self.client.post("/api/chat", json={"query": "I have hair fall and skin rash"}).get_json()
        self.assertEqual(res2["intent"], "symptom_triage")
        self.assertEqual(res2["department"]["name"], "Dermatology")

        for frag in ["From", "From the", "From the main", "I have"]:
            r = self.client.post("/api/chat", json={"query": frag}).get_json()
            self.assertEqual(r["confidence"], 0.0)
            self.assertIsNone(r["department"])

    def test_03_injury_wayfinding_doctor_and_emergency(self):
        cases = [
            ("I fell down the stairs", "symptom_triage", "Orthopedics"),
            ("Where is cardiology", "wayfinding", "Cardiology"),
            ("Is Dr. Ananya Rao available?", "doctor_info", "General Medicine"),
            ("Severe chest pain and cannot breathe!", "emergency", "Emergency & Trauma"),
        ]
        for query, exp_intent, exp_dept in cases:
            res = self.client.post("/api/chat", json={"query": query}).get_json()
            self.assertEqual(res["intent"], exp_intent)
            self.assertEqual(res["department"]["name"], exp_dept)

    def test_04_oov_guard_and_stage5_feedback_retraining(self):
        weird = "flurbledorf zxqwerty"
        res = self.client.post("/api/chat", json={"query": weird}).get_json()
        self.assertEqual(res["confidence"], 0.0)

        fb = self.client.post(
            "/api/feedback",
            json={"user_query": weird, "predicted_intent": res["intent"], "corrected_intent": "wayfinding"},
        )
        self.assertEqual(fb.status_code, 200)

        after = self.client.post("/api/chat", json={"query": weird}).get_json()
        self.assertEqual(after["intent"], "wayfinding")
        self.assertGreaterEqual(after["confidence"], 0.45)

    def test_05_registration_validation_and_adversarial_inputs(self):
        self.assertEqual(self._register("<script>alert(1)</script>", "9876543210").status_code, 400)
        self.assertEqual(self._register("Aarav Sharma", "9876543210", age=True).status_code, 400)
        self.assertEqual(self._register("Aarav Sharma", "9876543210", age="22.5").status_code, 400)
        self.assertEqual(self._register("Aarav Sharma", "9876543210", age=-5).status_code, 400)
        self.assertEqual(self._register("Aarav Sharma", "0000000000").status_code, 400)
        self.assertEqual(self._register("Aarav Sharma", "9876543210", consent=False).status_code, 400)

        self.assertEqual(self.client.post("/api/chat", data="not-json", content_type="application/json").status_code, 200)
        self.assertEqual(self.client.post("/api/chat", json={"query": ["bad"]}).status_code, 400)
        self.assertEqual(self.client.post("/api/chat", json={"query": "x" * 501}).status_code, 400)
        self.assertEqual(self.client.post("/api/appointments", json={"patient_identifier": "PAT-1001", "slot_id": True}).status_code, 400)

        ok = self._register("Aarav Sharma", "9876543210")
        self.assertEqual(ok.status_code, 200)
        self.assertEqual(ok.get_json()["patient"]["patient_code"], "PAT-1001")

    def test_06_public_privacy_zero_pii_leak_and_masking(self):
        self._register("Aarav Sharma", "9876546697")
        slots = self.client.get("/api/slots?department_id=1").get_json()["slots"]
        self.client.post(
            "/api/appointments",
            json={"patient_identifier": "PAT-1001", "slot_id": slots[0]["slot_id"], "symptoms": "Fever"},
        )

        boot = self.client.get("/api/bootstrap").get_json()
        self.assertEqual(boot["recent_patients"], [])
        self.assertNotIn("patient_name", boot["recent_appointments"][0])

        lookup = self.client.get("/api/patients/lookup?q=PAT-1001").get_json()
        self.assertTrue(lookup["masked"])
        self.assertNotIn("Aarav", lookup["patient"]["full_name"])

        tok = self.client.get("/api/appointments/GEN-001").get_json()["receipt"]
        self.assertTrue(tok["masked"])

        self.assertEqual(self.client.delete("/api/patients/PAT-1001").status_code, 401)
        self.assertEqual(self.client.post("/api/appointments/GEN-001/cancel").status_code, 401)
        self.assertEqual(self.client.delete("/api/appointments/GEN-001").status_code, 401)
        self.assertEqual(self.client.delete("/api/appointments/cancelled").status_code, 401)

    def test_07_self_erasure_and_staff_delete_release_slots(self):
        self._register("Aarav Sharma", "9876546697")
        self._register("Diya Nair", "9876541111", age=25, gender="Female", blood="A+")

        slots = self.client.get("/api/slots?department_id=1").get_json()["slots"]
        self.client.post("/api/appointments", json={"patient_identifier": "PAT-1001", "slot_id": slots[0]["slot_id"]})
        self.client.post("/api/appointments", json={"patient_identifier": "PAT-1002", "slot_id": slots[1]["slot_id"]})

        self.assertEqual(
            self.client.post("/api/patients/erase", json={"patient_code": "PAT-1001", "phone": "9999999999"}).status_code,
            403,
        )
        self.assertEqual(
            self.client.post("/api/patients/erase", json={"patient_code": "PAT-1001", "phone": "9876546697"}).status_code,
            200,
        )
        self.assertEqual(len(self.client.get("/api/slots?department_id=1").get_json()["slots"]), 17)

        self.assertEqual(self.client.post("/api/staff/login", json={"pin": "1234"}).status_code, 200)
        self.assertEqual(self.client.delete("/api/patients/PAT-1002").status_code, 200)
        self.assertEqual(len(self.client.get("/api/slots?department_id=1").get_json()["slots"]), 18)

    def test_08_delete_cancelled_bulk_clear_and_conflict_lock(self):
        self._register("Aarav Sharma", "9876546697")
        slots = self.client.get("/api/slots?department_id=1").get_json()["slots"]
        self.client.post("/api/appointments", json={"patient_identifier": "PAT-1001", "slot_id": slots[0]["slot_id"]})
        self.assertEqual(
            self.client.post("/api/appointments", json={"patient_identifier": "PAT-1001", "slot_id": slots[0]["slot_id"]}).status_code,
            409,
        )
        self.client.post("/api/appointments", json={"patient_identifier": "PAT-1001", "slot_id": slots[1]["slot_id"]})

        self.client.post("/api/staff/login", json={"pin": "1234"})
        self.assertEqual(self.client.post("/api/appointments/GEN-001/cancel").status_code, 200)
        self.assertEqual(self.client.post("/api/appointments/GEN-002/cancel").status_code, 200)

        del_one = self.client.delete("/api/appointments/GEN-001")
        self.assertEqual(del_one.status_code, 200)
        self.assertEqual(len(del_one.get_json()["recent_appointments"]), 1)

        clear_all = self.client.delete("/api/appointments/cancelled")
        self.assertEqual(clear_all.status_code, 200)
        self.assertEqual(clear_all.get_json()["deleted_count"], 1)
        self.assertEqual(len(clear_all.get_json()["recent_appointments"]), 0)

    def test_09_sql_injection_and_404_json_safety(self):
        sqli = "' OR 1=1; DROP TABLE patients; --"
        r = self.client.post("/api/chat", json={"query": sqli})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(self.client.get("/api/does-not-exist").status_code, 404)
        self.assertEqual(len(database.get_all_departments()), 8)


    def test_10_short_fee_and_department_fee_queries(self):
        for q in ["fees?", "fees for doctor", "doctor consultation charges"]:
            res = self.client.post("/api/chat", json={"query": q}).get_json()
            self.assertEqual(res["intent"], "hospital_faq")
            self.assertIn("₹400", res["reply"])

        cardio_fee = self.client.post("/api/chat", json={"query": "cardiology fee"}).get_json()
        self.assertEqual(cardio_fee["intent"], "hospital_faq")
        self.assertIn("₹800", cardio_fee["reply"])
        self.assertEqual(cardio_fee["department"]["name"], "Cardiology")


    def test_11_duplicate_phone_public_privacy_protection(self):
        self.assertEqual(self._register("Aarav Sharma", "9876546697").status_code, 200)
        # Stranger using Aarav's phone in Public Mode MUST get 409 with zero PII leak
        dup = self._register("Stranger Name", "9876546697")
        self.assertEqual(dup.status_code, 409)
        body = dup.get_json()
        self.assertFalse(body["ok"])
        self.assertNotIn("patient", body)
        self.assertNotIn("Aarav", str(body))

        # Self-erasure on nonexistent PAT code gives uniform message (no enumeration)
        r_missing = self.client.post("/api/patients/erase", json={"patient_code": "PAT-9999", "phone": "9876546697"}).get_json()
        r_wrong = self.client.post("/api/patients/erase", json={"patient_code": "PAT-1001", "phone": "9999999999"}).get_json()
        self.assertEqual(r_missing["error"], r_wrong["error"])

    def test_12_cancel_and_privacy_chat_intents(self):
        c = self.client.post("/api/chat", json={"query": "I want to cancel my appointment"}).get_json()
        self.assertEqual(c["intent"], "token_status")
        self.assertIn("staff", c["reply"].lower())

        p = self.client.post("/api/chat", json={"query": "How do I delete my data?"}).get_json()
        self.assertEqual(p["intent"], "register_patient")
        self.assertIn("erasure", p["reply"].lower())


if __name__ == "__main__":
    unittest.main(verbosity=2, warnings="ignore")
