const state = {
  departments: [],
  doctors: [],
  slots: [],
  intentLabels: {},
  selectedSlotId: null,
  lastQuery: null,
  lastPredictedIntent: null,
  latestReceipt: null,
};

function escapeHtml(str) {
  return String(str ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

function switchTab(tabName) {
  document.querySelectorAll(".nav-btn").forEach((btn) => {
    btn.classList.toggle("active", btn.dataset.tab === tabName);
  });
  document.querySelectorAll(".tab-panel").forEach((panel) => {
    panel.classList.toggle("active", panel.id === `tab-${tabName}`);
  });
  if (tabName === "dashboard") {
    refreshDashboard();
  }
}

// ---------- Bootstrap Initial Hospital Data ----------
async function bootstrap() {
  const res = await fetch("/api/bootstrap");
  const data = await res.json();

  state.departments = data.departments;
  state.doctors = data.doctors;
  state.slots = data.slots;
  state.intentLabels = data.intent_labels;

  populateFeedbackSelect();
  populateDepartmentFilter();
  renderSlots();
  renderWayfinding(state.departments);
  renderRecentPatients(data.recent_patients);
  renderDashboardData(data);
  updateModelStats(data.model_stats);
}

function updateModelStats(stats) {
  if (!stats) return;
  const el = document.getElementById("modelStatsBadge");
  el.textContent = `Trained: ${stats.training_samples} samples (${stats.feedback_samples} corrections)`;
}

function updateMetrics(metrics) {
  if (!metrics) return;
  document.getElementById("topOpenSlots").textContent = metrics.open_slots;
  document.getElementById("topAvgMs").textContent = `${metrics.avg_response_ms} ms`;

  document.getElementById("dashPatients").textContent = metrics.total_patients;
  document.getElementById("dashBookings").textContent = metrics.total_bookings;
  document.getElementById("dashOpenSlots").textContent = metrics.open_slots;
  document.getElementById("dashQueries").textContent = metrics.total_queries;
  document.getElementById("dashAvgMs").textContent = `${metrics.avg_response_ms} ms`;
  document.getElementById("dashFeedback").textContent = metrics.feedback_corrections;
}

// ---------- TAB 1: Chat, Voice Sensor & 5-Stage Cycle ----------
function appendChatMessage(sender, text, meta = "", options = {}) {
  const box = document.getElementById("chatMessages");
  const msg = document.createElement("div");
  msg.className = `msg ${sender}` + (options.emergency ? " emergency" : "");

  let actionButtons = "";
  if (options.suggestedTab) {
    const labelMap = {
      booking: "Open Smart Booking",
      wayfinding: "Open Auto Wayfinding",
      register: "Open Fast Registration",
      dashboard: "Open Live Queue Board",
    };
    const btnLabel = labelMap[options.suggestedTab] || "Open Module";
    actionButtons = `
      <div class="msg-actions">
        <button type="button" class="btn btn-outline btn-sm jump-tab-btn"
                data-tab="${escapeHtml(options.suggestedTab)}"
                data-dept="${options.departmentId || ""}">
          ${escapeHtml(btnLabel)} &rarr;
        </button>
      </div>
    `;
  }

  msg.innerHTML = `
    <div class="msg-meta">${escapeHtml(meta)}</div>
    <div class="msg-body">${escapeHtml(text)}</div>
    ${actionButtons}
  `;

  box.appendChild(msg);
  box.scrollTop = box.scrollHeight;

  const jumpBtn = msg.querySelector(".jump-tab-btn");
  if (jumpBtn) {
    jumpBtn.addEventListener("click", () => {
      const targetTab = jumpBtn.dataset.tab;
      const deptId = jumpBtn.dataset.dept;
      if (targetTab === "booking" && deptId) {
        document.getElementById("bookDeptSelect").value = deptId;
        renderSlots();
      }
      switchTab(targetTab);
    });
  }
}

function speakIfEnabled(text) {
  const toggle = document.getElementById("ttsToggle");
  if (!toggle.checked || !("speechSynthesis" in window)) return;
  window.speechSynthesis.cancel();
  const utterance = new SpeechSynthesisUtterance(text);
  utterance.rate = 1.02;
  window.speechSynthesis.speak(utterance);
}

function renderCycle(cycleList) {
  const container = document.getElementById("cycleStages");
  if (!cycleList || !cycleList.length) return;
  container.innerHTML = cycleList
    .map(
      (item) => `
      <div class="cycle-item">
        <strong>${escapeHtml(item.stage)}</strong>
        <span>${escapeHtml(item.detail)}</span>
      </div>
    `
    )
    .join("");
}

function populateFeedbackSelect() {
  const select = document.getElementById("fbCorrectSelect");
  select.innerHTML = Object.entries(state.intentLabels)
    .map(([key, label]) => `<option value="${escapeHtml(key)}">${escapeHtml(label)} (${escapeHtml(key)})</option>`)
    .join("");
}

function updateFeedbackBox(query, intent, intentLabel) {
  state.lastQuery = query;
  state.lastPredictedIntent = intent;
  document.getElementById("feedbackEmpty").classList.add("hidden");
  document.getElementById("feedbackFormWrap").classList.remove("hidden");
  document.getElementById("fbQueryText").textContent = query;
  document.getElementById("fbPredictedText").textContent = `${intentLabel} (${intent})`;
  document.getElementById("fbCorrectSelect").value = intent;
  const statusEl = document.getElementById("fbStatus");
  statusEl.textContent = "";
  statusEl.className = "inline-alert";
}

async function sendChatQuery(query, sensorType = "text") {
  const trimmed = query.trim();
  if (!trimmed) return;

  appendChatMessage("user", trimmed, `Patient (${sensorType})`);

  const res = await fetch("/api/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ query: trimmed, sensor_type: sensorType }),
  });
  const data = await res.json();

  const meta = `Reception AI • ${data.intent_label} (${Math.round(data.confidence * 100)}%) • ${data.response_time_ms} ms`;
  appendChatMessage("bot", data.reply, meta, {
    emergency: data.intent === "emergency",
    suggestedTab: data.suggested_tab,
    departmentId: data.department ? data.department.id : null,
  });

  renderCycle(data.cycle);
  updateFeedbackBox(data.query, data.intent, data.intent_label);
  updateMetrics(data.metrics);
  speakIfEnabled(data.reply);
}

function setupVoiceSensor() {
  const voiceBtn = document.getElementById("voiceBtn");
  const voiceStatus = document.getElementById("voiceStatus");
  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;

  if (!SpeechRecognition) {
    voiceBtn.title = "Voice input requires Chrome, Edge, or Safari";
    voiceBtn.addEventListener("click", () => {
      voiceStatus.textContent = "Browser speech recognition is unavailable here. Try Chrome or Safari.";
    });
    return;
  }

  const recognition = new SpeechRecognition();
  recognition.lang = "en-IN";
  recognition.interimResults = false;
  recognition.maxAlternatives = 1;

  let listening = false;

  voiceBtn.addEventListener("click", () => {
    if (listening) {
      recognition.stop();
      return;
    }
    recognition.start();
  });

  recognition.onstart = () => {
    listening = true;
    voiceBtn.classList.add("listening");
    voiceBtn.textContent = "Stop";
    voiceStatus.textContent = "Listening... speak your hospital query now.";
  };

  recognition.onresult = (event) => {
    const transcript = event.results[0][0].transcript;
    voiceStatus.textContent = `Captured voice: "${transcript}"`;
    sendChatQuery(transcript, "voice");
  };

  recognition.onerror = (event) => {
    voiceStatus.textContent = `Microphone error: ${event.error}. You can type your query below.`;
  };

  recognition.onend = () => {
    listening = false;
    voiceBtn.classList.remove("listening");
    voiceBtn.textContent = "Mic";
  };
}

// ---------- TAB 2: Fast Registration ----------
function renderRecentPatients(patients) {
  const tbody = document.getElementById("recentPatientsBody");
  if (!patients || !patients.length) {
    tbody.innerHTML = `<tr><td colspan="5" class="muted center">No patients registered yet.</td></tr>`;
    return;
  }

  tbody.innerHTML = patients
    .map(
      (p) => `
      <tr>
        <td><span class="clickable-code" data-code="${escapeHtml(p.patient_code)}">${escapeHtml(p.patient_code)}</span></td>
        <td>${escapeHtml(p.full_name)}</td>
        <td>${escapeHtml(p.age)} / ${escapeHtml(p.gender)}</td>
        <td>${escapeHtml(p.phone)}</td>
        <td>${escapeHtml(p.blood_group)}</td>
      </tr>
    `
    )
    .join("");

  tbody.querySelectorAll(".clickable-code").forEach((el) => {
    el.addEventListener("click", () => {
      document.getElementById("bookPatientInput").value = el.dataset.code;
      verifyBookingPatient();
      switchTab("booking");
    });
  });
}

async function handleRegistrationSubmit(e) {
  e.preventDefault();
  const alertEl = document.getElementById("regAlert");
  alertEl.textContent = "";
  alertEl.className = "inline-alert";

  const payload = {
    full_name: document.getElementById("regName").value,
    age: document.getElementById("regAge").value,
    gender: document.getElementById("regGender").value,
    phone: document.getElementById("regPhone").value,
    blood_group: document.getElementById("regBlood").value,
    emergency_contact: document.getElementById("regEmergency").value,
  };

  const res = await fetch("/api/patients", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const data = await res.json();

  if (!res.ok || !data.ok) {
    alertEl.textContent = data.error || "Registration failed.";
    alertEl.classList.add("err");
    return;
  }

  alertEl.textContent = data.message;
  alertEl.classList.add("ok");

  const p = data.patient;
  document.getElementById("issuedCode").textContent = p.patient_code;
  document.getElementById("issuedDetails").innerHTML = `
    <strong>${escapeHtml(p.full_name)}</strong> (${escapeHtml(p.age)} yrs, ${escapeHtml(p.gender)})<br/>
    Phone: ${escapeHtml(p.phone)} &bull; Blood Group: ${escapeHtml(p.blood_group)}
  `;
  document.getElementById("patientIdCard").classList.remove("hidden");

  // Auto-fill booking tab input for seamless flow
  document.getElementById("bookPatientInput").value = p.patient_code;
  document.getElementById("patientVerifyStatus").textContent = `Verified: ${p.full_name} (${p.patient_code})`;

  renderRecentPatients(data.recent_patients);
  updateMetrics(data.metrics);
  e.target.reset();
}

// ---------- TAB 3: Smart Booking & Printable Visit Slip ----------
function populateDepartmentFilter() {
  const select = document.getElementById("bookDeptSelect");
  select.innerHTML =
    `<option value="">All Departments (${state.departments.length})</option>` +
    state.departments
      .map(
        (d) =>
          `<option value="${d.id}">${escapeHtml(d.name)} — ₹${d.consultation_fee} (${escapeHtml(d.floor)})</option>`
      )
      .join("");
}

function renderSlots() {
  const deptId = document.getElementById("bookDeptSelect").value;
  const filtered = deptId
    ? state.slots.filter((s) => String(s.department_id) === String(deptId))
    : state.slots;

  document.getElementById("slotsCountLabel").textContent = `${filtered.length} open slot(s)`;
  const grid = document.getElementById("slotsGrid");

  if (!filtered.length) {
    grid.innerHTML = `<div class="muted small">No open slots left for this department.</div>`;
    state.selectedSlotId = null;
    updateSelectedSlotUI();
    return;
  }

  // Clear selection if slot is no longer in filtered list
  if (!filtered.some((s) => s.slot_id === state.selectedSlotId)) {
    state.selectedSlotId = null;
  }

  grid.innerHTML = filtered
    .map(
      (s) => `
      <button type="button" class="slot-pill ${s.slot_id === state.selectedSlotId ? "selected" : ""}"
              data-slot-id="${s.slot_id}">
        <div class="slot-time">${escapeHtml(s.slot_time)}</div>
        <div class="slot-doc">${escapeHtml(s.doctor_name)}</div>
        <div class="slot-doc">${escapeHtml(s.department_name)} • Room ${escapeHtml(s.room_no)}</div>
      </button>
    `
    )
    .join("");

  grid.querySelectorAll(".slot-pill").forEach((pill) => {
    pill.addEventListener("click", () => {
      state.selectedSlotId = Number(pill.dataset.slotId);
      renderSlots();
      updateSelectedSlotUI();
    });
  });

  updateSelectedSlotUI();
}

function updateSelectedSlotUI() {
  const banner = document.getElementById("selectedSlotSummary");
  const confirmBtn = document.getElementById("confirmBookingBtn");
  const slot = state.slots.find((s) => s.slot_id === state.selectedSlotId);

  if (!slot) {
    banner.classList.add("hidden");
    confirmBtn.disabled = true;
    return;
  }

  banner.textContent = `Selected: ${slot.slot_time} with ${slot.doctor_name} (${slot.department_name}, Room ${slot.room_no}, Fee ₹${slot.consultation_fee})`;
  banner.classList.remove("hidden");
  confirmBtn.disabled = false;
}

async function verifyBookingPatient() {
  const val = document.getElementById("bookPatientInput").value.trim();
  const statusEl = document.getElementById("patientVerifyStatus");
  if (!val) {
    statusEl.textContent = "Enter a Patient ID (PAT-1001) or 10-digit phone number.";
    return;
  }
  const res = await fetch(`/api/patients/lookup?q=${encodeURIComponent(val)}`);
  const data = await res.json();
  if (!res.ok || !data.ok) {
    statusEl.textContent = data.error || "Patient not found.";
    return;
  }
  const p = data.patient;
  statusEl.textContent = `Verified: ${p.full_name} (${p.patient_code}, ${p.age}/${p.gender}, Blood: ${p.blood_group})`;
}

function buildReceiptHtml(r) {
  return `
    <div class="receipt-header">
      <div>
        <strong>Hospital Reception Assistant AI — OPD Visit Slip</strong>
        <div class="small muted">Issued: ${escapeHtml(r.booked_at)}</div>
      </div>
      <div class="receipt-token">${escapeHtml(r.token_number)}</div>
    </div>
    <div class="receipt-grid">
      <div><strong>Patient:</strong> ${escapeHtml(r.patient_name)}</div>
      <div><strong>Patient ID:</strong> ${escapeHtml(r.patient_code)}</div>
      <div><strong>Age / Gender:</strong> ${escapeHtml(r.age)} / ${escapeHtml(r.gender)}</div>
      <div><strong>Blood Group:</strong> ${escapeHtml(r.blood_group)}</div>
      <div><strong>Department:</strong> ${escapeHtml(r.department_name)}</div>
      <div><strong>Slot Time:</strong> ${escapeHtml(r.slot_time)}</div>
      <div><strong>Doctor:</strong> ${escapeHtml(r.doctor_name)}</div>
      <div><strong>Room:</strong> ${escapeHtml(r.room_no)} (${escapeHtml(r.floor)}, ${escapeHtml(r.wing)})</div>
      <div><strong>Consultation Fee:</strong> ₹${escapeHtml(r.consultation_fee)}</div>
      <div><strong>Status:</strong> ${escapeHtml(r.status)}</div>
    </div>
    ${r.symptoms ? `<div class="small" style="margin-bottom:10px;"><strong>Symptoms Note:</strong> ${escapeHtml(r.symptoms)}</div>` : ""}
    <div class="receipt-route">
      <strong>Wayfinding Directions:</strong> ${escapeHtml(r.directions)}
    </div>
  `;
}

function printReceipt(receipt) {
  if (!receipt) return;
  const container = document.getElementById("printContainer");
  container.innerHTML = `<div class="receipt-card">${buildReceiptHtml(receipt)}</div>`;
  window.print();
}

async function confirmBooking() {
  const alertEl = document.getElementById("bookAlert");
  alertEl.textContent = "";
  alertEl.className = "inline-alert";

  const patientIdentifier = document.getElementById("bookPatientInput").value.trim();
  const symptoms = document.getElementById("bookSymptoms").value.trim();

  const res = await fetch("/api/appointments", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      patient_identifier: patientIdentifier,
      slot_id: state.selectedSlotId,
      symptoms,
    }),
  });
  const data = await res.json();

  if (!res.ok || !data.ok) {
    alertEl.textContent = data.error || "Could not book slot.";
    alertEl.classList.add("err");
    return;
  }

  alertEl.textContent = data.message;
  alertEl.classList.add("ok");

  state.slots = data.slots;
  state.selectedSlotId = null;
  state.latestReceipt = data.receipt;

  renderSlots();
  renderDashboardData(data);

  document.getElementById("receiptEmpty").classList.add("hidden");
  const receiptEl = document.getElementById("receiptCard");
  receiptEl.innerHTML = buildReceiptHtml(data.receipt);
  receiptEl.classList.remove("hidden");
  document.getElementById("printSlipBtn").classList.remove("hidden");
  document.getElementById("bookSymptoms").value = "";
}

// ---------- TAB 4: Auto Wayfinding ----------
function renderWayfinding(departments) {
  const grid = document.getElementById("wayfindingGrid");
  if (!departments.length) {
    grid.innerHTML = `<div class="muted">No matching departments found.</div>`;
    return;
  }

  grid.innerHTML = departments
    .map((d) => {
      const isEmergency = d.name.toLowerCase().includes("emergency");
      return `
        <div class="dept-card ${isEmergency ? "emergency-card" : ""}">
          <div class="dept-top">
            <h3>${escapeHtml(d.name)}</h3>
            <span class="tag">${escapeHtml(d.token_prefix)}</span>
          </div>
          <div class="dept-loc">${escapeHtml(d.floor)} &bull; ${escapeHtml(d.wing)} &bull; ${escapeHtml(d.room_range)}</div>
          <p class="dept-dir">${escapeHtml(d.directions)}</p>
          <div class="dept-foot">
            <span>Hours: ${escapeHtml(d.open_hours)}</span>
            <span>Fee: ${d.consultation_fee === 0 ? "Free Triage" : "₹" + d.consultation_fee}</span>
          </div>
        </div>
      `;
    })
    .join("");
}

// ---------- TAB 5: Live Queue, Metrics & Feedback History ----------
function renderDashboardData(data) {
  if (data.metrics) updateMetrics(data.metrics);
  if (data.model_stats) updateModelStats(data.model_stats);

  if (data.queue_summary) {
    const qBody = document.getElementById("queueTableBody");
    qBody.innerHTML = data.queue_summary
      .map(
        (q) => `
        <tr>
          <td><strong>${escapeHtml(q.department_name)}</strong></td>
          <td>${escapeHtml(q.floor)}, ${escapeHtml(q.wing)}</td>
          <td>${q.active_tokens}</td>
          <td>${q.open_slots}</td>
          <td>${q.est_wait_mins === 0 ? "Immediate" : "~" + q.est_wait_mins + " min"}</td>
        </tr>
      `
      )
      .join("");
  }

  if (data.recent_appointments) {
    const aBody = document.getElementById("recentApptsBody");
    if (!data.recent_appointments.length) {
      aBody.innerHTML = `<tr><td colspan="6" class="muted center">No appointments booked yet.</td></tr>`;
    } else {
      aBody.innerHTML = data.recent_appointments
        .map(
          (a) => `
          <tr>
            <td><strong>${escapeHtml(a.token_number)}</strong></td>
            <td>${escapeHtml(a.patient_name)} (${escapeHtml(a.patient_code)})</td>
            <td>${escapeHtml(a.department_name)}</td>
            <td>${escapeHtml(a.doctor_name)} (Room ${escapeHtml(a.room_no)})</td>
            <td>${escapeHtml(a.slot_time)}</td>
            <td><button type="button" class="btn btn-outline btn-sm reprint-btn" data-token="${escapeHtml(a.token_number)}">Print</button></td>
          </tr>
        `
        )
        .join("");

      aBody.querySelectorAll(".reprint-btn").forEach((btn) => {
        btn.addEventListener("click", async () => {
          const res = await fetch(`/api/appointments/${encodeURIComponent(btn.dataset.token)}`);
          const resData = await res.json();
          if (res.ok && resData.ok) printReceipt(resData.receipt);
        });
      });
    }
  }

  if (data.feedback_history) {
    const fBody = document.getElementById("feedbackLogBody");
    if (!data.feedback_history.length) {
      fBody.innerHTML = `<tr><td colspan="3" class="muted center">No feedback corrections submitted yet.</td></tr>`;
    } else {
      fBody.innerHTML = data.feedback_history
        .map(
          (f) => `
          <tr>
            <td>${escapeHtml(f.user_query)}</td>
            <td>${escapeHtml(f.predicted_intent)}</td>
            <td><span class="tag">${escapeHtml(f.corrected_intent)}</span></td>
          </tr>
        `
        )
        .join("");
    }
  }
}

async function refreshDashboard() {
  const res = await fetch("/api/metrics");
  const data = await res.json();
  renderDashboardData(data);
  if (data.recent_patients) renderRecentPatients(data.recent_patients);
}

async function lookupToken() {
  const token = document.getElementById("tokenLookupInput").value.trim();
  const out = document.getElementById("tokenLookupResult");
  if (!token) {
    out.innerHTML = `<div class="inline-alert err">Please enter a token number.</div>`;
    return;
  }

  const res = await fetch(`/api/appointments/${encodeURIComponent(token)}`);
  const data = await res.json();
  if (!res.ok || !data.ok) {
    out.innerHTML = `<div class="inline-alert err">${escapeHtml(data.error || "Token not found.")}</div>`;
    return;
  }

  out.innerHTML = `
    <div class="receipt-card" style="margin-top:8px;">
      ${buildReceiptHtml(data.receipt)}
      <button type="button" id="lookupPrintBtn" class="btn btn-secondary full-width" style="margin-top:10px;">
        Print Visit Slip
      </button>
    </div>
  `;
  document.getElementById("lookupPrintBtn").addEventListener("click", () => printReceipt(data.receipt));
}

// ---------- Event Listeners ----------
document.addEventListener("DOMContentLoaded", () => {
  bootstrap();
  setupVoiceSensor();

  document.querySelectorAll(".nav-btn").forEach((btn) => {
    btn.addEventListener("click", () => switchTab(btn.dataset.tab));
  });

  document.getElementById("chatForm").addEventListener("submit", (e) => {
    e.preventDefault();
    const input = document.getElementById("chatInput");
    sendChatQuery(input.value, "text");
    input.value = "";
  });

  document.querySelectorAll(".quick-chip").forEach((chip) => {
    chip.addEventListener("click", () => sendChatQuery(chip.dataset.query, "quick-action"));
  });

  document.getElementById("fbSubmitBtn").addEventListener("click", async () => {
    const corrected = document.getElementById("fbCorrectSelect").value;
    const statusEl = document.getElementById("fbStatus");
    const res = await fetch("/api/feedback", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        user_query: state.lastQuery,
        predicted_intent: state.lastPredictedIntent,
        corrected_intent: corrected,
      }),
    });
    const data = await res.json();
    statusEl.className = "inline-alert " + (data.ok ? "ok" : "err");
    statusEl.textContent = data.ok ? data.message : data.error;
    if (data.ok) renderDashboardData(data);
  });

  document.getElementById("registerForm").addEventListener("submit", handleRegistrationSubmit);

  document.getElementById("goToBookingBtn").addEventListener("click", () => {
    switchTab("booking");
  });

  document.getElementById("bookDeptSelect").addEventListener("change", renderSlots);
  document.getElementById("lookupPatientBtn").addEventListener("click", verifyBookingPatient);
  document.getElementById("confirmBookingBtn").addEventListener("click", confirmBooking);
  document.getElementById("printSlipBtn").addEventListener("click", () => printReceipt(state.latestReceipt));

  document.getElementById("wayfindingSearch").addEventListener("input", (e) => {
    const q = e.target.value.toLowerCase().trim();
    const filtered = state.departments.filter(
      (d) =>
        d.name.toLowerCase().includes(q) ||
        d.floor.toLowerCase().includes(q) ||
        d.wing.toLowerCase().includes(q)
    );
    renderWayfinding(filtered);
  });

  document.getElementById("refreshDashBtn").addEventListener("click", refreshDashboard);
  document.getElementById("tokenLookupBtn").addEventListener("click", lookupToken);
});