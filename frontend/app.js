const API_BASE = "/api";

const recordsList = document.getElementById("recordsList");
const recordCount = document.getElementById("recordCount");
const createForm = document.getElementById("createForm");
const createError = document.getElementById("createError");
const detailModal = document.getElementById("detailModal");
const detailContent = document.getElementById("detailContent");
const aboutModal = document.getElementById("aboutModal");
const toast = document.getElementById("toast");

let currentRecords = [];

function showToast(msg) {
  toast.textContent = msg;
  toast.classList.remove("hidden");
  setTimeout(() => toast.classList.add("hidden"), 2500);
}

async function apiFetch(url, options = {}) {
  const res = await fetch(url, options);
  let body = null;
  try { body = await res.json(); } catch (_) { /* non-json (export downloads) */ }
  if (!res.ok) {
    const message = (body && body.error) || `Request failed (${res.status})`;
    throw new Error(message);
  }
  return body;
}

// ---------------------------------------------------------------------------
// READ - load + render list
// ---------------------------------------------------------------------------

async function loadRecords() {
  try {
    currentRecords = await apiFetch(`${API_BASE}/weather`);
    renderRecords();
  } catch (e) {
    showToast(e.message);
  }
}

function renderRecords() {
  recordCount.textContent = currentRecords.length;
  if (currentRecords.length === 0) {
    recordsList.innerHTML = `<div class="empty-state">No records yet — log a location above to get started.</div>`;
    return;
  }
  recordsList.innerHTML = currentRecords
    .map(
      (r) => `
      <div class="record-row" data-id="${r.id}">
        <div class="record-main">
          <span class="record-name">${escapeHtml(r.resolved_name)}</span>
          <span class="record-sub">${r.start_date} → ${r.end_date} · ${escapeHtml(r.condition || "")}</span>
        </div>
        <span class="record-temp">${r.temperature_c != null ? Math.round(r.temperature_c) + "°C" : "—"}</span>
      </div>`
    )
    .join("");

  recordsList.querySelectorAll(".record-row").forEach((row) => {
    row.addEventListener("click", () => openDetail(parseInt(row.dataset.id, 10)));
  });
}

function escapeHtml(str) {
  const div = document.createElement("div");
  div.textContent = str ?? "";
  return div.innerHTML;
}

// ---------------------------------------------------------------------------
// CREATE
// ---------------------------------------------------------------------------

createForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  createError.textContent = "";

  const payload = {
    location: document.getElementById("locationInput").value,
    start_date: document.getElementById("startDateInput").value,
    end_date: document.getElementById("endDateInput").value,
    notes: document.getElementById("notesInput").value || null,
  };

  try {
    await apiFetch(`${API_BASE}/weather`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    createForm.reset();
    showToast("Saved!");
    await loadRecords();
  } catch (err) {
    createError.textContent = err.message;
  }
});

// ---------------------------------------------------------------------------
// DETAIL / UPDATE / DELETE / integrations
// ---------------------------------------------------------------------------

async function openDetail(id) {
  const record = currentRecords.find((r) => r.id === id);
  if (!record) return;

  detailContent.innerHTML = renderDetailHtml(record);
  detailModal.classList.remove("hidden");

  wireDetailActions(record);
  loadYoutube(record.id);
  loadMap(record.id);
  loadExtra(record.id);
}

function renderDetailHtml(r) {
  const forecastHtml = (r.forecast || [])
    .map((f) => `<div class="forecast-day"><strong>${f.date?.slice(5)}</strong><br>${Math.round(f.temp_c)}°C<br>${escapeHtml(f.condition)}</div>`)
    .join("");

  return `
    <h2>${escapeHtml(r.resolved_name)}</h2>
    <div class="detail-grid">
      <div><div class="field-label">Country</div><div class="field-value">${escapeHtml(r.country || "—")}</div></div>
      <div><div class="field-label">Coordinates</div><div class="field-value">${r.latitude.toFixed(3)}, ${r.longitude.toFixed(3)}</div></div>
      <div><div class="field-label">Temperature</div><div class="field-value">${r.temperature_c}°C (feels like ${r.feels_like_c}°C)</div></div>
      <div><div class="field-label">Condition</div><div class="field-value">${escapeHtml(r.condition || "—")}</div></div>
      <div><div class="field-label">Humidity</div><div class="field-value">${r.humidity_pct}%</div></div>
      <div><div class="field-label">Wind</div><div class="field-value">${r.wind_speed_ms} m/s</div></div>
    </div>

    ${forecastHtml ? `<div class="section-title">5-day forecast</div><div class="forecast-strip">${forecastHtml}</div>` : ""}

    <div class="section-title">Edit this record</div>
    <form id="editForm" class="form-grid">
      <label>Location
        <input type="text" id="editLocation" value="${escapeHtml(r.location_query)}" required />
      </label>
      <label>From
        <input type="date" id="editStart" value="${r.start_date}" required />
      </label>
      <label>To
        <input type="date" id="editEnd" value="${r.end_date}" required />
      </label>
      <label class="notes-field">Notes
        <input type="text" id="editNotes" maxlength="500" value="${escapeHtml(r.notes || "")}" />
      </label>
      <button type="submit" class="primary-btn">Save changes</button>
    </form>
    <p id="editError" class="error-text"></p>

    <div class="action-row">
      <button id="deleteBtn" class="danger-btn">Delete record</button>
      <button id="closeDetailBtn" class="secondary-btn">Close</button>
    </div>

    <div class="section-title">📍 Map</div>
    <div id="mapContainer"><em style="font-size:12px;color:#7f97b0;">Loading map…</em></div>

    <div class="section-title">▶ YouTube</div>
    <div id="youtubeContainer"><em style="font-size:12px;color:#7f97b0;">Loading videos…</em></div>

    <div class="section-title">🌐 About this country</div>
    <div id="extraContainer"><em style="font-size:12px;color:#7f97b0;">Loading…</em></div>
  `;
}

function wireDetailActions(record) {
  document.getElementById("closeDetailBtn").addEventListener("click", closeDetail);

  document.getElementById("editForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const editError = document.getElementById("editError");
    editError.textContent = "";
    const payload = {
      location: document.getElementById("editLocation").value,
      start_date: document.getElementById("editStart").value,
      end_date: document.getElementById("editEnd").value,
      notes: document.getElementById("editNotes").value || null,
    };
    try {
      await apiFetch(`${API_BASE}/weather/${record.id}`, {
        method: "PUT",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
      showToast("Updated!");
      closeDetail();
      await loadRecords();
    } catch (err) {
      editError.textContent = err.message;
    }
  });

  document.getElementById("deleteBtn").addEventListener("click", async () => {
    if (!confirm("Delete this record? This cannot be undone.")) return;
    try {
      await apiFetch(`${API_BASE}/weather/${record.id}`, { method: "DELETE" });
      showToast("Deleted.");
      closeDetail();
      await loadRecords();
    } catch (err) {
      showToast(err.message);
    }
  });
}

function closeDetail() {
  detailModal.classList.add("hidden");
}

document.getElementById("closeModal").addEventListener("click", closeDetail);
detailModal.addEventListener("click", (e) => { if (e.target === detailModal) closeDetail(); });

// ---------------------------------------------------------------------------
// API integrations (2.2)
// ---------------------------------------------------------------------------

async function loadMap(id) {
  const el = document.getElementById("mapContainer");
  try {
    const data = await apiFetch(`${API_BASE}/weather/${id}/map`);
    el.innerHTML = `
      <iframe class="map-frame" src="${data.osm_embed_url}" loading="lazy"></iframe>
      <a href="${data.google_maps_link}" target="_blank" rel="noopener" style="font-size:12px;color:#5cc8ff;">Open in Google Maps ↗</a>
    `;
  } catch (e) {
    el.innerHTML = `<span style="font-size:12px;color:#7f97b0;">Map unavailable.</span>`;
  }
}

async function loadYoutube(id) {
  const el = document.getElementById("youtubeContainer");
  try {
    const data = await apiFetch(`${API_BASE}/weather/${id}/youtube`);
    if (!data.available || data.videos.length === 0) {
      el.innerHTML = `<span style="font-size:12px;color:#7f97b0;">${escapeHtml(data.message || "No videos available.")}</span>`;
      return;
    }
    el.innerHTML = `<div class="video-grid">${data.videos
      .map(
        (v) => `<a class="video-card" href="${v.url}" target="_blank" rel="noopener">
          <img src="${v.thumbnail}" alt="${escapeHtml(v.title)}" />
          ${escapeHtml(v.title)}
        </a>`
      )
      .join("")}</div>`;
  } catch (e) {
    el.innerHTML = `<span style="font-size:12px;color:#7f97b0;">Videos unavailable.</span>`;
  }
}

async function loadExtra(id) {
  const el = document.getElementById("extraContainer");
  try {
    const data = await apiFetch(`${API_BASE}/weather/${id}/extra`);
    if (data.message) {
      el.innerHTML = `<span style="font-size:12px;color:#7f97b0;">${escapeHtml(data.message)}</span>`;
      return;
    }
    el.innerHTML = `
      <div class="field-value">
        ${data.flag_emoji || ""} <strong>${escapeHtml(data.common_name || "")}</strong><br>
        Capital: ${escapeHtml(data.capital || "—")} · Region: ${escapeHtml(data.region || "—")}<br>
        Population: ${data.population ? data.population.toLocaleString() : "—"}
      </div>
    `;
  } catch (e) {
    el.innerHTML = `<span style="font-size:12px;color:#7f97b0;">No extra info available.</span>`;
  }
}

// ---------------------------------------------------------------------------
// Export (2.3)
// ---------------------------------------------------------------------------

document.querySelectorAll(".chip-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    window.location.href = `${API_BASE}/export/${btn.dataset.fmt}`;
  });
});

// ---------------------------------------------------------------------------
// About modal
// ---------------------------------------------------------------------------

document.getElementById("aboutBtn").addEventListener("click", () => aboutModal.classList.remove("hidden"));
document.getElementById("closeAbout").addEventListener("click", () => aboutModal.classList.add("hidden"));
aboutModal.addEventListener("click", (e) => { if (e.target === aboutModal) aboutModal.classList.add("hidden"); });

// ---------------------------------------------------------------------------
// Init
// ---------------------------------------------------------------------------

loadRecords();
