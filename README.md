# Hospital Reception Assistant AI

A local web app for hospital reception desks built with Flask, SQLite, and scikit-learn. It follows the PEAS architecture (Performance, Environment, Actuators, Sensors) and a 5-stage operational cycle (Input, Processing, Decision, Action, and Feedback).

## Features

- **Query and Voice Assistant:** Classifies patient requests using TF-IDF and Logistic Regression. Routes symptoms to the right department (with pediatric priority and emergency alerts), answers live consultation fee questions from the database, and supports single-shot browser voice input with optional spoken replies.
- **5-Stage Live Trace and Feedback Retraining:** Shows each step of the decision cycle as a query runs. Users or staff can correct a misclassified query and retrain the model right away.
- **Fast Patient Check-In:** Validated registration form with live pass preview, explicit consent checkbox, duplicate phone protection, and automatic `PAT-XXXX` ID generation.
- **Conflict-Free Slot Booking:** Uses atomic SQLite locks so two patients cannot book the same slot, and one patient cannot book two doctors at the exact same time. Generates department queue tokens and printable OPD visit slips with QR codes and directions.
- **Interactive Floor Map:** Clickable SVG hospital blueprint with dedicated corridors, animated walking paths from Main Reception, elevator highlights, and a 3-step turn guide.
- **Live Queue and Metrics Board:** Displays department wait times, open slot counts, token lookup, and PEAS status.

## Privacy and Staff Mode

The kiosk opens in **Public Privacy Mode** by default:

- Other patients' records are never listed on public screens.
- Patient lookups and the public queue board mask personal details.
- Patients can permanently delete their own record and release booked slots using the **Right to Erasure** drawer by verifying both their Patient ID and registered mobile number.
- The **Wipe** button clears the current visitor's form inputs, pass preview, and chat history from the screen.

**Staff Mode** gives reception staff access to the full patient directory, booking cancellations, and record deletion behind a PIN-protected `HttpOnly` session.

### Setting the Staff PIN

Set your own PIN with the `STAFF_PIN` environment variable before starting the app:

```bash
STAFF_PIN=5678 python app.py
```

If `STAFF_PIN` is not provided, it defaults to `1234` for local development and testing.

## Tech Stack

- **Backend:** Python, Flask, SQLite (WAL mode)
- **Machine Learning:** scikit-learn (`TfidfVectorizer` and `LogisticRegression`)
- **Frontend:** HTML, CSS, Vanilla JavaScript, Web Speech API (`SpeechRecognition` and `SpeechSynthesis`)

## Project Structure

```text
hospital-reception-ai/
├── app.py                # Flask routes, PIN session auth, security headers
├── ai_agent.py           # NLP intent classifier, 5-stage loop, feedback retraining
├── database.py           # SQLite tables, atomic slot locking, masking, erasure
├── test_app.py           # 13 unit, privacy, and 50-patient stress tests
├── requirements.txt      # Python package list
├── templates/
│   └── index.html        # Main kiosk interface
└── static/
    ├── style.css         # Light/Dark themes and print layout
    └── app.js            # UI logic, single-shot voice input, floor map routes
```

## Run Locally

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Open `http://127.0.0.1:5001` in Chrome or Safari.

To run with a custom Staff PIN:

```bash
STAFF_PIN=4829 python app.py
```

## Run Tests

```bash
python test_app.py
```

This runs 13 automated tests covering intent routing, live consultation fees, privacy masking, self-erasure, staff authentication, double-booking prevention, time-overlap checks, and a 50-patient end-to-end simulation.