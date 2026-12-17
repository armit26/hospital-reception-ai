# Hospital Reception Assistant AI

A local web application for hospital reception desks built with Flask, SQLite, and scikit-learn. It follows the PEAS architecture (Performance, Environment, Actuators, Sensors) and a 5-stage operational cycle (Input, Processing, Decision, Action, and Feedback).

## Features

- **Query and Voice Assistant:** Classifies patient requests using TF-IDF and Logistic Regression. Routes symptoms to the right department (with pediatric priority and emergency alerts), answers live consultation fee questions from SQLite, and supports single-shot browser voice input with optional spoken replies.
- **5-Stage Live Trace and Feedback Retraining:** Shows each step of the decision cycle as a query runs. Users or staff can correct a misclassified query and retrain the model immediately.
- **Fast Patient Check-In:** Validated registration form with live 3D pass preview, explicit consent check, duplicate phone protection, distinct emergency contact validation, and automatic `PAT-XXXX` ID generation.
- **Conflict-Free Slot Booking:** Uses atomic SQLite locks so two patients cannot book the same slot, and one patient cannot book two doctors at the same time. Generates department queue tokens and printable OPD visit slips with QR codes and directions.
- **Interactive Floor Map:** Clickable SVG hospital blueprint with dedicated corridors, animated walking paths from Main Reception, elevator highlights, and a 3-step turn guide.
- **Live Queue and Metrics Board:** Displays department wait times, open slot counts, token lookup, and PEAS status.

## Privacy and Staff Mode

The kiosk opens in **Public Privacy Mode** by default:

- Other patients' records are never listed on public screens.
- Patient lookups and the public queue board mask personal details.
- Patients can permanently delete their own record and release booked slots using the **Right to Erasure** drawer by verifying both their Patient ID and registered mobile number.
- The **Wipe** button clears the current visitor's form inputs, pass preview, chat history, voice playback, and print buffer from the screen.

**Staff Mode** gives reception staff access to the full patient directory, booking cancellations, and record deletion behind a PIN-protected `HttpOnly` session.

## Tech Stack

- **Backend:** Python 3.10+, Flask, SQLite (WAL mode)
- **Machine Learning:** scikit-learn (`TfidfVectorizer` and `LogisticRegression`)
- **Frontend:** HTML, CSS, Vanilla JavaScript, Web Speech API (`SpeechRecognition` and `SpeechSynthesis`)

## Project Structure

```text
hospital-reception-ai/
├── app.py                # Flask routes, PIN session auth, security headers
├── ai_agent.py           # NLP intent classifier, 5-stage loop, feedback retraining
├── database.py           # SQLite tables, atomic slot locking, masking, erasure
├── test_app.py           # 15 unit, privacy, PIN, and 50-patient stress tests
├── requirements.txt      # Python package list
├── templates/
│   └── index.html        # Main kiosk interface
└── static/
    ├── style.css         # Light/Dark themes and print layout
    └── app.js            # UI logic, single-shot voice input, floor map routes
```

## Prerequisites

- **Python 3.10 or newer** (Windows users: check **"Add python.exe to PATH"** during installation)
- **Git** installed on your system
- **Chrome, Edge, or Safari** (recommended for browser voice input)

## How to Clone and Run on Your Device

### macOS and Linux (Terminal / zsh / bash)

```bash
# 1. Clone the GitHub repository to your computer
git clone [https://github.com/armit26/hospital-reception-ai.git](https://github.com/armit26/hospital-reception-ai.git)

# 2. Move into the project folder
cd hospital-reception-ai

# 3. Create an isolated Python virtual environment
python3 -m venv .venv

# 4. Activate the virtual environment
source .venv/bin/activate

# 5. Install all required Python libraries
pip install -r requirements.txt

# 6. Start the web server (uses default local PIN: 1234)
python app.py

# Optional: Start with your own custom Staff PIN instead of 1234
# STAFF_PIN=5678 python app.py

# Optional: Use a different port if 5001 is busy
# PORT=5002 python app.py
```

### Windows (PowerShell)

```powershell
# 1. Clone the GitHub repository to your computer
git clone [https://github.com/armit26/hospital-reception-ai.git](https://github.com/armit26/hospital-reception-ai.git)

# 2. Move into the project folder
cd hospital-reception-ai

# 3. Create an isolated Python virtual environment
python -m venv .venv

# 4. Activate the virtual environment
# (If PowerShell blocks scripts, run once: Set-ExecutionPolicy -Scope CurrentUser RemoteSigned)
.\.venv\Scripts\Activate.ps1

# 5. Install all required Python libraries
pip install -r requirements.txt

# 6. Start the web server (uses default local PIN: 1234)
python app.py

# Optional: Start with your own custom Staff PIN instead of 1234
# $env:STAFF_PIN="5678"; python app.py

# Optional: Use a different port if 5001 is busy
# $env:PORT="5002"; python app.py
```

### Windows (Command Prompt / CMD)

```bat
:: 1. Clone the GitHub repository to your computer
git clone [https://github.com/armit26/hospital-reception-ai.git](https://github.com/armit26/hospital-reception-ai.git)

:: 2. Move into the project folder
cd hospital-reception-ai

:: 3. Create and activate the virtual environment
python -m venv .venv
.venv\Scripts\activate.bat

:: 4. Install all required Python libraries
pip install -r requirements.txt

:: 5. Start the web server (uses default local PIN: 1234)
python app.py

:: Optional: Start with your own custom Staff PIN instead of 1234
:: set STAFF_PIN=5678 && python app.py
```

### Open the App

Once the server starts, open your browser and go to:

```text
[http://127.0.0.1:5001](http://127.0.0.1:5001)
```

Press `Ctrl + C` in the terminal whenever you want to stop the server.

## Run the Automated Test Suite

With your virtual environment activated, run:

```bash
# Runs all 15 unit, security, privacy, custom PIN, and 50-patient stress tests
python test_app.py
```