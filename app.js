const APPOINTMENT_KEY = "clinicAppointments";
const SESSION_KEY = "clinicSession";
const UPLOAD_KEY = "clinicUploads";
const AVAILABILITY_KEY = "clinicDoctorAvailability";
const UNAVAILABLE_KEY = "clinicDoctorUnavailability";
const PATIENT_ALERT_KEY = "clinicPatientAlerts";

const doctorsMaster = [
  { name: "Dr. Aisha Raman", specialty: "General Medicine", from: 9, to: 14 },
  { name: "Dr. Neel Verma", specialty: "Pediatrics", from: 10, to: 16 },
  { name: "Dr. Kavya Menon", specialty: "Dermatology", from: 12, to: 18 },
  { name: "Dr. Rohit Sen", specialty: "Dental", from: 11, to: 17 },
];

function loadJSON(key, fallback = []) {
  try {
    const raw = localStorage.getItem(key);
    return raw ? JSON.parse(raw) : fallback;
  } catch (error) {
    return fallback;
  }
}

function saveJSON(key, value) {
  localStorage.setItem(key, JSON.stringify(value));
}

function getSession() {
  return loadJSON(SESSION_KEY, null);
}

function setSession(session) {
  saveJSON(SESSION_KEY, session);
}

function clearSession() {
  localStorage.removeItem(SESSION_KEY);
}

function loadAppointments() {
  return loadJSON(APPOINTMENT_KEY, []);
}

function saveAppointments(items) {
  saveJSON(APPOINTMENT_KEY, items);
}

function loadUploads() {
  return loadJSON(UPLOAD_KEY, []);
}

function saveUploads(items) {
  saveJSON(UPLOAD_KEY, items);
}

function loadUnavailabilityEvents() {
  return loadJSON(UNAVAILABLE_KEY, []);
}

function saveUnavailabilityEvents(items) {
  saveJSON(UNAVAILABLE_KEY, items);
}

function loadPatientAlerts() {
  return loadJSON(PATIENT_ALERT_KEY, []);
}

function savePatientAlerts(items) {
  saveJSON(PATIENT_ALERT_KEY, items);
}

function todayISO() {
  return new Date().toISOString().split("T")[0];
}

function tomorrowISO() {
  const d = new Date();
  d.setDate(d.getDate() + 1);
  return d.toISOString().split("T")[0];
}

function nowMinutes() {
  const n = new Date();
  return n.getHours() * 60 + n.getMinutes();
}

function timeToMinutes(time24) {
  if (!time24 || !time24.includes(":")) return -1;
  const [h, m] = time24.split(":").map(Number);
  if (Number.isNaN(h) || Number.isNaN(m)) return -1;
  return h * 60 + m;
}

function toDisplayTime(time24) {
  if (!time24 || !time24.includes(":")) return time24 || "-";
  const [h, m] = time24.split(":").map(Number);
  const period = h >= 12 ? "PM" : "AM";
  const hour = ((h + 11) % 12) + 1;
  return `${hour}:${String(m).padStart(2, "0")} ${period}`;
}

function toDateTime(dateISO, time24) {
  return new Date(`${dateISO}T${time24}:00`);
}

function minutesUntil(dateISO, time24) {
  const target = toDateTime(dateISO, time24);
  return Math.round((target.getTime() - Date.now()) / 60000);
}

function normalizeDuration(value) {
  const parsed = Number.parseInt(String(value), 10);
  if (Number.isNaN(parsed)) return 20;
  return Math.max(10, Math.min(40, parsed));
}

function getAppointmentWindow(time24, duration) {
  const start = timeToMinutes(time24);
  const safeDuration = normalizeDuration(duration);
  return {
    start,
    end: start + safeDuration,
    duration: safeDuration,
  };
}

function hasConflict(appointments, candidate, ignoreId = null) {
  const candidateWindow = getAppointmentWindow(candidate.time, candidate.duration);
  if (candidateWindow.start < 0) return true;

  return appointments.some(
    (item) =>
      item.id !== ignoreId &&
      item.status !== "Cancelled" &&
      item.doctor === candidate.doctor &&
      item.date === candidate.date &&
      (() => {
        const window = getAppointmentWindow(item.time, item.duration);
        return candidateWindow.start < window.end && window.start < candidateWindow.end;
      })()
  );
}

function overlapsRange(startA, endA, startB, endB) {
  return startA < endB && startB < endA;
}

function getDoctorUnavailability(doctorName, dateISO) {
  return loadUnavailabilityEvents().filter((event) => event.doctor === doctorName && event.date === dateISO);
}

function getDoctorShift(doctorName) {
  return doctorsMaster.find((doctor) => doctor.name === doctorName);
}

function getAvailableSlotsForDoctor(doctorName, date, duration, ignoreAppointmentId = null) {
  const shift = getDoctorShift(doctorName);
  if (!shift) return [];

  const startMinute = shift.from * 60;
  const endMinute = shift.to * 60;
  const safeDuration = normalizeDuration(duration);
  const slots = [];

  for (let minute = startMinute; minute + safeDuration <= endMinute; minute += 10) {
    const slotTime = `${String(Math.floor(minute / 60)).padStart(2, "0")}:${String(minute % 60).padStart(2, "0")}`;
    const availabilityCheck = isDoctorAvailableForAppointment(doctorName, date, slotTime, safeDuration);
    if (!availabilityCheck.ok) continue;

    const appointments = loadAppointments();
    const conflict = hasConflict(
      appointments,
      { doctor: doctorName, date, time: slotTime, duration: safeDuration },
      ignoreAppointmentId
    );
    if (!conflict) {
      slots.push(slotTime);
    }
  }

  return slots;
}

function getDefaultAvailability() {
  const map = {};
  doctorsMaster.forEach((doctor) => {
    map[doctor.name] = {
      lunchDate: todayISO(),
      lunchStart: "",
      lunchEnd: "",
      tomorrowAvailable: true,
    };
  });
  return map;
}

function loadAvailability() {
  const existing = loadJSON(AVAILABILITY_KEY, null);
  const defaults = getDefaultAvailability();
  if (!existing || typeof existing !== "object") {
    saveJSON(AVAILABILITY_KEY, defaults);
    return defaults;
  }

  const merged = { ...defaults, ...existing };
  saveJSON(AVAILABILITY_KEY, merged);
  return merged;
}

function saveAvailability(map) {
  saveJSON(AVAILABILITY_KEY, map);
}

function getDoctorAvailability(doctorName) {
  const map = loadAvailability();
  return map[doctorName] || {
    lunchDate: todayISO(),
    lunchStart: "",
    lunchEnd: "",
    tomorrowAvailable: true,
  };
}

function isDoctorOnLunchNow(doctorName) {
  const availability = getDoctorAvailability(doctorName);
  const today = todayISO();
  if (availability.lunchDate !== today || !availability.lunchStart || !availability.lunchEnd) {
    return false;
  }

  const now = nowMinutes();
  const start = timeToMinutes(availability.lunchStart);
  const end = timeToMinutes(availability.lunchEnd);
  if (start < 0 || end < 0) return false;

  return now >= start && now < end;
}

function isDoctorAvailableForAppointment(doctorName, date, time, duration) {
  const availability = getDoctorAvailability(doctorName);
  const candidateWindow = getAppointmentWindow(time, duration);
  if (candidateWindow.start < 0) {
    return { ok: false, reason: "Invalid appointment time." };
  }

  if (date === tomorrowISO() && availability.tomorrowAvailable === false) {
    return {
      ok: false,
      reason: "Doctor is marked unavailable for tomorrow.",
    };
  }

  if (date === availability.lunchDate && availability.lunchStart && availability.lunchEnd) {
    const start = timeToMinutes(availability.lunchStart);
    const end = timeToMinutes(availability.lunchEnd);
    const overlapsLunch = candidateWindow.start < end && start < candidateWindow.end;
    if (overlapsLunch) {
      return {
        ok: false,
        reason: `Doctor is on lunch break (${toDisplayTime(availability.lunchStart)}-${toDisplayTime(availability.lunchEnd)}).`,
      };
    }
  }

  const unavailableEvents = getDoctorUnavailability(doctorName, date);
  const blocked = unavailableEvents.find((event) =>
    overlapsRange(candidateWindow.start, candidateWindow.end, event.startMinutes, event.endMinutes)
  );
  if (blocked) {
    return {
      ok: false,
      reason: `Doctor unavailable (${toDisplayTime(blocked.start)}-${toDisplayTime(blocked.end)}).`,
    };
  }

  return { ok: true, reason: "" };
}

function updateSessionUI() {
  const nav = document.querySelector(".nav nav");
  if (!nav) return;

  const existing = nav.querySelector("#logout-link");
  if (existing) existing.remove();

  const session = getSession();
  if (!session) return;

  const logout = document.createElement("a");
  logout.href = "#";
  logout.id = "logout-link";
  logout.textContent = "Logout";
  logout.addEventListener("click", (event) => {
    event.preventDefault();
    clearSession();
    window.location.href = "index.html";
  });
  nav.appendChild(logout);
}

function ensureRole(requiredRole) {
  const session = getSession();
  if (!session || session.role !== requiredRole) {
    const target = window.location.pathname.split("/").pop() || "index.html";
    const redirect = `login.html?role=${encodeURIComponent(requiredRole)}&returnTo=${encodeURIComponent(target)}`;
    window.location.href = redirect;
    return false;
  }
  return true;
}

function bindPatientGateLinks() {
  document.querySelectorAll(".require-patient").forEach((link) => {
    link.addEventListener("click", (event) => {
      const session = getSession();
      if (session && session.role === "patient") return;

      event.preventDefault();
      const href = link.getAttribute("href") || "appointments.html";
      window.location.href = `login.html?role=patient&returnTo=${encodeURIComponent(href)}`;
    });
  });
}

function renderAvailableDoctors() {
  const holder = document.getElementById("available-doctors");
  if (!holder) return;

  const cards = doctorsMaster.map((doctor) => {
    const onLunch = isDoctorOnLunchNow(doctor.name);
    const availability = getDoctorAvailability(doctor.name);

    const stateClass = onLunch ? "status-closed" : "status-open";
    const stateText = onLunch ? "Unavailable (Lunch Break)" : "Available";
    const tomorrowText = availability.tomorrowAvailable ? "Available tomorrow" : "On leave tomorrow";

    return `
      <article class="doctor-card">
        <h3>${doctor.name}</h3>
        <p class="muted">${doctor.specialty}</p>
        <p><span class="status-dot ${stateClass}"></span>${stateText}</p>
        <p class="muted">${tomorrowText}</p>
        <a class="btn btn-secondary doctor-book" href="appointments.html?doctor=${encodeURIComponent(doctor.name)}">Book This Doctor</a>
      </article>
    `;
  });

  holder.innerHTML = cards.join("");

  holder.querySelectorAll(".doctor-book").forEach((link) => {
    link.addEventListener("click", (event) => {
      const session = getSession();
      if (session && session.role === "patient") return;
      event.preventDefault();
      const target = link.getAttribute("href") || "appointments.html";
      window.location.href = `login.html?role=patient&returnTo=${encodeURIComponent(target)}`;
    });
  });
}

function renderAppointmentsPage() {
  const form = document.getElementById("booking-form");
  const tableBody = document.getElementById("appointments-list");
  const message = document.getElementById("booking-message");
  if (!form || !tableBody || !message) return;

  if (!ensureRole("patient")) return;
  const session = getSession();

  const nameInput = document.getElementById("patient-name");
  const doctorInput = document.getElementById("doctor");
  const dateInput = document.getElementById("appointment-date");
  const timeInput = document.getElementById("appointment-time");
  const durationInput = document.getElementById("appointment-duration");
  const reasonInput = document.getElementById("reason");

  nameInput.value = session.username;

  const params = new URLSearchParams(window.location.search);
  const selectedDoctor = params.get("doctor");
  if (selectedDoctor) doctorInput.value = selectedDoctor;

  const render = () => {
    const appointments = loadAppointments().filter((item) => item.patient === session.username);
    if (!appointments.length) {
      tableBody.innerHTML = '<tr><td colspan="6">No appointments yet.</td></tr>';
      return;
    }

    tableBody.innerHTML = appointments
      .map(
        (item) => {
          const doctor = doctorsMaster.find(d => d.name === item.doctor);
          return `
          <tr>
            <td>${item.doctor}${doctor ? ` - ${doctor.specialty}` : ''}</td>
            <td>${item.date}</td>
            <td>${toDisplayTime(item.time)}</td>
            <td>${normalizeDuration(item.duration)} min</td>
            <td><span class="pill">${item.status}</span></td>
            <td>
              <div class="action-row">
                <button class="btn btn-secondary" data-action="reschedule" data-id="${item.id}" type="button">Reschedule</button>
                <button class="btn btn-danger" data-action="cancel" data-id="${item.id}" type="button">Cancel</button>
              </div>
            </td>
          </tr>
        `;
        }
      )
      .join("");
  };

  form.addEventListener("submit", (event) => {
    event.preventDefault();

    const patient = nameInput.value.trim();
    const doctor = doctorInput.value;
    const date = dateInput.value;
    const time = timeInput.value;
    const duration = normalizeDuration(durationInput.value);
    const reason = reasonInput.value.trim();

    if (!patient || !doctor || !date || !time) {
      message.textContent = "Please complete all required fields.";
      message.style.color = "#9f1239";
      return;
    }

    // Auto-set department from doctor's specialty
    const selectedDoctor = doctorsMaster.find(d => d.name === doctor);
    const department = selectedDoctor ? selectedDoctor.specialty : "General Medicine";

    const availabilityCheck = isDoctorAvailableForAppointment(doctor, date, time, duration);
    if (!availabilityCheck.ok) {
      message.textContent = availabilityCheck.reason;
      message.style.color = "#9f1239";
      return;
    }

    const appointments = loadAppointments();
    if (hasConflict(appointments, { doctor, date, time, duration })) {
      message.textContent = "Conflict detected: this doctor already has a booking at that date/time.";
      message.style.color = "#9f1239";
      return;
    }

    appointments.push({
      id: Date.now().toString(),
      patient,
      department,
      doctor,
      date,
      time,
      duration,
      reason,
      status: "Booked",
    });

    saveAppointments(appointments);
    message.textContent = "Appointment booked successfully.";
    message.style.color = "#0f4f6d";
    form.reset();
    nameInput.value = session.username;
    render();
  });

  tableBody.addEventListener("click", (event) => {
    const target = event.target;
    if (!(target instanceof HTMLElement)) return;

    const id = target.dataset.id;
    const action = target.dataset.action;
    if (!id || !action) return;

    const appointments = loadAppointments();
    const current = appointments.find((item) => item.id === id && item.patient === session.username);
    if (!current) return;

    if (action === "cancel") {
      current.status = "Cancelled";
      saveAppointments(appointments);
      render();
      return;
    }

    if (action === "reschedule") {
      const newDate = window.prompt("Enter new date (YYYY-MM-DD):", current.date);
      if (!newDate) return;
      const newDurationText = window.prompt("Enter duration in minutes (10-40):", String(normalizeDuration(current.duration)));
      if (!newDurationText) return;
      const newDuration = normalizeDuration(newDurationText);

      const availableSlots = getAvailableSlotsForDoctor(current.doctor, newDate, newDuration, id);
      if (!availableSlots.length) {
        window.alert("No available slots for the selected date and duration. Please choose another date.");
        return;
      }

      const slotPreview = availableSlots.map((slot) => toDisplayTime(slot)).join(", ");
      const pickedDisplay = window.prompt(
        `Available slots for ${current.doctor} on ${newDate}:\n${slotPreview}\n\nEnter preferred slot exactly as shown (e.g., 4:00 PM):`,
        toDisplayTime(current.time)
      );
      if (!pickedDisplay) return;

      const match = availableSlots.find((slot) => toDisplayTime(slot).toLowerCase() === pickedDisplay.trim().toLowerCase());
      if (!match) {
        window.alert("Please enter one of the displayed available slots.");
        return;
      }

      current.date = newDate;
      current.time = match;
      current.duration = newDuration;
      current.status = "Rescheduled";
      saveAppointments(appointments);
      render();
    }
  });

  render();
}

function renderPatientPage() {
  const info = document.getElementById("patient-info");
  const table = document.getElementById("patient-appointments");
  const alertsTable = document.getElementById("patient-alerts");
  if (!info || !table || !alertsTable) return;

  if (!ensureRole("patient")) return;
  const session = getSession();

  info.innerHTML = `<strong>${session.username}</strong> logged in as patient.`;
  const items = loadAppointments().filter((item) => item.patient === session.username);

  if (!items.length) {
    table.innerHTML = '<tr><td colspan="5">No appointments found.</td></tr>';
  } else {
    table.innerHTML = items
      .map(
        (item) => `
      <tr>
        <td>${item.department}</td>
        <td>${item.doctor}</td>
        <td>${item.date}</td>
        <td>${toDisplayTime(item.time)}</td>
        <td><span class="pill">${item.status}</span></td>
      </tr>
    `
      )
      .join("");
  }

  const alerts = loadPatientAlerts()
    .filter((item) => item.patient === session.username)
    .sort((a, b) => new Date(b.createdAt) - new Date(a.createdAt));

  if (!alerts.length) {
    alertsTable.innerHTML = '<tr><td colspan="3">No alerts.</td></tr>';
    return;
  }

  alertsTable.innerHTML = alerts
    .map(
      (item) => `
      <tr>
        <td><span class="pill priority-${item.priority}">${item.priority.toUpperCase()}</span></td>
        <td>${item.message}</td>
        <td>${new Date(item.createdAt).toLocaleString()}</td>
      </tr>
    `
    )
    .join("");
}

function renderDoctorPage() {
  const info = document.getElementById("doctor-info");
  const form = document.getElementById("doctor-upload-form");
  const message = document.getElementById("upload-message");
  const history = document.getElementById("upload-history");

  const profileSelect = document.getElementById("doctor-profile");
  const availabilityForm = document.getElementById("availability-form");
  const availabilityMessage = document.getElementById("availability-message");
  const summaryBody = document.getElementById("availability-summary");
  const lunchStartInput = document.getElementById("lunch-start");
  const lunchEndInput = document.getElementById("lunch-end");
  const tomorrowSelect = document.getElementById("tomorrow-availability");
  const unavailabilityForm = document.getElementById("unavailability-form");
  const unavailableDateInput = document.getElementById("unavailable-date");
  const unavailableStartInput = document.getElementById("unavailable-start");
  const unavailableDurationInput = document.getElementById("unavailable-duration");
  const unavailableReasonInput = document.getElementById("unavailable-reason");
  const unavailableMessage = document.getElementById("unavailable-message");

  if (
    !info ||
    !form ||
    !message ||
    !history ||
    !profileSelect ||
    !availabilityForm ||
    !availabilityMessage ||
    !summaryBody ||
    !unavailabilityForm ||
    !unavailableDateInput ||
    !unavailableStartInput ||
    !unavailableDurationInput ||
    !unavailableReasonInput ||
    !unavailableMessage
  ) {
    return;
  }
  if (!ensureRole("doctor")) return;

  const session = getSession();

  doctorsMaster.forEach((doctor) => {
    const opt = document.createElement("option");
    opt.value = doctor.name;
    opt.textContent = `${doctor.name} - ${doctor.specialty}`;
    profileSelect.appendChild(opt);
  });

  const matched = doctorsMaster.find((d) => d.name.toLowerCase() === session.username.toLowerCase());
  if (!session.doctorName) {
    session.doctorName = matched ? matched.name : doctorsMaster[0].name;
    setSession(session);
  }

  function loadDoctorForm() {
    const cfg = getDoctorAvailability(session.doctorName);
    lunchStartInput.value = cfg.lunchDate === todayISO() ? cfg.lunchStart : "";
    lunchEndInput.value = cfg.lunchDate === todayISO() ? cfg.lunchEnd : "";
    tomorrowSelect.value = cfg.tomorrowAvailable ? "yes" : "no";
  }

  function renderSummary() {
    const cfg = getDoctorAvailability(session.doctorName);
    const lunchLabel = cfg.lunchStart && cfg.lunchEnd ? `${toDisplayTime(cfg.lunchStart)} - ${toDisplayTime(cfg.lunchEnd)}` : "Not set";
    const tomorrowLabel = cfg.tomorrowAvailable ? "Available" : "Unavailable (Holiday)";

    summaryBody.innerHTML = `
      <tr>
        <td>${session.doctorName}</td>
        <td>${lunchLabel}</td>
        <td>${tomorrowLabel}</td>
      </tr>
    `;
  }

  profileSelect.value = session.doctorName;
  info.innerHTML = `<strong>${session.username}</strong> logged in as doctor. Managing profile: <strong>${session.doctorName}</strong>.`;
  unavailableDateInput.value = todayISO();

  profileSelect.addEventListener("change", () => {
    session.doctorName = profileSelect.value;
    setSession(session);
    info.innerHTML = `<strong>${session.username}</strong> logged in as doctor. Managing profile: <strong>${session.doctorName}</strong>.`;
    loadDoctorForm();
    renderUploads();
    renderSummary();
  });

  availabilityForm.addEventListener("submit", (event) => {
    event.preventDefault();

    const lunchStart = lunchStartInput.value;
    const lunchEnd = lunchEndInput.value;
    const tomorrowAvailable = tomorrowSelect.value === "yes";

    if ((lunchStart && !lunchEnd) || (!lunchStart && lunchEnd)) {
      availabilityMessage.textContent = "Set both lunch start and lunch end, or leave both empty.";
      availabilityMessage.style.color = "#9f1239";
      return;
    }

    if (lunchStart && lunchEnd) {
      const s = timeToMinutes(lunchStart);
      const e = timeToMinutes(lunchEnd);
      if (s < 0 || e < 0 || e <= s) {
        availabilityMessage.textContent = "Lunch end time must be after lunch start time.";
        availabilityMessage.style.color = "#9f1239";
        return;
      }
    }

    const map = loadAvailability();
    map[session.doctorName] = {
      lunchDate: todayISO(),
      lunchStart,
      lunchEnd,
      tomorrowAvailable,
    };
    saveAvailability(map);

    availabilityMessage.textContent = "Availability updated successfully.";
    availabilityMessage.style.color = "#0f4f6d";

    renderSummary();
    renderAvailableDoctors();
  });

  unavailabilityForm.addEventListener("submit", (event) => {
    event.preventDefault();

    const date = unavailableDateInput.value;
    const start = unavailableStartInput.value;
    const duration = normalizeDuration(unavailableDurationInput.value);
    const reason = unavailableReasonInput.value.trim();

    if (!date || !start || !reason) {
      unavailableMessage.textContent = "Please fill date, start time and reason.";
      unavailableMessage.style.color = "#9f1239";
      return;
    }

    const startMinutes = timeToMinutes(start);
    const endMinutes = startMinutes + duration;
    if (startMinutes < 0 || endMinutes > 24 * 60) {
      unavailableMessage.textContent = "Invalid unavailability time range.";
      unavailableMessage.style.color = "#9f1239";
      return;
    }

    const allEvents = loadUnavailabilityEvents();
    allEvents.push({
      id: Date.now().toString(),
      doctor: session.doctorName,
      date,
      start,
      end: `${String(Math.floor(endMinutes / 60)).padStart(2, "0")}:${String(endMinutes % 60).padStart(2, "0")}`,
      startMinutes,
      endMinutes,
      reason,
      createdAt: new Date().toISOString(),
    });
    saveUnavailabilityEvents(allEvents);

    const appointments = loadAppointments();
    const affected = appointments.filter((item) => {
      if (item.doctor !== session.doctorName || item.date !== date || item.status === "Cancelled") return false;
      const window = getAppointmentWindow(item.time, item.duration);
      return overlapsRange(startMinutes, endMinutes, window.start, window.end);
    });

    if (!affected.length) {
      unavailableMessage.textContent = "Unavailability saved. No booked patients were affected.";
      unavailableMessage.style.color = "#0f4f6d";
      unavailabilityForm.reset();
      unavailableDateInput.value = todayISO();
      renderAvailableDoctors();
      return;
    }

    const alerts = loadPatientAlerts();
    affected.forEach((appt) => {
      const mins = minutesUntil(appt.date, appt.time);
      const priority = mins < 120 ? "urgent" : mins < 1440 ? "high" : "normal";
      const leadText = mins < 120 ? "Urgent (<2h notice)." : mins < 1440 ? "High priority (same day)." : "Advance notice.";
      const messageText = `${session.doctorName} is unavailable for your ${appt.date} ${toDisplayTime(appt.time)} appointment. Reason: ${reason}. ${leadText} Please reschedule.`;

      alerts.push({
        id: `${Date.now()}-${appt.id}`,
        patient: appt.patient,
        appointmentId: appt.id,
        doctor: appt.doctor,
        priority,
        message: messageText,
        createdAt: new Date().toISOString(),
      });

      appt.status = "Doctor Unavailable";
    });

    savePatientAlerts(alerts);
    saveAppointments(appointments);
    unavailableMessage.textContent = `Unavailability saved. ${affected.length} patient(s) notified.`;
    unavailableMessage.style.color = "#0f4f6d";
    unavailabilityForm.reset();
    unavailableDateInput.value = todayISO();
    renderAvailableDoctors();
  });

  const renderUploads = () => {
    const items = loadUploads().filter((item) => item.doctor === session.doctorName);
    if (!items.length) {
      history.innerHTML = '<tr><td colspan="5">No files sent yet.</td></tr>';
      return;
    }

    history.innerHTML = items
      .map(
        (item) => `
          <tr>
            <td>${item.patient}</td>
            <td>${item.doctor}</td>
            <td>${item.fileName}</td>
            <td>${item.notes || "-"}</td>
            <td>${item.sentAt}</td>
          </tr>
        `
      )
      .join("");
  };

  form.addEventListener("submit", (event) => {
    event.preventDefault();

    const patientInput = document.getElementById("upload-patient");
    const fileInput = document.getElementById("upload-file");
    const notesInput = document.getElementById("upload-notes");

    const patient = patientInput.value.trim();
    const file = fileInput.files && fileInput.files[0];
    const notes = notesInput.value.trim();

    if (!patient || !file) {
      message.textContent = "Please add patient name and file.";
      message.style.color = "#9f1239";
      return;
    }

    const uploads = loadUploads();
    uploads.push({
      id: Date.now().toString(),
      patient,
      doctor: session.doctorName,
      fileName: file.name,
      notes,
      sentAt: new Date().toLocaleString(),
    });

    saveUploads(uploads);
    message.textContent = "Medicine file sent successfully.";
    message.style.color = "#0f4f6d";
    form.reset();
    renderUploads();
  });

  loadDoctorForm();
  renderSummary();
  renderUploads();
}

function renderDashboardPage() {
  const list = document.getElementById("dashboard-list");
  if (!list) return;

  const totalEl = document.getElementById("kpi-total");
  const bookedEl = document.getElementById("kpi-booked");
  const doctorsEl = document.getElementById("kpi-active-doctors");
  const appointments = loadAppointments();
  const today = todayISO();
  const todays = appointments.filter((item) => item.date === today && item.status !== "Cancelled");

  if (!todays.length) {
    list.innerHTML = '<tr><td colspan="4">No appointments for today.</td></tr>';
  } else {
    list.innerHTML = todays
      .map(
        (item) => `
          <tr>
            <td>${toDisplayTime(item.time)}</td>
            <td>${item.patient}</td>
            <td>${item.doctor}</td>
            <td><span class="pill">${item.status}</span></td>
          </tr>
        `
      )
      .join("");
  }

  const activeDoctors = new Set(todays.map((item) => item.doctor)).size;
  if (totalEl) totalEl.textContent = String(todays.length);
  if (bookedEl) bookedEl.textContent = String(todays.filter((item) => item.status === "Booked").length);
  if (doctorsEl) doctorsEl.textContent = String(activeDoctors);

  const input = document.getElementById("record-search-input");
  const button = document.getElementById("record-search-btn");
  const result = document.getElementById("record-result");
  if (!input || !button || !result) return;

  button.addEventListener("click", () => {
    const q = input.value.trim().toLowerCase();
    if (!q) {
      result.textContent = "Please enter a patient name.";
      return;
    }

    const match = appointments.find((item) => item.patient.toLowerCase().includes(q));
    if (match) {
      result.innerHTML = `<strong>${match.patient}</strong>: ${match.department}, ${match.doctor}, ${match.date} ${toDisplayTime(match.time)}.`;
    } else {
      result.textContent = "No matching patient record found.";
    }
  });
}

function setupLoginForm() {
  const form = document.getElementById("login-form");
  if (!form) return;

  const userInput = document.getElementById("username");
  const passwordInput = document.getElementById("password");
  const extraInput = document.getElementById("extra-input");
  const extraLabel = document.getElementById("extra-label");
  const message = document.getElementById("login-message");
  const title = document.getElementById("login-title");
  const eyebrow = document.getElementById("login-eyebrow");
  const modeNote = document.getElementById("login-mode-note");
  const switchText = document.getElementById("switch-text");
  const switchLink = document.getElementById("switch-link");

  const params = new URLSearchParams(window.location.search);
  const requiredRole = params.get("role") || "patient";

  const applyRoleUI = () => {
    if (!title || !eyebrow || !modeNote || !switchText || !switchLink || !extraInput || !extraLabel) return;

    if (requiredRole === "doctor") {
      eyebrow.textContent = "Doctor Access";
      title.textContent = "Doctor Login";
      modeNote.textContent = "Upload prescriptions, update availability, and manage patient documents.";
      extraLabel.childNodes[0].nodeValue = "Medical Registration ID";
      extraInput.placeholder = "Enter registration ID";
      switchText.textContent = "Need patient login instead?";
      switchLink.textContent = "Patient Login";
      switchLink.href = "login.html?role=patient&returnTo=appointments.html";
    } else {
      eyebrow.textContent = "Secure Access";
      title.textContent = "Patient Login";
      modeNote.textContent = "Book appointments and manage your consultation requests.";
      extraLabel.childNodes[0].nodeValue = "Mobile Number";
      extraInput.placeholder = "Enter mobile number";
      switchText.textContent = "Are you a doctor?";
      switchLink.textContent = "Doctor Login";
      switchLink.href = "login.html?role=doctor&returnTo=doctor.html";
    }
  };

  applyRoleUI();

  form.addEventListener("submit", (event) => {
    event.preventDefault();

    const role = requiredRole;
    const username = userInput.value.trim();
    const password = passwordInput.value.trim();
    const extra = extraInput ? extraInput.value.trim() : "";

    if (!username || !password || !extra) {
      message.textContent = "Please complete all login fields.";
      message.style.color = "#9f1239";
      return;
    }

    // Validate mobile number for patient login
    if (role === "patient") {
      if (!/^[6-9]\d{9}$/.test(extra)) {
        message.textContent = "Mobile number must be 10 digits starting with 6, 7, 8, or 9.";
        message.style.color = "#9f1239";
        return;
      }
    }

    setSession({ role, username });
    message.textContent = "Login successful.";
    message.style.color = "#0f4f6d";

    const returnTo = params.get("returnTo");
    if (returnTo) {
      window.location.href = returnTo;
      return;
    }

    window.location.href = role === "doctor" ? "doctor.html" : "patient.html";
  });
}

loadAvailability();
updateSessionUI();
bindPatientGateLinks();
renderAvailableDoctors();
setupLoginForm();
renderAppointmentsPage();
renderPatientPage();
renderDoctorPage();
renderDashboardPage();
