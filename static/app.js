const state = {
  isStaff: false,
  departments: [],
  doctors: [],
  slots: [],
  staffPatients: [],
  intentLabels: {},
  selectedDeptFilter: "",
  selectedSlotId: null,
  selectedFloor: "all",
  selectedWayfindingDeptId: null,
  lastQuery: null,
  lastPredictedIntent: null,
  latestReceipt: null,
  orbMode: "idle",
};

const WING_PATHS = {
  "North Wing": {
    d: "M 450 256 L 450 96",
    x: 450, y: 96, emg: false, elev: "A",
    walk: "Elevator A • ~2 min",
    transit: "Walk straight up Central Atrium & take Elevator A",
  },
  "West Wing": {
    d: "M 450 256 L 450 162 Q 450 148 436 148 L 236 148",
    x: 236, y: 148, emg: false, elev: "B",
    walk: "Ramp / Elev B • ~1.5 min",
    transit: "Head straight, turn left into West Corridor (Elev B / Ramp)",
  },
  "East Wing": {
    d: "M 450 256 L 450 162 Q 450 148 464 148 L 664 148",
    x: 664, y: 148, emg: false, elev: "A",
    walk: "East Corridor • ~1 min",
    transit: "Walk past Main Lobby, turn right into East Wing corridor",
  },
  "South Wing": {
    d: "M 450 256 L 450 216 Q 450 204 462 204 L 478 204",
    x: 478, y: 204, emg: false, elev: "B",
    walk: "Elevator B • ~2 min",
    transit: "Take Elevator B from South Atrium to South Wing",
  },
  "South Entrance": {
    d: "M 450 256 L 450 216 Q 450 204 438 204 L 422 204",
    x: 422, y: 204, emg: true, elev: null,
    walk: "Immediate • 20 sec",
    transit: "Turn sharp left through the red Emergency double doors",
  },
};

function escapeHtml(str) {
  return String(str ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

function showToast(message, type = "ok") {
  const container = document.getElementById("toastContainer");
  if (!container) return;
  const toast = document.createElement("div");
  toast.className = `toast toast-${type}`;
  toast.textContent = message;
  container.appendChild(toast);
  setTimeout(() => {
    toast.style.opacity = "0";
    toast.style.transform = "translateY(8px)";
    toast.style.transition = "all 0.25s ease";
    setTimeout(() => toast.remove(), 260);
  }, 3400);
}

// Swiss Concentric Acoustic Emblem
function startPlasmaOrb() {
  const canvas = document.getElementById("orbCanvas");
  if (!canvas) return;
  const ctx = canvas.getContext("2d");
  const w = canvas.width;
  const h = canvas.height;
  const cx = w / 2;
  const cy = h / 2;
  let t = 0;

  function render() {
    const mode = state.orbMode || "idle";
    const isDark = document.documentElement.getAttribute("data-theme") === "dark";
    const primary = mode === "emergency" || mode === "listening"
      ? "#b42318"
      : (isDark ? "#63b099" : "#164e43");
    const accent = mode === "emergency" || mode === "listening"
      ? "#e07a5f"
      : "#c59f6d";

    const speed = mode === "listening" ? 0.075 : mode === "thinking" ? 0.065 : mode === "emergency" ? 0.09 : 0.025;
    t += speed;

    ctx.clearRect(0, 0, w, h);

    for (let i = 0; i < 3; i++) {
      const phase = ((t * 0.45 + i * 0.33) % 1);
      const r = 18 + phase * 38;
      ctx.beginPath();
      ctx.arc(cx, cy, r, 0, Math.PI * 2);
      ctx.strokeStyle = i === 1 ? accent : primary;
      ctx.globalAlpha = (1 - phase) * 0.42;
      ctx.lineWidth = 2;
      ctx.stroke();
    }

    ctx.globalAlpha = 0.85;
    ctx.beginPath();
    ctx.arc(cx, cy, 24, t, t + Math.PI * 1.15);
    ctx.strokeStyle = accent;
    ctx.lineWidth = 2.4;
    ctx.lineCap = "round";
    ctx.stroke();

    const coreR = 12 + Math.sin(t * 2) * (mode === "idle" ? 1.2 : 3);
    ctx.globalAlpha = 1;
    ctx.beginPath();
    ctx.arc(cx, cy, coreR, 0, Math.PI * 2);
    ctx.fillStyle = primary;
    ctx.fill();

    ctx.beginPath();
    ctx.arc(cx, cy, 3.5, 0, Math.PI * 2);
    ctx.fillStyle = isDark ? "#181816" : "#faf8f4";
    ctx.fill();

    requestAnimationFrame(render);
  }
  requestAnimationFrame(render);
}

function setupSpotlightCards() {
  document.querySelectorAll(".spotlight-card").forEach((card) => {
    card.addEventListener("mousemove", (e) => {
      const r = card.getBoundingClientRect();
      card.style.setProperty("--sx", `${e.clientX - r.left}px`);
      card.style.setProperty("--sy", `${e.clientY - r.top}px`);
    });
  });
}

function fireConfetti() {
  const canvas = document.getElementById("fxCanvas");
  if (!canvas) return;
  const ctx = canvas.getContext("2d");
  canvas.width = window.innerWidth;
  canvas.height = window.innerHeight;
  const colors = ["#164e43", "#c59f6d", "#b8563a", "#2d6a4f", "#d4b07f", "#3f3e3a"];
  const pieces = Array.from({ length: 80 }, () => ({
    x: canvas.width * (0.35 + Math.random() * 0.3),
    y: canvas.height * 0.42,
    vx: (Math.random() - 0.5) * 14,
    vy: -Math.random() * 13 - 4,
    size: 5 + Math.random() * 5,
    color: colors[Math.floor(Math.random() * colors.length)],
    rot: Math.random() * 360,
    vrot: (Math.random() - 0.5) * 12,
    life: 1,
  }));

  function frame() {
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    let alive = false;
    for (const p of pieces) {
      p.x += p.vx; p.y += p.vy; p.vy += 0.36; p.rot += p.vrot; p.life -= 0.015;
      if (p.life > 0) {
        alive = true;
        ctx.save();
        ctx.globalAlpha = Math.max(p.life, 0);
        ctx.translate(p.x, p.y);
        ctx.rotate((p.rot * Math.PI) / 180);
        ctx.fillStyle = p.color;
        ctx.fillRect(-p.size / 2, -p.size / 2, p.size, p.size * 0.6);
        ctx.restore();
      }
    }
    if (alive) requestAnimationFrame(frame);
    else ctx.clearRect(0, 0, canvas.width, canvas.height);
  }
  requestAnimationFrame(frame);
}

function buildMiniQrSvg(seedText) {
  let hash = 2166136261;
  for (let i = 0; i < seedText.length; i++) {
    hash ^= seedText.charCodeAt(i);
    hash = Math.imul(hash, 16777619);
  }
  const size = 9;
  const rects = [];
  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      const corner = (x < 3 && y < 3) || (x > 5 && y < 3) || (x < 3 && y > 5);
      const border = corner && (x === 0 || y === 0 || x === 2 || y === 2 || x === 6 || x === 8 || y === 6 || y === 8);
      const bit = ((hash >> ((x + y * 3) % 24)) ^ (x * 7 + y * 13)) & 1;
      if (border || (!corner && bit)) {
        rects.push(`<rect x="${x * 6}" y="${y * 6}" width="5" height="5" rx="1" fill="currentColor"/>`);
      }
    }
  }
  return `<svg class="bp-qr" viewBox="0 0 54 54" aria-hidden="true">${rects.join("")}</svg>`;
}

async function apiJson(url, options = {}) {
  try {
    const res = await fetch(url, options);
    let data = {};
    try { data = await res.json(); } catch (_) { data = { ok: false, error: `Server returned status ${res.status}` }; }
    return { ok: res.ok, status: res.status, data };
  } catch (err) {
    showToast("Cannot reach local server. Check that python app.py is running.", "err");
    return { ok: false, status: 0, data: { ok: false, error: "Network error" } };
  }
}

function startLiveClock() {
  const el = document.getElementById("liveClock");
  if (!el) return;
  const tick = () => { el.textContent = new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }); };
  tick();
  setInterval(tick, 15000);
}

function initTheme() { applyTheme(localStorage.getItem("kioskThemeV6") || "light"); }
function applyTheme(theme) {
  document.documentElement.setAttribute("data-theme", theme);
  localStorage.setItem("kioskThemeV6", theme);
  const label = document.getElementById("themeLabel");
  if (label) label.textContent = theme === "dark" ? "Light" : "Dark";
}

function setOrbState(mode, subtitleText) {
  state.orbMode = mode;
  const orb = document.getElementById("aiOrbWrap");
  if (orb) orb.setAttribute("data-state", mode);
  const sub = document.getElementById("orbSubtitle");
  if (subtitleText && sub) sub.textContent = subtitleText;
}

function switchTab(tabName) {
  document.querySelectorAll(".nav-btn").forEach((btn) => btn.classList.toggle("active", btn.dataset.tab === tabName));
  document.querySelectorAll(".tab-panel").forEach((panel) => panel.classList.toggle("active", panel.id === `tab-${tabName}`));
  if (tabName === "dashboard") refreshDashboard();
}

function openCmdPalette() {
  document.getElementById("cmdModal").classList.remove("hidden");
  const input = document.getElementById("cmdSearchInput");
  input.value = "";
  renderCmdResults("");
  setTimeout(() => input.focus(), 30);
}
function closeCmdPalette() { document.getElementById("cmdModal").classList.add("hidden"); }

function renderCmdResults(query) {
  const q = query.toLowerCase().trim();
  const items = [
    { group: "Modules", title: "AI Concierge & Voice Bot", sub: "Symptom routing & 5-stage trace", action: () => switchTab("chat") },
    { group: "Modules", title: "Fast Patient Check-In", sub: "Issue 3D digital patient pass", action: () => switchTab("register") },
    { group: "Modules", title: "Smart Conflict-Free Booking", sub: "Lock live doctor time slot", action: () => switchTab("booking") },
    { group: "Modules", title: "Interactive Floor Blueprint", sub: "Trace animated routes from Reception", action: () => switchTab("wayfinding") },
    { group: "Modules", title: "Live Queue & PEAS Command Center", sub: "Wait times, capacity & feedback log", action: () => switchTab("dashboard") },
    { group: "Actions", title: state.isStaff ? "Lock Kiosk (Public Mode)" : "Unlock Reception Staff Mode (PIN)", sub: "Toggle role-based access", action: () => (state.isStaff ? handleStaffLogout() : openStaffModal()) },
    { group: "Actions", title: "Switch Light / Dark Theme", sub: "Toggle workspace theme", action: () => applyTheme((document.documentElement.getAttribute("data-theme") || "light") === "dark" ? "light" : "dark") },
  ];

  state.departments.forEach((d) => {
    items.push({
      group: "Departments",
      title: `Locate ${d.name}`,
      sub: `${d.floor}, ${d.wing} • ${d.room_range}`,
      action: () => { focusDepartmentOnMap(d.id); switchTab("wayfinding"); },
    });
  });

  state.doctors.forEach((doc) => {
    items.push({
      group: "Doctors",
      title: doc.name,
      sub: `${doc.department_name} • Room ${doc.room_no}`,
      action: () => {
        state.selectedDeptFilter = String(doc.department_id);
        renderDeptFilterPills();
        renderSlots();
        switchTab("booking");
      },
    });
  });

  const filtered = items.filter((it) => !q || it.title.toLowerCase().includes(q) || it.sub.toLowerCase().includes(q) || it.group.toLowerCase().includes(q)).slice(0, 9);
  const list = document.getElementById("cmdResultsList");
  if (!filtered.length) {
    list.innerHTML = `<div class="cmd-empty">No matching command, department, or doctor.</div>`;
    return;
  }

  list.innerHTML = filtered.map((it, idx) => `
    <button type="button" class="cmd-item" data-idx="${idx}">
      <div><strong>${escapeHtml(it.title)}</strong><span>${escapeHtml(it.sub)}</span></div>
      <span class="cmd-badge">${escapeHtml(it.group)}</span>
    </button>
  `).join("");

  list.querySelectorAll(".cmd-item").forEach((btn) => {
    btn.addEventListener("click", () => {
      closeCmdPalette();
      filtered[Number(btn.dataset.idx)].action();
    });
  });
}

function applyStaffModeUI(isStaff) {
  state.isStaff = Boolean(isStaff);
  const badge = document.getElementById("modeBadge");
  const staffBtn = document.getElementById("staffModeBtn");
  const staffLabel = document.getElementById("staffBtnLabel");
  const publicPanel = document.getElementById("publicPrivacyPanel");
  const staffPanel = document.getElementById("staffDirectoryPanel");
  const apptsTitle = document.getElementById("apptsTableTitle");
  const apptsSub = document.getElementById("apptsTableSubtitle");

  if (state.isStaff) {
    badge.classList.add("staff-mode-chip");
    badge.innerHTML = `<span class="pulse-dot"></span>Staff Admin Mode`;
    staffBtn.classList.add("staff-active");
    staffLabel.textContent = "Lock Kiosk";
    publicPanel.classList.add("hidden");
    staffPanel.classList.remove("hidden");
    apptsTitle.textContent = "Staff Queue Control (Full Records)";
    apptsSub.textContent = "Authenticated desk — print slips, cancel active tokens, or delete cancelled rows.";
  } else {
    badge.classList.remove("staff-mode-chip");
    badge.innerHTML = `<span class="pulse-dot"></span>Public Privacy Mode`;
    staffBtn.classList.remove("staff-active");
    staffLabel.textContent = "Staff Mode";
    publicPanel.classList.remove("hidden");
    staffPanel.classList.add("hidden");
    apptsTitle.textContent = "Lobby Token Board (Anonymized)";
    apptsSub.textContent = "Patient names, IDs, and admin controls are hidden in Public Mode.";
    document.getElementById("clearCancelledBtn").classList.add("hidden");
  }
}

function resetChatWindow() {
  if ("speechSynthesis" in window) window.speechSynthesis.cancel();
  document.getElementById("chatMessages").innerHTML = `
    <div class="msg bot">
      <div class="msg-avatar" aria-hidden="true">AI</div>
      <div class="msg-bubble">
        <div class="msg-meta">Hospital Reception Assistant AI &bull; Ready</div>
        <div class="msg-body">Welcome! Describe your symptoms, ask for a specialist or wing directions, check a token like <strong>GEN-001</strong>, or tap <strong>Mic</strong> to speak once and auto-send.</div>
      </div>
    </div>
  `;
  setOrbState("idle", "Speak or type symptoms, locate any wing, verify a doctor, or check a queue token.");
}

function syncHoloPassPreview(issuedPatient = null) {
  const card = document.getElementById("liveHoloCard");
  if (issuedPatient) {
    card.classList.add("is-issued");
    document.getElementById("holoStatusKicker").textContent = "OFFICIAL DIGITAL PASS";
    document.getElementById("holoCode").textContent = issuedPatient.patient_code;
    document.getElementById("holoBlood").textContent = issuedPatient.blood_group;
    document.getElementById("holoName").textContent = issuedPatient.full_name;
    document.getElementById("holoAgeSex").textContent = `${issuedPatient.age} yrs / ${issuedPatient.gender}`;
    document.getElementById("holoPhone").textContent = issuedPatient.phone;
    document.getElementById("holoEmergency").textContent = issuedPatient.emergency_contact;
    document.getElementById("holoVerifiedTag").textContent = "VERIFIED";
    document.getElementById("issuedPassActions").classList.remove("hidden");
    document.getElementById("intakeProgressPill").textContent = "ISSUED";
    return;
  }

  card.classList.remove("is-issued");
  const name = document.getElementById("regName").value.trim();
  const age = document.getElementById("regAge").value.trim();
  const gender = document.getElementById("regGender").value.trim();
  const phone = document.getElementById("regPhone").value.trim();
  const emg = document.getElementById("regEmergency").value.trim();
  const blood = document.getElementById("regBlood").value.trim();

  let filled = 0;
  if (name.length >= 2) filled++;
  if (age !== "" && Number(age) >= 0 && Number(age) <= 120) filled++;
  if (gender) filled++;
  if (phone.length === 10) filled++;
  if (emg.length === 10) filled++;
  if (blood) filled++;
  document.getElementById("intakeProgressPill").textContent = `${Math.round((filled / 6) * 100)}% Ready`;

  document.getElementById("holoStatusKicker").textContent = "LIVE PASS PREVIEW";
  document.getElementById("holoCode").textContent = "PAT-NEW";
  document.getElementById("holoBlood").textContent = blood || "--";
  document.getElementById("holoName").textContent = name || "Your Name Here";
  document.getElementById("holoAgeSex").textContent = `${age || "--"} / ${gender || "--"}`;
  document.getElementById("holoPhone").textContent = phone ? phone.padEnd(10, "•") : "••••••••••";
  document.getElementById("holoEmergency").textContent = emg ? emg.padEnd(10, "•") : "••••••••••";
  document.getElementById("holoVerifiedTag").textContent = "DRAFT";
  document.getElementById("issuedPassActions").classList.add("hidden");
}

function setupHolo3DTilt() {
  const card = document.getElementById("liveHoloCard");
  if (!card) return;
  card.addEventListener("mousemove", (e) => {
    const rect = card.getBoundingClientRect();
    const x = (e.clientX - rect.left) / rect.width - 0.5;
    const y = (e.clientY - rect.top) / rect.height - 0.5;
    card.style.transform = `perspective(900px) rotateY(${x * 15}deg) rotateX(${-y * 12}deg) scale(1.015)`;
    card.style.setProperty("--mx", `${(x + 0.5) * 100}%`);
    card.style.setProperty("--my", `${(y + 0.5) * 100}%`);
  });
  card.addEventListener("mouseleave", () => {
    card.style.transform = "perspective(900px) rotateY(0deg) rotateX(0deg) scale(1)";
  });
}

function resetIntakeControls() {
  document.getElementById("registerForm").reset();
  document.getElementById("regGender").value = "";
  document.getElementById("regBlood").value = "";
  document.querySelectorAll("#genderSeg .seg-btn").forEach((b) => b.classList.remove("active"));
  document.querySelectorAll("#bloodGrid .blood-chip").forEach((b) => b.classList.remove("active"));
  document.getElementById("regConsent").checked = true;
  updateDigitCounter("regPhone", "phoneCount");
  updateDigitCounter("regEmergency", "emgCount");
}

function clearPatientScreen() {
  resetIntakeControls();
  syncHoloPassPreview(null);
  document.getElementById("regAlert").textContent = "";
  document.getElementById("bookPatientInput").value = "";
  document.getElementById("bookSymptoms").value = "";
  document.getElementById("patientVerifyStatus").textContent = "";
  document.getElementById("bookAlert").textContent = "";
  document.getElementById("receiptCard").classList.add("hidden");
  document.getElementById("receiptEmpty").classList.remove("hidden");
  document.getElementById("printSlipBtn").classList.add("hidden");
  const pc = document.getElementById("printContainer");
  if (pc) pc.innerHTML = "";
  if ("speechSynthesis" in window) window.speechSynthesis.cancel();
  state.latestReceipt = null;
  state.selectedSlotId = null;
  renderSlots();
  document.getElementById("tokenLookupInput").value = "";
  document.getElementById("tokenLookupResult").innerHTML = "";
  document.getElementById("selfEraseForm").reset();
  document.getElementById("eraseAlert").textContent = "";
  resetChatWindow();
  showToast("Kiosk screen wiped clean for next visitor.", "ok");
}

async function bootstrap() {
  const { ok, data } = await apiJson("/api/bootstrap");
  if (!ok) return;
  state.departments = data.departments;
  state.doctors = data.doctors;
  state.slots = data.slots;
  state.intentLabels = data.intent_labels;
  state.staffPatients = data.recent_patients || [];

  applyStaffModeUI(data.is_staff);
  populateFeedbackSelect();
  renderDeptFilterPills();
  renderSlots();
  renderWayfinding();
  renderRecentPatients(state.staffPatients);
  renderDashboardData(data);
  updateModelStats(data.model_stats);
}

function updateModelStats(stats) {
  if (!stats) return;
  const word = stats.feedback_samples === 1 ? "correction" : "corrections";
  document.getElementById("modelStatsBadge").textContent = `${stats.training_samples} samples • ${stats.feedback_samples} ${word}`;
}

function updateMetrics(metrics) {
  if (!metrics) return;
  document.getElementById("topOpenSlots").textContent = metrics.open_slots;
  document.getElementById("topActiveTokens").textContent = metrics.total_bookings;
  document.getElementById("topAvgMs").textContent = `${metrics.avg_response_ms} ms`;
  document.getElementById("queueTabBadge").textContent = metrics.total_bookings;

  document.getElementById("dashPatients").textContent = metrics.total_patients;
  document.getElementById("dashBookings").textContent = metrics.total_bookings;
  document.getElementById("dashOpenSlots").textContent = metrics.open_slots;
  document.getElementById("dashQueries").textContent = metrics.total_queries;
  document.getElementById("dashAvgMs").textContent = `${metrics.avg_response_ms} ms`;
  document.getElementById("dashFeedback").textContent = metrics.feedback_corrections;
}

function openStaffModal() {
  document.getElementById("staffPinInput").value = "";
  document.getElementById("staffLoginAlert").textContent = "";
  document.getElementById("staffModal").classList.remove("hidden");
  setTimeout(() => document.getElementById("staffPinInput").focus(), 40);
}
function closeStaffModal() { document.getElementById("staffModal").classList.add("hidden"); }

async function handleStaffLogin(e) {
  e.preventDefault();
  const pin = document.getElementById("staffPinInput").value.trim();
  const alertEl = document.getElementById("staffLoginAlert");
  alertEl.textContent = "";
  const { ok, data } = await apiJson("/api/staff/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ pin }),
  });
  if (!ok || !data.ok) {
    alertEl.className = "inline-alert err";
    alertEl.textContent = data.error || "Invalid PIN.";
    return;
  }
  closeStaffModal();
  applyStaffModeUI(true);
  state.staffPatients = data.recent_patients || [];
  renderRecentPatients(state.staffPatients);
  renderDashboardData(data);
  showToast(data.message, "ok");
}

async function handleStaffLogout() {
  const { ok, data } = await apiJson("/api/staff/logout", { method: "POST" });
  if (!ok) return;
  applyStaffModeUI(false);
  state.staffPatients = [];
  renderRecentPatients([]);
  renderDashboardData(data);
  clearPatientScreen();
  showToast(data.message, "ok");
}

function appendChatMessage(sender, text, meta = "", options = {}) {
  const box = document.getElementById("chatMessages");
  const msg = document.createElement("div");
  msg.className = `msg ${sender}` + (options.emergency ? " emergency" : "");

  const avatarHtml = sender === "bot" ? `<div class="msg-avatar" aria-hidden="true">AI</div>` : "";
  let richCardHtml = "";
  if (sender === "bot" && options.department) {
    const d = options.department;
    const nextSlot = options.slots && options.slots.length ? options.slots[0] : null;
    richCardHtml = `
      <div class="chat-rich-card ${options.emergency ? "rich-emg" : ""}">
        <div class="rich-top">
          <strong>${escapeHtml(d.name)}</strong>
          <span class="rich-loc">${escapeHtml(d.floor)} &bull; ${escapeHtml(d.wing)}</span>
        </div>
        <div class="rich-meta">
          <span>${escapeHtml(d.room_range)}</span>
          <span>${d.consultation_fee === 0 ? "Free Emergency Triage" : "Fee: ₹" + d.consultation_fee}</span>
          ${nextSlot ? `<span>Next: <strong>${escapeHtml(nextSlot.slot_time)}</strong> (${escapeHtml(nextSlot.doctor_name)})</span>` : ""}
        </div>
      </div>
    `;
  }

  const buttons = [];
  if (options.suggestedTab) {
    const labelMap = { booking: "Book Slot Now", wayfinding: "Trace on Floor Map", register: "Open Fast Check-In", dashboard: "Open Live Queue" };
    buttons.push(`
      <button type="button" class="btn btn-primary btn-sm jump-tab-btn"
              data-tab="${escapeHtml(options.suggestedTab)}"
              data-dept="${options.department ? options.department.id : ""}">
        ${escapeHtml(labelMap[options.suggestedTab] || "Open Module")} &rarr;
      </button>
    `);
  }
  if (options.department && options.suggestedTab !== "wayfinding") {
    buttons.push(`<button type="button" class="btn btn-outline btn-sm jump-map-btn" data-dept="${options.department.id}">Trace Floor Route</button>`);
  }

  msg.innerHTML = `
    ${avatarHtml}
    <div class="msg-bubble">
      <div class="msg-meta">${escapeHtml(meta)}</div>
      <div class="msg-body">${escapeHtml(text)}</div>
      ${richCardHtml}
      ${buttons.length ? `<div class="msg-actions">${buttons.join("")}</div>` : ""}
    </div>
  `;

  box.appendChild(msg);
  box.scrollTop = box.scrollHeight;

  const jumpBtn = msg.querySelector(".jump-tab-btn");
  if (jumpBtn) {
    jumpBtn.addEventListener("click", () => {
      const targetTab = jumpBtn.dataset.tab;
      const deptId = jumpBtn.dataset.dept;
      if (targetTab === "booking" && deptId) {
        state.selectedDeptFilter = String(deptId);
        renderDeptFilterPills();
        renderSlots();
      } else if (targetTab === "wayfinding" && deptId) {
        focusDepartmentOnMap(Number(deptId));
      }
      switchTab(targetTab);
    });
  }

  const mapBtn = msg.querySelector(".jump-map-btn");
  if (mapBtn) {
    mapBtn.addEventListener("click", () => {
      focusDepartmentOnMap(Number(mapBtn.dataset.dept));
      switchTab("wayfinding");
    });
  }
}

function showTypingBubble() {
  const box = document.getElementById("chatMessages");
  const el = document.createElement("div");
  el.className = "msg bot";
  el.id = "typingIndicatorMsg";
  el.innerHTML = `<div class="msg-avatar" aria-hidden="true">AI</div><div class="msg-bubble"><div class="typing-dots"><span></span><span></span><span></span></div></div>`;
  box.appendChild(el);
  box.scrollTop = box.scrollHeight;
}
function removeTypingBubble() { const el = document.getElementById("typingIndicatorMsg"); if (el) el.remove(); }

function speakIfEnabled(text) {
  const toggle = document.getElementById("ttsToggle");
  if (!toggle.checked || !("speechSynthesis" in window)) return;
  window.speechSynthesis.cancel();
  const utterance = new SpeechSynthesisUtterance(text);
  utterance.rate = 1.03;
  window.speechSynthesis.speak(utterance);
}

function renderCycle(cycleList, latencyMs, intentLabel, confidence) {
  const container = document.getElementById("cycleStages");
  const badge = document.getElementById("cycleLatencyBadge");
  if (!cycleList || !cycleList.length) return;
  badge.textContent = `${latencyMs} ms`;
  const pct = Math.round((confidence || 0) * 100);
  document.getElementById("confidenceMeterWrap").classList.remove("hidden");
  document.getElementById("confIntentText").textContent = intentLabel || "Intent";
  document.getElementById("confPctText").textContent = `${pct}%`;
  document.getElementById("confFill").style.width = `${Math.max(pct, 6)}%`;

  container.innerHTML = cycleList.map((item, idx) => {
    const num = String(idx + 1).padStart(2, "0");
    const title = item.stage.replace(/^\d+\s*/, "");
    return `
      <div class="pipe-node" style="animation-delay:${idx * 75}ms">
        <div class="pipe-rail">
          <span class="pipe-badge">${num}</span>
          ${idx < cycleList.length - 1 ? `<span class="pipe-line"></span>` : ""}
        </div>
        <div class="pipe-content"><strong>${escapeHtml(title)}</strong><span>${escapeHtml(item.detail)}</span></div>
      </div>
    `;
  }).join("");
}

function populateFeedbackSelect() {
  document.getElementById("fbCorrectSelect").innerHTML = Object.entries(state.intentLabels)
    .map(([key, label]) => `<option value="${escapeHtml(key)}">${escapeHtml(label)}</option>`).join("");
}

function updateFeedbackBox(query, intent, intentLabel) {
  state.lastQuery = query;
  state.lastPredictedIntent = intent;
  document.getElementById("feedbackEmpty").classList.add("hidden");
  document.getElementById("feedbackFormWrap").classList.remove("hidden");
  document.getElementById("fbEditorWrap").classList.add("hidden");
  document.getElementById("fbQueryText").textContent = query;
  document.getElementById("fbPredictedText").textContent = intentLabel;
  document.getElementById("fbCorrectSelect").value = intent;
  const statusEl = document.getElementById("fbStatus");
  statusEl.textContent = "";
  statusEl.className = "inline-alert";
}

async function sendChatQuery(query, sensorType = "text") {
  const trimmed = query.trim();
  if (!trimmed) return;
  appendChatMessage("user", trimmed, `Patient • ${sensorType}`);
  showTypingBubble();
  setOrbState("thinking", "Analyzing intent & checking live hospital database...");

  const { ok, data } = await apiJson("/api/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ query: trimmed, sensor_type: sensorType }),
  });

  removeTypingBubble();
  if (!ok) {
    setOrbState("idle", "Ready for your next request.");
    showToast(data.error || "Could not process query.", "err");
    return;
  }

  const isEmergency = data.intent === "emergency";
  setOrbState(
    isEmergency ? "emergency" : "idle",
    isEmergency ? "EMERGENCY PROTOCOL ACTIVE — Directing immediately to Trauma Bay!" : `Routed to ${data.intent_label} in ${data.response_time_ms} ms.`
  );

  const confPct = Math.round((data.confidence || 0) * 100);
  const meta = `Reception AI • ${data.intent_label} (${confPct}%) • ${data.response_time_ms} ms`;
  appendChatMessage("bot", data.reply, meta, {
    emergency: isEmergency,
    suggestedTab: data.suggested_tab,
    department: data.department,
    slots: data.slots,
  });

  renderCycle(data.cycle, data.response_time_ms, data.intent_label, data.confidence);
  updateFeedbackBox(data.query, data.intent, data.intent_label);
  updateMetrics(data.metrics);
  updateModelStats(data.model_stats);
  speakIfEnabled(data.reply);
}

function setupVoiceSensor() {
  const voiceBtn = document.getElementById("voiceBtn");
  const voiceStatus = document.getElementById("voiceStatus");
  const waveBar = document.getElementById("voiceWaveBar");
  const livePreview = document.getElementById("voiceLivePreview");
  const doneBtn = document.getElementById("voiceDoneBtn");
  const chatInput = document.getElementById("chatInput");
  const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;

  if (!SpeechRecognition) {
    voiceBtn.title = "Voice input requires Chrome, Edge, or Safari";
    voiceBtn.addEventListener("click", () => { voiceStatus.textContent = "Speech recognition unavailable in this browser. Try Chrome or Safari."; });
    return;
  }

  let recognition = null;
  let listening = false;
  let capturedText = "";
  let hasSubmitted = false;
  let silenceTimer = null;

  function finishAndSubmitVoice() {
    clearTimeout(silenceTimer);
    if (hasSubmitted) return;
    const finalQuery = capturedText.trim();
    hasSubmitted = true;
    listening = false;
    waveBar.classList.add("hidden");
    voiceBtn.classList.remove("listening");
    voiceBtn.querySelector("span").textContent = "Mic";
    if (finalQuery) {
      chatInput.value = "";
      voiceStatus.textContent = "";
      sendChatQuery(finalQuery, "voice");
    } else {
      setOrbState("idle", "No speech captured. Tap Mic or type your query.");
      voiceStatus.textContent = "No speech detected. Tap Mic and speak clearly.";
    }
  }

  window.cancelActiveVoice = () => {
    hasSubmitted = true;
    clearTimeout(silenceTimer);
    if (recognition && listening) { try { recognition.abort(); } catch (_) {} }
    listening = false;
    waveBar.classList.add('hidden');
    voiceBtn.classList.remove('listening');
    voiceBtn.querySelector('span').textContent = 'Mic';
  };

  function stopRecognitionCleanly() {
    clearTimeout(silenceTimer);
    if (recognition && listening) { try { recognition.stop(); } catch (_) {} }
  }

  doneBtn.addEventListener("click", () => { stopRecognitionCleanly(); finishAndSubmitVoice(); });

  voiceBtn.addEventListener("click", () => {
    if (listening) { stopRecognitionCleanly(); finishAndSubmitVoice(); return; }
    if ("speechSynthesis" in window) window.speechSynthesis.cancel();

    recognition = new SpeechRecognition();
    recognition.lang = "en-IN";
    recognition.continuous = false;
    recognition.interimResults = true;
    recognition.maxAlternatives = 1;
    capturedText = "";
    hasSubmitted = false;

    recognition.onstart = () => {
      listening = true;
      voiceBtn.classList.add("listening");
      voiceBtn.querySelector("span").textContent = "Stop";
      waveBar.classList.remove("hidden");
      livePreview.textContent = "Listening... speak clearly";
      voiceStatus.textContent = "";
      setOrbState("listening", "Voice sensor active — listening to patient speech...");
    };

    recognition.onresult = (event) => {
      let fullText = "";
      for (let i = 0; i < event.results.length; i++) fullText += event.results[i][0].transcript;
      capturedText = fullText.trim();
      if (capturedText) {
        livePreview.textContent = `"${capturedText}"`;
        chatInput.value = capturedText;
      }
      clearTimeout(silenceTimer);
      silenceTimer = setTimeout(() => stopRecognitionCleanly(), 1300);
    };

    recognition.onerror = (event) => {
      clearTimeout(silenceTimer);
      listening = false;
      waveBar.classList.add("hidden");
      voiceBtn.classList.remove("listening");
      voiceBtn.querySelector("span").textContent = "Mic";
      setOrbState("idle", "Ready for your next request.");
      if (event.error !== "aborted") voiceStatus.textContent = `Mic issue (${event.error}). You can type below anytime.`;
      hasSubmitted = true;
    };

    recognition.onend = () => finishAndSubmitVoice();
    recognition.start();
  });
}

function updateDigitCounter(inputId, counterId) {
  const el = document.getElementById(inputId);
  const digits = el.value.replace(/\D/g, "").slice(0, 10);
  el.value = digits;
  const counter = document.getElementById(counterId);
  counter.textContent = `${digits.length}/10`;
  counter.classList.toggle("valid", digits.length === 10);
}

function renderRecentPatients(patients) {
  const tbody = document.getElementById("recentPatientsBody");
  const filterVal = (document.getElementById("staffPatientSearch")?.value || "").toLowerCase().trim();
  const filtered = (patients || []).filter((p) => !filterVal || p.full_name.toLowerCase().includes(filterVal) || p.patient_code.toLowerCase().includes(filterVal) || p.phone.includes(filterVal));
  if (!filtered.length) {
    tbody.innerHTML = `<tr><td colspan="6" class="muted center">No matching patients found.</td></tr>`;
    return;
  }

  tbody.innerHTML = filtered.map((p) => `
    <tr>
      <td><span class="clickable-code mono" data-code="${escapeHtml(p.patient_code)}">${escapeHtml(p.patient_code)}</span></td>
      <td><strong>${escapeHtml(p.full_name)}</strong></td>
      <td>${escapeHtml(p.age)} / ${escapeHtml(p.gender)}</td>
      <td class="mono">${escapeHtml(p.phone)}</td>
      <td><span class="tag">${escapeHtml(p.blood_group)}</span></td>
      <td><button type="button" class="btn btn-danger-ghost btn-sm delete-patient-btn" data-code="${escapeHtml(p.patient_code)}" data-name="${escapeHtml(p.full_name)}">Delete</button></td>
    </tr>
  `).join("");

  tbody.querySelectorAll(".clickable-code").forEach((el) => {
    el.addEventListener("click", () => { document.getElementById("bookPatientInput").value = el.dataset.code; verifyBookingPatient(); switchTab("booking"); });
  });

  tbody.querySelectorAll(".delete-patient-btn").forEach((btn) => {
    btn.addEventListener("click", async () => {
      if (!window.confirm(`Permanently erase ${btn.dataset.name} (${btn.dataset.code}) and release any booked doctor slots?`)) return;
      const { ok, data } = await apiJson(`/api/patients/${encodeURIComponent(btn.dataset.code)}`, { method: "DELETE" });
      if (!ok || !data.ok) { showToast(data.error || "Could not delete patient.", "err"); return; }
      state.staffPatients = data.recent_patients || [];
      state.slots = data.slots || state.slots;
      if (state.latestReceipt && String(state.latestReceipt.patient_code || "").toLowerCase() === btn.dataset.code.toLowerCase()) {
        state.latestReceipt = null;
        document.getElementById("receiptCard").classList.add("hidden");
        document.getElementById("receiptEmpty").classList.remove("hidden");
        document.getElementById("printSlipBtn").classList.add("hidden");
        const pc = document.getElementById("printContainer");
        if (pc) pc.innerHTML = "";
      }
      renderRecentPatients(state.staffPatients);
      renderDeptFilterPills();
      renderSlots();
      renderDashboardData(data);
      showToast(data.message, "ok");
    });
  });
}

let isRegisterInFlight = false;
async function handleRegistrationSubmit(e) {
  e.preventDefault();
  if (isRegisterInFlight) return;
  isRegisterInFlight = true;
  const submitBtn = e.target.querySelector('button[type="submit"]');
  if (submitBtn) submitBtn.disabled = true;
  const alertEl = document.getElementById("regAlert");
  alertEl.textContent = "";
  alertEl.className = "inline-alert";
  const consentChecked = document.getElementById("regConsent").checked;
  if (!consentChecked) { isRegisterInFlight = false; if (submitBtn) submitBtn.disabled = false; alertEl.textContent = "Please check the privacy consent box before registering."; alertEl.classList.add("err"); return; }

  const payload = {
    full_name: document.getElementById("regName").value,
    age: document.getElementById("regAge").value,
    gender: document.getElementById("regGender").value,
    phone: document.getElementById("regPhone").value,
    blood_group: document.getElementById("regBlood").value,
    emergency_contact: document.getElementById("regEmergency").value,
    consent: consentChecked,
  };

  const { ok, data } = await apiJson("/api/patients", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });

  isRegisterInFlight = false;
  if (submitBtn) submitBtn.disabled = false;
  if (!ok || !data.ok) {
    alertEl.textContent = data.error || "Registration failed.";
    alertEl.classList.add("err");
    showToast(data.error || "Please check registration fields.", "err");
    return;
  }

  alertEl.textContent = data.message;
  alertEl.classList.add("ok");
  showToast(data.message, "ok");
  fireConfetti();

  const p = data.patient;
  syncHoloPassPreview(p);
  document.getElementById("bookPatientInput").value = p.patient_code;
  const verifyEl = document.getElementById("patientVerifyStatus");
  verifyEl.textContent = `Verified: ${p.patient_code} (Ready to book)`;
  verifyEl.className = "verify-line ok small";

  if (state.isStaff) { state.staffPatients = data.recent_patients || []; renderRecentPatients(state.staffPatients); }
  updateMetrics(data.metrics);
  resetIntakeControls();
}

async function handleSelfEraseSubmit(e) {
  e.preventDefault();
  const alertEl = document.getElementById("eraseAlert");
  alertEl.textContent = "";
  alertEl.className = "inline-alert";
  const patientCode = document.getElementById("erasePatientCode").value.trim();
  const phone = document.getElementById("erasePhone").value.replace(/\D/g, "");
  if (!window.confirm(`Permanently erase record ${patientCode} and cancel any active bookings?`)) return;

  const { ok, data } = await apiJson("/api/patients/erase", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ patient_code: patientCode, phone }),
  });

  if (!ok || !data.ok) {
    alertEl.textContent = data.error || "Erasure failed.";
    alertEl.classList.add("err");
    showToast(data.error || "Verification failed.", "err");
    return;
  }

  alertEl.textContent = data.message;
  alertEl.classList.add("ok");
  showToast(data.message, "ok");
  state.slots = data.slots || state.slots;
  renderDeptFilterPills();
  renderSlots();
  renderDashboardData(data);
  // Clear stale patient verification in Smart Booking if it matched the erased patient
  const bookInp = document.getElementById("bookPatientInput");
  if (bookInp && bookInp.value.trim().toLowerCase() === patientCode.toLowerCase()) {
    bookInp.value = "";
    document.getElementById("patientVerifyStatus").textContent = "";
  }
  // Clear stale boarding pass if it belonged to erased patient
  if (state.latestReceipt && String(state.latestReceipt.patient_code || "").toLowerCase() === patientCode.toLowerCase()) {
    state.latestReceipt = null;
    document.getElementById("receiptCard").classList.add("hidden");
    document.getElementById("receiptEmpty").classList.remove("hidden");
    document.getElementById("printSlipBtn").classList.add("hidden");
    const pc = document.getElementById("printContainer");
    if (pc) pc.innerHTML = "";
  }
  syncHoloPassPreview(null);
  e.target.reset();
}

function renderDeptFilterPills() {
  const container = document.getElementById("deptPills");
  const counts = {};
  state.slots.forEach((s) => { counts[s.department_id] = (counts[s.department_id] || 0) + 1; });
  const allPill = `<button type="button" class="dept-pill ${state.selectedDeptFilter === "" ? "active" : ""}" data-dept="">All (${state.slots.length})</button>`;
  const deptPills = state.departments.map((d) => {
    const active = String(state.selectedDeptFilter) === String(d.id) ? "active" : "";
    return `<button type="button" class="dept-pill ${active}" data-dept="${d.id}">${escapeHtml(d.name)} (${counts[d.id] || 0})</button>`;
  }).join("");
  container.innerHTML = allPill + deptPills;
  container.querySelectorAll(".dept-pill").forEach((btn) => {
    btn.addEventListener("click", () => { state.selectedDeptFilter = btn.dataset.dept; renderDeptFilterPills(); renderSlots(); });
  });
}

function getInitials(name) {
  return String(name || "DR").replace(/^Dr\.?\s*/i, "").split(/\s+/).slice(0, 2).map((w) => w[0] || "").join("").toUpperCase();
}

function renderSlots() {
  const filtered = state.selectedDeptFilter ? state.slots.filter((s) => String(s.department_id) === String(state.selectedDeptFilter)) : state.slots;
  document.getElementById("slotsCountLabel").textContent = `${filtered.length} open slots`;
  const container = document.getElementById("slotsGrid");

  if (!filtered.length) {
    container.innerHTML = `<div class="muted small">No open slots left for this department.</div>`;
    state.selectedSlotId = null;
    updateSelectedSlotUI();
    return;
  }
  if (!filtered.some((s) => s.slot_id === state.selectedSlotId)) state.selectedSlotId = null;

  const byDoctor = new Map();
  filtered.forEach((s) => {
    if (!byDoctor.has(s.doctor_id)) {
      byDoctor.set(s.doctor_id, { doctor_name: s.doctor_name, qualification: s.qualification, department_name: s.department_name, room_no: s.room_no, fee: s.consultation_fee, slots: [] });
    }
    byDoctor.get(s.doctor_id).slots.push(s);
  });

  container.innerHTML = Array.from(byDoctor.values()).map((doc) => `
    <div class="doc-card">
      <div class="doc-card-head">
        <div class="doc-avatar">${escapeHtml(getInitials(doc.doctor_name))}</div>
        <div class="doc-info"><strong>${escapeHtml(doc.doctor_name)}</strong><span>${escapeHtml(doc.qualification || doc.department_name)}</span></div>
        <div class="doc-badges">
          <span class="mini-badge">Room ${escapeHtml(doc.room_no)}</span>
          <span class="mini-badge badge-fee mono">${doc.fee === 0 ? "Free" : "₹" + doc.fee}</span>
        </div>
      </div>
      <div class="time-chip-grid">
        ${doc.slots.map((s) => `<button type="button" class="slot-chip mono ${s.slot_id === state.selectedSlotId ? "selected" : ""}" data-slot-id="${s.slot_id}">${escapeHtml(s.slot_time)}</button>`).join("")}
      </div>
    </div>
  `).join("");

  container.querySelectorAll(".slot-chip").forEach((chip) => {
    chip.addEventListener("click", () => { state.selectedSlotId = Number(chip.dataset.slotId); renderSlots(); updateSelectedSlotUI(); });
  });
  updateSelectedSlotUI();
}

function updateSelectedSlotUI() {
  const banner = document.getElementById("selectedSlotSummary");
  const confirmBtn = document.getElementById("confirmBookingBtn");
  const slot = state.slots.find((s) => s.slot_id === state.selectedSlotId);
  if (!slot) { banner.classList.add("hidden"); confirmBtn.disabled = true; return; }
  banner.textContent = `Ready to Lock: ${slot.slot_time} • ${slot.doctor_name} (${slot.department_name}, Room ${slot.room_no}, ${slot.consultation_fee === 0 ? "Free Triage" : "₹" + slot.consultation_fee})`;
  banner.classList.remove("hidden");
  confirmBtn.disabled = false;
}

async function verifyBookingPatient() {
  const val = document.getElementById("bookPatientInput").value.trim();
  const statusEl = document.getElementById("patientVerifyStatus");
  if (!val) { statusEl.textContent = "Enter a Patient ID (PAT-1001) or 10-digit mobile number."; statusEl.className = "verify-line err small"; return; }
  const { ok, data } = await apiJson(`/api/patients/lookup?q=${encodeURIComponent(val)}`);
  if (!ok || !data.ok) { statusEl.textContent = data.error || "Patient not found."; statusEl.className = "verify-line err small"; return; }
  const p = data.patient;
  statusEl.textContent = data.masked
    ? `Verified (Privacy Masked): ${p.full_name} • ${p.patient_code} • ${p.phone}`
    : `Verified (Staff): ${p.full_name} (${p.patient_code}, ${p.age}/${p.gender}, Blood: ${p.blood_group})`;
  statusEl.className = "verify-line ok small";
}

function buildReceiptHtml(r) {
  return `
    <div class="bp-top">
      <div>
        <span class="bp-kicker">OPD BOARDING PASS</span>
        <div class="bp-hosp">Hospital Reception Assistant AI</div>
        <div class="small muted mono">${escapeHtml(r.booked_at)}</div>
      </div>
      <div class="bp-token-box">
        <span>QUEUE TOKEN</span>
        <strong class="mono">${escapeHtml(r.token_number)}</strong>
      </div>
    </div>
    <div class="bp-divider" aria-hidden="true"></div>
    <div class="bp-grid">
      <div><span>PATIENT</span><strong>${escapeHtml(r.patient_name)}</strong></div>
      <div><span>PATIENT ID</span><strong class="mono">${escapeHtml(r.patient_code)}</strong></div>
      <div><span>DEPARTMENT</span><strong>${escapeHtml(r.department_name)}</strong></div>
      <div><span>TIME SLOT</span><strong class="mono">${escapeHtml(r.slot_time)}</strong></div>
      <div><span>DOCTOR</span><strong>${escapeHtml(r.doctor_name)}</strong></div>
      <div><span>LOCATION</span><strong>Room ${escapeHtml(r.room_no)} (${escapeHtml(r.floor)})</strong></div>
      <div><span>FEE</span><strong class="mono">${r.consultation_fee === 0 ? "Waived" : "₹" + escapeHtml(r.consultation_fee)}</strong></div>
      <div><span>STATUS</span><strong>${escapeHtml(r.status)}</strong></div>
    </div>
    ${r.symptoms ? `<div class="bp-note"><strong>Visit Note:</strong> ${escapeHtml(r.symptoms)}</div>` : ""}
    <div class="bp-route"><strong>Turn-by-Turn Route:</strong> ${escapeHtml(r.directions)}</div>
    <div class="bp-bottom">
      <div class="bp-barcode" aria-hidden="true"></div>
      ${buildMiniQrSvg(r.token_number + r.booked_at)}
    </div>
  `;
}

function printReceipt(receipt) {
  if (!receipt) return;
  document.getElementById("printContainer").innerHTML = `<div class="boarding-pass">${buildReceiptHtml(receipt)}</div>`;
  window.print();
}

let isBookingInFlight = false;
async function confirmBooking() {
  if (isBookingInFlight) return;
  isBookingInFlight = true;
  const confirmBtn = document.getElementById('confirmBookingBtn');
  if (confirmBtn) confirmBtn.disabled = true;
  const alertEl = document.getElementById("bookAlert");
  alertEl.textContent = "";
  alertEl.className = "inline-alert";
  const { ok, data } = await apiJson("/api/appointments", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      patient_identifier: document.getElementById("bookPatientInput").value.trim(),
      slot_id: state.selectedSlotId,
      symptoms: document.getElementById("bookSymptoms").value.trim(),
    }),
  });
  isBookingInFlight = false;
  if (!ok || !data.ok) {
    updateSelectedSlotUI();
    alertEl.textContent = data.error || "Could not book slot.";
    alertEl.classList.add("err");
    showToast(data.error || "Booking failed.", "err");
    return;
  }

  alertEl.textContent = data.message;
  alertEl.classList.add("ok");
  showToast(data.message, "ok");
  fireConfetti();

  state.slots = data.slots;
  state.selectedSlotId = null;
  state.latestReceipt = data.receipt;
  renderDeptFilterPills();
  renderSlots();
  renderDashboardData(data);

  document.getElementById("receiptEmpty").classList.add("hidden");
  const receiptEl = document.getElementById("receiptCard");
  receiptEl.innerHTML = buildReceiptHtml(data.receipt);
  receiptEl.classList.remove("hidden");
  document.getElementById("printSlipBtn").classList.remove("hidden");
  document.getElementById("bookSymptoms").value = "";
}

function highlightBlueprint(dept) {
  const zones = document.querySelectorAll("#hospitalFloorSvg .map-zone");
  const elevs = document.querySelectorAll("#hospitalFloorSvg .elev-pod");
  const routeGroup = document.getElementById("navRouteGroup");
  const haloEl = document.getElementById("routeHaloPath");
  const pathEl = document.getElementById("animatedRoutePath");
  const dotEl = document.getElementById("routeDestDot");
  const rippleEl = document.getElementById("routeDestRipple");
  const walkerMotion = document.getElementById("walkerMotion");
  const quickBookBtn = document.getElementById("mapQuickBookBtn");
  const replayBtn = document.getElementById("mapReplayBtn");
  const walkBadge = document.getElementById("mapWalkBadge");
  const stepsBar = document.getElementById("routeStepsBar");

  zones.forEach((z) => z.classList.remove("active-zone"));
  elevs.forEach((e) => e.classList.remove("elev-active"));

  if (!dept) {
    routeGroup.classList.add("hidden");
    quickBookBtn.classList.add("hidden");
    replayBtn.classList.add("hidden");
    walkBadge.classList.add("hidden");
    stepsBar.classList.add("hidden");
    document.getElementById("mapFloorTitle").textContent = "Select any Wing or Department to Trace Path";
    document.getElementById("mapRouteBanner").textContent = "Start: Main Reception Lobby (GF)";
    return;
  }

  zones.forEach((z) => { if (z.dataset.wing === dept.wing) z.classList.add("active-zone"); });

  const route = WING_PATHS[dept.wing];
  if (route) {
    if (route.elev && dept.floor !== "Ground Floor") {
      elevs.forEach((e) => { if (e.dataset.elev === route.elev) e.classList.add("elev-active"); });
    }

    routeGroup.classList.remove("hidden", "emg-route");
    if (route.emg) routeGroup.classList.add("emg-route");

    haloEl.setAttribute("d", route.d);
    pathEl.setAttribute("d", route.d);
    dotEl.setAttribute("cx", route.x);
    dotEl.setAttribute("cy", route.y);
    rippleEl.setAttribute("cx", route.x);
    rippleEl.setAttribute("cy", route.y);

    const len = pathEl.getTotalLength ? pathEl.getTotalLength() : 320;
    pathEl.style.transition = "none";
    pathEl.style.strokeDasharray = `${len}`;
    pathEl.style.strokeDashoffset = `${len}`;
    pathEl.getBoundingClientRect();
    pathEl.style.transition = "stroke-dashoffset 0.72s cubic-bezier(0.22, 1, 0.36, 1)";
    pathEl.style.strokeDashoffset = "0";

    walkerMotion.setAttribute("path", route.d);
    if (walkerMotion.beginElement) {
      try { walkerMotion.beginElement(); } catch (_) {}
    }

    walkBadge.textContent = dept.floor === "Ground Floor" && !route.emg ? "Ground Floor • ~1 min" : route.walk;
    walkBadge.classList.remove("hidden");

    const transitStep = dept.floor === "Ground Floor"
      ? route.transit
      : `Take Central Elevator ${route.elev || "A"} to ${dept.floor}`;

    stepsBar.innerHTML = `
      <div class="route-step-card">
        <span class="route-step-num">01</span>
        <div><strong>Start at Main Reception</strong><span>Ground Floor Main Lobby Desk</span></div>
      </div>
      <div class="route-step-card">
        <span class="route-step-num">02</span>
        <div><strong>Follow Guided Path</strong><span>${escapeHtml(transitStep)}</span></div>
      </div>
      <div class="route-step-card">
        <span class="route-step-num">03</span>
        <div><strong>Arrive at ${escapeHtml(dept.name)}</strong><span>${escapeHtml(dept.wing)} &bull; ${escapeHtml(dept.room_range)}</span></div>
      </div>
    `;
    stepsBar.classList.remove("hidden");
  }

  document.getElementById("mapFloorTitle").textContent = `${dept.name} — ${dept.floor}, ${dept.wing} (${dept.room_range})`;
  document.getElementById("mapRouteBanner").textContent = dept.directions;
  quickBookBtn.dataset.deptId = dept.id;
  quickBookBtn.classList.remove("hidden");
  replayBtn.classList.remove("hidden");
}

function focusDepartmentOnMap(deptId) {
  const dept = state.departments.find((d) => d.id === deptId);
  if (!dept) return;
  state.selectedWayfindingDeptId = dept.id;
  state.selectedFloor = "all";
  document.querySelectorAll(".floor-pill").forEach((p) => p.classList.toggle("active", p.dataset.floor === "all"));
  document.getElementById("wayfindingSearch").value = "";
  renderWayfinding();
  highlightBlueprint(dept);
}

function renderWayfinding() {
  const q = document.getElementById("wayfindingSearch").value.toLowerCase().trim();
  const filtered = state.departments.filter((d) => {
    const matchFloor = state.selectedFloor === "all" || d.floor === state.selectedFloor;
    const matchText = !q || d.name.toLowerCase().includes(q) || d.floor.toLowerCase().includes(q) || d.wing.toLowerCase().includes(q) || d.room_range.toLowerCase().includes(q);
    return matchFloor && matchText;
  });

  const grid = document.getElementById("wayfindingGrid");
  if (!filtered.length) { grid.innerHTML = `<div class="muted small">No matching departments found.</div>`; return; }

  grid.innerHTML = filtered.map((d) => {
    const isEmergency = d.name.toLowerCase().includes("emergency");
    const isSelected = d.id === state.selectedWayfindingDeptId;
    return `
      <div class="dept-card ${isEmergency ? "emergency-card" : ""} ${isSelected ? "selected-dept" : ""}" data-dept-id="${d.id}">
        <div class="dept-top"><h3>${escapeHtml(d.name)}</h3><span class="tag mono">${escapeHtml(d.token_prefix)}</span></div>
        <div class="dept-loc">${escapeHtml(d.floor)} &bull; ${escapeHtml(d.wing)} &bull; ${escapeHtml(d.room_range)}</div>
        <p class="dept-dir">${escapeHtml(d.directions)}</p>
        <div class="dept-foot"><span>${escapeHtml(d.open_hours)}</span><strong class="mono">${d.consultation_fee === 0 ? "Free Triage" : "₹" + d.consultation_fee}</strong></div>
      </div>
    `;
  }).join("");

  grid.querySelectorAll(".dept-card").forEach((card) => {
    card.addEventListener("click", () => {
      const id = Number(card.dataset.deptId);
      state.selectedWayfindingDeptId = id;
      renderWayfinding();
      highlightBlueprint(state.departments.find((d) => d.id === id));
    });
  });
}

function renderDashboardData(data) {
  if (typeof data.is_staff === "boolean") applyStaffModeUI(data.is_staff);
  if (data.metrics) updateMetrics(data.metrics);
  if (data.model_stats) updateModelStats(data.model_stats);

  if (data.queue_summary) {
    document.getElementById("queueTableBody").innerHTML = data.queue_summary.map((q) => {
      const total = q.total_slots || Math.max(q.open_slots, 1);
      const pct = Math.round((q.open_slots / total) * 100);
      let waitBadge = `<span class="wait-pill wait-ok">~${q.est_wait_mins} min</span>`;
      if (q.department_name === "Emergency & Trauma") waitBadge = `<span class="wait-pill wait-emg">Immediate</span>`;
      else if (q.est_wait_mins === 0) waitBadge = `<span class="wait-pill wait-ok">No wait</span>`;
      else if (q.est_wait_mins >= 18) waitBadge = `<span class="wait-pill wait-warn">~${q.est_wait_mins} min</span>`;
      return `
        <tr>
          <td><strong>${escapeHtml(q.department_name)}</strong><div class="small muted">${escapeHtml(q.floor)}, ${escapeHtml(q.wing)}</div></td>
          <td class="mono">${q.active_tokens}</td>
          <td><div class="cap-wrap"><div class="cap-bar"><div class="cap-fill" style="width:${pct}%"></div></div><span class="small muted mono">${q.open_slots}/${total}</span></div></td>
          <td>${waitBadge}</td>
        </tr>
      `;
    }).join("");
  }

  if (data.recent_appointments) {
    const head = document.getElementById("recentApptsHead");
    const aBody = document.getElementById("recentApptsBody");
    const clearCancelledBtn = document.getElementById("clearCancelledBtn");

    if (state.isStaff) {
      clearCancelledBtn.classList.toggle("hidden", !data.recent_appointments.some((a) => a.status === "Cancelled"));
      head.innerHTML = `<tr><th>Token</th><th>Patient</th><th>Department</th><th>Slot</th><th>Status</th><th>Actions</th></tr>`;
      if (!data.recent_appointments.length) {
        aBody.innerHTML = `<tr><td colspan="6" class="muted center">No appointments booked yet.</td></tr>`;
      } else {
        aBody.innerHTML = data.recent_appointments.map((a) => {
          const isConfirmed = a.status === "Confirmed";
          return `
            <tr>
              <td><strong class="mono">${escapeHtml(a.token_number)}</strong></td>
              <td>${escapeHtml(a.patient_name)} <span class="muted mono">(${escapeHtml(a.patient_code)})</span></td>
              <td>${escapeHtml(a.department_name)}</td>
              <td class="mono">${escapeHtml(a.slot_time)}</td>
              <td><span class="status-pill ${isConfirmed ? "status-confirmed" : "status-cancelled"}">${escapeHtml(a.status)}</span></td>
              <td class="action-cell">
                <button type="button" class="btn btn-outline btn-sm reprint-btn" data-token="${escapeHtml(a.token_number)}">Print</button>
                ${isConfirmed
                  ? `<button type="button" class="btn btn-danger-ghost btn-sm cancel-btn" data-token="${escapeHtml(a.token_number)}">Cancel</button>`
                  : `<button type="button" class="btn btn-danger-ghost btn-sm delete-appt-btn" data-token="${escapeHtml(a.token_number)}">Delete</button>`}
              </td>
            </tr>
          `;
        }).join("");

        aBody.querySelectorAll(".reprint-btn").forEach((btn) => {
          btn.addEventListener("click", async () => {
            const { ok, data: r } = await apiJson(`/api/appointments/${encodeURIComponent(btn.dataset.token)}`);
            if (ok && r.ok) printReceipt(r.receipt);
          });
        });
        aBody.querySelectorAll(".cancel-btn").forEach((btn) => {
          btn.addEventListener("click", async () => {
            if (btn.disabled) return;
            btn.disabled = true;
            const { ok, data: r } = await apiJson(`/api/appointments/${encodeURIComponent(btn.dataset.token)}/cancel`, { method: "POST" });
            if (!ok || !r.ok) { showToast(r.error || "Could not cancel.", "err"); return; }
            state.slots = r.slots; renderDeptFilterPills(); renderSlots(); renderDashboardData(r); showToast(r.message, "ok");
          });
        });
        aBody.querySelectorAll(".delete-appt-btn").forEach((btn) => {
          btn.addEventListener("click", async () => {
            if (btn.disabled) return;
            btn.disabled = true;
            const { ok, data: r } = await apiJson(`/api/appointments/${encodeURIComponent(btn.dataset.token)}`, { method: "DELETE" });
            if (!ok || !r.ok) { showToast(r.error || "Could not delete.", "err"); return; }
            state.slots = r.slots; renderDeptFilterPills(); renderSlots(); renderDashboardData(r); showToast(r.message, "ok");
          });
        });
      }
    } else {
      clearCancelledBtn.classList.add("hidden");
      head.innerHTML = `<tr><th>Token</th><th>Department</th><th>Doctor &amp; Room</th><th>Slot</th><th>Status</th></tr>`;
      if (!data.recent_appointments.length) {
        aBody.innerHTML = `<tr><td colspan="5" class="muted center">No active queue tokens yet.</td></tr>`;
      } else {
        aBody.innerHTML = data.recent_appointments.map((a) => `
          <tr>
            <td><strong class="mono">${escapeHtml(a.token_number)}</strong></td>
            <td>${escapeHtml(a.department_name)}</td>
            <td>${escapeHtml(a.doctor_name)} (Room ${escapeHtml(a.room_no)})</td>
            <td class="mono">${escapeHtml(a.slot_time)}</td>
            <td><span class="status-pill ${a.status === "Confirmed" ? "status-confirmed" : "status-cancelled"}">${escapeHtml(a.status)}</span></td>
          </tr>
        `).join("");
      }
    }
  }

  if (data.feedback_history) {
    const fBody = document.getElementById("feedbackLogBody");
    fBody.innerHTML = !data.feedback_history.length
      ? `<tr><td colspan="3" class="muted center">No feedback corrections submitted yet.</td></tr>`
      : data.feedback_history.map((f) => `<tr><td>${escapeHtml(f.user_query)}</td><td class="muted">${escapeHtml(f.predicted_intent)}</td><td><span class="tag">${escapeHtml(f.corrected_intent)}</span></td></tr>`).join("");
  }
}

async function refreshDashboard() {
  const { ok, data } = await apiJson("/api/metrics");
  if (!ok) return;
  renderDashboardData(data);
  if (state.isStaff && data.recent_patients) { state.staffPatients = data.recent_patients; renderRecentPatients(state.staffPatients); }
}

async function lookupToken() {
  const token = document.getElementById("tokenLookupInput").value.trim();
  const out = document.getElementById("tokenLookupResult");
  if (!token) { out.innerHTML = `<div class="inline-alert err">Please enter a token number (e.g. GEN-001).</div>`; return; }
  const { ok, data } = await apiJson(`/api/appointments/${encodeURIComponent(token)}`);
  if (!ok || !data.ok) { out.innerHTML = `<div class="inline-alert err">${escapeHtml(data.error || "Token not found.")}</div>`; return; }
  out.innerHTML = `<div class="boarding-pass" style="margin-top:12px;">${buildReceiptHtml(data.receipt)}<button type="button" id="lookupPrintBtn" class="btn btn-primary full-width" style="margin-top:10px;">Print Visit Slip</button></div>`;
  document.getElementById("lookupPrintBtn").addEventListener("click", () => printReceipt(data.receipt));
}

document.addEventListener("DOMContentLoaded", () => {
  initTheme();
  const isMac = /Mac|iPhone|iPad/i.test(navigator.platform || navigator.userAgent);
  const shortcutLabel = isMac ? "⌘K" : "Ctrl K";
  const kbdEl = document.getElementById("cmdShortcutKey");
  if (kbdEl) kbdEl.textContent = shortcutLabel;
  const chatPlaceholder = document.getElementById("chatInput");
  if (chatPlaceholder) chatPlaceholder.placeholder = `Ask anything... (Press '/' to focus or ${shortcutLabel} for quick search)`;

  startLiveClock();
  startPlasmaOrb();
  setupSpotlightCards();
  setupHolo3DTilt();
  bootstrap();
  setupVoiceSensor();

  document.addEventListener("keydown", (e) => {
    if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") { e.preventDefault(); openCmdPalette(); return; }
    if (e.key === "Escape") { closeStaffModal(); closeCmdPalette(); return; }
    if (e.key === "/" && !["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement.tagName)) {
      e.preventDefault(); switchTab("chat"); document.getElementById("chatInput").focus();
    }
  });

  document.getElementById("openCmdBtn").addEventListener("click", openCmdPalette);
  document.getElementById("cmdSearchInput").addEventListener("input", (e) => renderCmdResults(e.target.value));
  document.getElementById("cmdModal").addEventListener("click", (e) => { if (e.target.id === "cmdModal") closeCmdPalette(); });

  document.getElementById("themeToggleBtn").addEventListener("click", () => {
    applyTheme((document.documentElement.getAttribute("data-theme") || "light") === "dark" ? "light" : "dark");
  });
  document.querySelectorAll(".nav-btn").forEach((btn) => btn.addEventListener("click", () => switchTab(btn.dataset.tab)));
  document.getElementById("clearSessionBtn").addEventListener("click", clearPatientScreen);

  document.getElementById("staffModeBtn").addEventListener("click", () => (state.isStaff ? handleStaffLogout() : openStaffModal()));
  document.getElementById("openStaffFromRegBtn").addEventListener("click", openStaffModal);
  document.getElementById("closeStaffModalBtn").addEventListener("click", closeStaffModal);
  document.getElementById("cancelStaffModalBtn").addEventListener("click", closeStaffModal);
  document.getElementById("staffModal").addEventListener("click", (e) => { if (e.target.id === "staffModal") closeStaffModal(); });
  document.getElementById("staffLoginForm").addEventListener("submit", handleStaffLogin);

  document.getElementById("chatForm").addEventListener("submit", (e) => {
    e.preventDefault();
    if (window.cancelActiveVoice) window.cancelActiveVoice();
    const input = document.getElementById("chatInput");
    sendChatQuery(input.value, "text");
    input.value = "";
  });
  document.getElementById("clearChatBtn").addEventListener("click", () => { resetChatWindow(); showToast("Chat cleared for next patient.", "ok"); });
  document.querySelectorAll(".quick-chip").forEach((chip) => chip.addEventListener("click", () => sendChatQuery(chip.dataset.query, "quick-action")));

  document.getElementById("fbThumbsUpBtn").addEventListener("click", () => {
    const s = document.getElementById("fbStatus");
    s.className = "inline-alert ok"; s.textContent = "Verified accurate! No retraining needed.";
    showToast("Routing verified as accurate.", "ok");
  });
  document.getElementById("fbOpenEditBtn").addEventListener("click", () => document.getElementById("fbEditorWrap").classList.toggle("hidden"));
  document.getElementById("fbSubmitBtn").addEventListener("click", async () => {
    const statusEl = document.getElementById("fbStatus");
    const { ok, data } = await apiJson("/api/feedback", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ user_query: state.lastQuery, predicted_intent: state.lastPredictedIntent, corrected_intent: document.getElementById("fbCorrectSelect").value }),
    });
    statusEl.className = "inline-alert " + (ok && data.ok ? "ok" : "err");
    statusEl.textContent = ok && data.ok ? data.message : (data.error || "Failed to save.");
    if (ok && data.ok) { document.getElementById("fbEditorWrap").classList.add("hidden"); renderDashboardData(data); showToast("Model retrained!", "ok"); }
  });

  document.querySelectorAll("#genderSeg .seg-btn").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll("#genderSeg .seg-btn").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active"); document.getElementById("regGender").value = btn.dataset.val; syncHoloPassPreview(null);
    });
  });
  document.querySelectorAll("#bloodGrid .blood-chip").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.querySelectorAll("#bloodGrid .blood-chip").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active"); document.getElementById("regBlood").value = btn.dataset.val; syncHoloPassPreview(null);
    });
  });
  ["regName", "regAge"].forEach((id) => document.getElementById(id).addEventListener("input", () => syncHoloPassPreview(null)));
  document.getElementById("regPhone").addEventListener("input", () => { updateDigitCounter("regPhone", "phoneCount"); syncHoloPassPreview(null); });
  document.getElementById("regEmergency").addEventListener("input", () => { updateDigitCounter("regEmergency", "emgCount"); syncHoloPassPreview(null); });

  document.getElementById("registerForm").addEventListener("submit", handleRegistrationSubmit);
  document.getElementById("selfEraseForm").addEventListener("submit", handleSelfEraseSubmit);
  document.getElementById("hidePassBtn").addEventListener("click", () => { resetIntakeControls(); syncHoloPassPreview(null); });
  document.getElementById("staffPatientSearch").addEventListener("input", () => renderRecentPatients(state.staffPatients));

  document.getElementById("fillDemoPatientBtn").addEventListener("click", () => {
    const r = String(Math.floor(1000 + Math.random() * 8999));
    document.getElementById("regName").value = "Aarav Sharma";
    document.getElementById("regAge").value = "21";
    document.getElementById("regPhone").value = "987654" + r;
    document.getElementById("regEmergency").value = "912345" + r;
    document.getElementById("regConsent").checked = true;
    document.querySelectorAll("#genderSeg .seg-btn").forEach((b) => b.classList.toggle("active", b.dataset.val === "Male"));
    document.getElementById("regGender").value = "Male";
    document.querySelectorAll("#bloodGrid .blood-chip").forEach((b) => b.classList.toggle("active", b.dataset.val === "O+"));
    document.getElementById("regBlood").value = "O+";
    updateDigitCounter("regPhone", "phoneCount");
    updateDigitCounter("regEmergency", "emgCount");
    syncHoloPassPreview(null);
    showToast("Demo patient loaded — hover over the 3D pass!", "ok");
  });

  document.getElementById("goToBookingBtn").addEventListener("click", () => switchTab("booking"));
  document.getElementById("lookupPatientBtn").addEventListener("click", verifyBookingPatient);
  document.getElementById("confirmBookingBtn").addEventListener("click", confirmBooking);
  document.getElementById("printSlipBtn").addEventListener("click", () => printReceipt(state.latestReceipt));

  document.getElementById("mapReplayBtn").addEventListener("click", () => {
    const dept = state.departments.find((d) => d.id === state.selectedWayfindingDeptId);
    if (dept) highlightBlueprint(dept);
  });

  document.getElementById("mapQuickBookBtn").addEventListener("click", (e) => {
    const deptId = e.currentTarget.dataset.deptId;
    if (deptId) { state.selectedDeptFilter = String(deptId); renderDeptFilterPills(); renderSlots(); }
    switchTab("booking");
  });

  document.querySelectorAll("#hospitalFloorSvg .clickable-zone").forEach((zone) => {
    zone.addEventListener("click", () => {
      const wingDepts = state.departments.filter(
        (d) => d.wing === zone.dataset.wing && (state.selectedFloor === "all" || d.floor === state.selectedFloor)
      );
      const pool = wingDepts.length ? wingDepts : state.departments.filter((d) => d.wing === zone.dataset.wing);
      if (!pool.length) return;
      const curIdx = pool.findIndex((d) => d.id === state.selectedWayfindingDeptId);
      const nextDept = pool[(curIdx + 1) % pool.length];
      state.selectedWayfindingDeptId = nextDept.id;
      renderWayfinding();
      highlightBlueprint(nextDept);
    });
  });

  document.getElementById("wayfindingSearch").addEventListener("input", renderWayfinding);
  document.querySelectorAll(".floor-pill").forEach((pill) => {
    pill.addEventListener("click", () => {
      state.selectedFloor = pill.dataset.floor;
      document.querySelectorAll(".floor-pill").forEach((p) => p.classList.remove("active"));
      pill.classList.add("active");
      renderWayfinding();
    });
  });

  document.getElementById("clearCancelledBtn").addEventListener("click", async () => {
    const { ok, data } = await apiJson("/api/appointments/cancelled", { method: "DELETE" });
    if (!ok || !data.ok) { showToast(data.error || "Could not clear cancelled records.", "err"); return; }
    renderDashboardData(data);
    showToast(data.message, "ok");
  });

  document.getElementById("refreshDashBtn").addEventListener("click", () => { refreshDashboard(); showToast("Live queue & metrics refreshed.", "ok"); });
  document.getElementById("tokenLookupBtn").addEventListener("click", lookupToken);
  document.getElementById("bookPatientInput").addEventListener("keydown", (e) => {
    if (e.key === "Enter") { e.preventDefault(); verifyBookingPatient(); }
  });
  document.getElementById("tokenLookupInput").addEventListener("keydown", (e) => {
    if (e.key === "Enter") { e.preventDefault(); lookupToken(); }
  });
  document.getElementById("cmdSearchInput").addEventListener("keydown", (e) => {
    if (e.key === "Enter") {
      e.preventDefault();
      const first = document.querySelector("#cmdResultsList .cmd-item");
      if (first) first.click();
    }
  });
  document.getElementById("erasePhone").addEventListener("input", (e) => {
    e.target.value = e.target.value.replace(/\D/g, "").slice(0, 10);
  });
  document.getElementById("regAge").addEventListener("input", (e) => {
    e.target.value = e.target.value.replace(/\D/g, "").slice(0, 3);
  });

});
