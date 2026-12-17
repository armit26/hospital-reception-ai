import gc
import tempfile
import unittest
from pathlib import Path

import database
import app as flask_app


class HospitalReceptionTestSuite(unittest.TestCase):
    def setUp(self):
        self.tmp_dir = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        database.DB_PATH = Path(self.tmp_dir.name) / "test_hospital.db"
        database.init_db()
        flask_app.agent = flask_app.HospitalReceptionAgent()
        flask_app.STAFF_PIN = "1234"
        flask_app.app.config["TESTING"] = True
        self.client = flask_app.app.test_client()

    def tearDown(self):
        gc.collect()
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


    def test_13_fifty_patient_end_to_end_simulation(self):
        # 1. Verify same mobile & emergency contact is rejected
        same_num = self.client.post(
            "/api/patients",
            json={
                "full_name": "Solo Visitor",
                "age": 24,
                "gender": "Male",
                "phone": "9876500001",
                "blood_group": "O+",
                "emergency_contact": "9876500001",
                "consent": True,
            },
        )
        self.assertEqual(same_num.status_code, 400)

        # 2. Verify pediatric priority & fracture triage fixes
        ped1 = self.client.post("/api/chat", json={"query": "my 3 year old baby has fever and cough"}).get_json()
        self.assertEqual(ped1["intent"], "symptom_triage")
        self.assertEqual(ped1["department"]["name"], "Pediatrics")

        ped2 = self.client.post("/api/chat", json={"query": "my toddler is crying with ear pain"}).get_json()
        self.assertEqual(ped2["intent"], "symptom_triage")
        self.assertEqual(ped2["department"]["name"], "Pediatrics")

        xray = self.client.post("/api/chat", json={"query": "need x-ray for possible wrist fracture"}).get_json()
        self.assertEqual(xray["intent"], "symptom_triage")
        self.assertEqual(xray["department"]["name"], "Orthopedics")

        # 3. Register 50 unique patients & book 50 appointments across departments
        codes = []
        for i in range(1, 51):
            r = self._register(
                f"Sim Patient {chr(65 + (i % 26))}",
                f"98765{10000 + i}",
                age=(i * 2) % 95,
                gender=["Male", "Female", "Other"][i % 3],
                blood=["A+", "B+", "O+", "AB+", "O-"][i % 5],
            )
            self.assertEqual(r.status_code, 200, f"Failed patient {i}: {r.get_json()}")
            codes.append((r.get_json()["patient"]["patient_code"], f"98765{10000 + i}"))

        # 4. Verify same-patient time-overlap guard (cannot hold two 09:30 AM bookings at once)
        gen_slots = self.client.get("/api/slots?department_id=1").get_json()["slots"]
        car_slots = self.client.get("/api/slots?department_id=2").get_json()["slots"]
        s_gen_930 = next(s for s in gen_slots if s["slot_time"] == "09:30 AM")
        s_car_930 = next(s for s in car_slots if s["slot_time"] == "09:30 AM")

        self.assertEqual(
            self.client.post("/api/appointments", json={"patient_identifier": codes[0][0], "slot_id": s_gen_930["slot_id"]}).status_code,
            200,
        )
        overlap = self.client.post("/api/appointments", json={"patient_identifier": codes[0][0], "slot_id": s_car_930["slot_id"]})
        self.assertEqual(overlap.status_code, 409)
        self.assertIn("09:30 AM", overlap.get_json()["error"])

        # 5. Book remaining 49 patients into open slots
        open_slots = self.client.get("/api/slots").get_json()["slots"]
        booked_tokens = []
        for idx in range(1, 50):
            b = self.client.post(
                "/api/appointments",
                json={"patient_identifier": codes[idx][0], "slot_id": open_slots[idx - 1]["slot_id"], "symptoms": f"Visit {idx}"},
            )
            self.assertEqual(b.status_code, 200)
            booked_tokens.append(b.get_json()["receipt"]["token_number"])

        # 6. Self-erase 5 patients & Staff-cancel 5 bookings, then check slot conservation == 85
        for code, phone in codes[45:]:
            self.assertEqual(self.client.post("/api/patients/erase", json={"patient_code": code, "phone": phone}).status_code, 200)

        self.client.post("/api/staff/login", json={"pin": "1234"})
        for tok in booked_tokens[:5]:
            self.assertEqual(self.client.post(f"/api/appointments/{tok}/cancel").status_code, 200)

        dash = self.client.get("/api/metrics").get_json()
        self.assertEqual(dash["metrics"]["total_patients"], 45)
        self.assertEqual(dash["metrics"]["total_bookings"], 40)
        self.assertEqual(dash["metrics"]["open_slots"], 45)
        self.assertEqual(dash["metrics"]["open_slots"] + dash["metrics"]["total_bookings"], 85)
        # Verify staff view returns all 45 patients (not truncated)
        self.assertEqual(len(dash["recent_patients"]), 45)


    def test_14_custom_staff_pin_and_verified_feedback_override(self):
        # Verify custom STAFF_PIN rejects default 1234 and accepts configured PIN
        flask_app.STAFF_PIN = "7890"
        self.assertEqual(self.client.post("/api/staff/login", json={"pin": "1234"}).status_code, 401)
        self.assertEqual(self.client.post("/api/staff/login", json={"pin": "7890"}).status_code, 200)

        # Verify Stage 5 feedback overrides non-emergency deterministic cues
        q = "pharmacy counter directions"
        fb = self.client.post(
            "/api/feedback",
            json={"user_query": q, "predicted_intent": "hospital_faq", "corrected_intent": "wayfinding"},
        )
        self.assertEqual(fb.status_code, 200)
        after = self.client.post("/api/chat", json={"query": q}).get_json()
        self.assertEqual(after["intent"], "wayfinding")
        self.assertGreaterEqual(after["confidence"], 0.90)


    def test_15_final_hardening_edge_cases(self):
        # Punctuation-only names must be rejected
        self.assertEqual(self._register("...", "9876543210").status_code, 400)
        self.assertEqual(self._register("---", "9876543210").status_code, 400)

        # Missing consent field must be rejected (strict boolean True required)
        missing_consent = self.client.post(
            "/api/patients",
            json={
                "full_name": "Aarav Sharma",
                "age": 22,
                "gender": "Male",
                "phone": "9876543210",
                "blood_group": "O+",
                "emergency_contact": "9123456789",
            },
        )
        self.assertEqual(missing_consent.status_code, 400)

        # Re-correcting feedback for same query updates in place (no duplicate conflicting rows)
        self.client.post(
            "/api/feedback",
            json={"user_query": "custom check desk", "predicted_intent": "hospital_faq", "corrected_intent": "wayfinding"},
        )
        fb2 = self.client.post(
            "/api/feedback",
            json={"user_query": "custom check desk", "predicted_intent": "wayfinding", "corrected_intent": "register_patient"},
        ).get_json()
        matching = [r for r in fb2["feedback_history"] if r["user_query"].lower() == "custom check desk"]
        self.assertEqual(len(matching), 1)
        self.assertEqual(matching[0]["corrected_intent"], "register_patient")

        # Short timings query routes cleanly while "fever for 2 hours" still routes to symptoms
        timings = self.client.post("/api/chat", json={"query": "timings?"}).get_json()
        self.assertEqual(timings["intent"], "hospital_faq")
        fever_hrs = self.client.post("/api/chat", json={"query": "I have had fever for 2 hours"}).get_json()
        self.assertEqual(fever_hrs["intent"], "symptom_triage")
        park = self.client.post("/api/chat", json={"query": "where can i park my car?"}).get_json()
        self.assertEqual(park["intent"], "hospital_faq")
        newborn = self._register("Baby Aarohi", "9876599999", age=0, gender="Female", blood="Unknown")
        self.assertEqual(newborn.status_code, 200)


if __name__ == "__main__":
    unittest.main(verbosity=2, warnings="ignore")
