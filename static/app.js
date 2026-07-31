/* Fight Sports Megacenter — frontend */

const ET_OFFSET = -5; // UTC-5 (ET, approximate; doesn't handle DST precisely)

let currentEvents = [];

function fmtDate(isoStr) {
  if (!isoStr) return null;
  try {
    const d = new Date(isoStr);
    if (isNaN(d)) return null;
    return d;
  } catch { return null; }
}

function dateLabel(d) {
  if (!d) return null;
  const now = new Date();
  const today = new Date(now.getFullYear(), now.getMonth(), now.getDate());
  const yesterday = new Date(today); yesterday.setDate(today.getDate() - 1);
  const tomorrow  = new Date(today); tomorrow.setDate(today.getDate() + 1);
  const eventDay  = new Date(d.getFullYear(), d.getMonth(), d.getDate());

  if (+eventDay === +today)     return { label: "Today",     cls: "today-label" };
  if (+eventDay === +yesterday) return { label: "Yesterday", cls: "yesterday-label" };
  if (+eventDay === +tomorrow)  return { label: "Tomorrow",  cls: "" };

  return {
    label: eventDay.toLocaleDateString("en-US", { weekday: "long", month: "long", day: "numeric" }),
    cls: ""
  };
}

function timeStr(d) {
  if (!d) return null;
  return d.toLocaleTimeString("en-US", { hour: "numeric", minute: "2-digit", timeZoneName: "short" });
}

function broadcastClass(label) {
  if (!label) return "";
  const l = label.toLowerCase();
  if (l.includes("espn+") || l.includes("espn"))    return "espn";
  if (l.includes("dazn"))                            return "dazn";
  if (l.includes("paramount"))                       return "paramount";
  if (l.includes("fight pass") || l.includes("ufc fight pass")) return "ufc-pass";
  if (l.includes("youtube"))                         return "youtube";
  if (l.includes("prime") || l.includes("amazon"))  return "amazon";
  if (l.includes("showtime"))                        return "showtime";
  if (l.includes("fite"))                            return "fite";
  if (l.includes("flo"))                             return "flo";
  if (l.includes("max"))                             return "max";
  if (l.includes("netflix"))                         return "netflix";
  return "";
}

function makeBroadcastChip(broadcast) {
  if (!broadcast || !broadcast.label) return "";
  const label = broadcast.label.replace(/^Stream on /i, "");
  const cls   = broadcastClass(label);
  if (broadcast.url) {
    return `<a class="broadcast-chip ${cls}" href="${broadcast.url}" target="_blank" rel="noopener">${label}</a>`;
  }
  return `<span class="broadcast-chip no-link ${cls}">${label}</span>`;
}

function isPast(dateObj) {
  if (!dateObj) return false;
  return dateObj < new Date();
}

function buildEventCard(event) {
  const dateObj = fmtDate(event.date_obj);
  const pastCls = isPast(dateObj) ? " past" : "";
  const color   = event.color || "#455a64";
  const bcastHtml = makeBroadcastChip(event.broadcast);

  const mainCardObj = fmtDate(event.main_card_time);
  let timeHtml;
  if (mainCardObj) {
    timeHtml = `
      <span class="meta-time">Prelims ${escHtml(timeStr(dateObj))}</span>
      <span class="meta-time">Main Card ${escHtml(timeStr(mainCardObj))}</span>
    `;
  } else {
    const time = dateObj ? timeStr(dateObj) : (event.date_str || "");
    timeHtml = time ? `<span class="meta-time">${escHtml(time)}</span>` : "";
  }

  const headlinerHtml = event.headliner
    ? `<div class="headliner">${escHtml(event.headliner)}</div>`
    : "";

  const idx = currentEvents.indexOf(event);
  const hasCard = (event.card && event.card.length) || event.description;
  const cardBtnHtml = hasCard
    ? `<button class="full-card-btn" onclick="showCard(${idx})">Full Card</button>`
    : "";

  const watchUrl = event.watch_url || (event.broadcast && event.broadcast.url);
  const watchBtnHtml = watchUrl
    ? `<a class="watch-btn" href="${escAttr(watchUrl)}" target="_blank" rel="noopener">▶ Watch</a>`
    : "";

  const posterHtml = event.poster
    ? `<img class="event-poster" src="${escAttr(event.poster)}" alt="" loading="lazy" />`
    : "";

  const orgLabel = event.org || "Event";

  return `
    <div class="event-card${pastCls}">
      <div class="card-top">
        ${posterHtml}
        <div class="card-left">
          <span class="org-badge" style="background:${color}">${escHtml(orgLabel)}</span>
          <div class="event-name" title="${escAttr(event.name)}">${escHtml(event.name)}</div>
          ${headlinerHtml}
          <div class="card-meta">
            ${timeHtml}
            ${bcastHtml}
          </div>
        </div>
        <div class="card-actions">
          ${watchBtnHtml}
          ${cardBtnHtml}
        </div>
      </div>
    </div>
  `;
}

function groupByDate(events) {
  const groups = {};
  const noDate = [];

  for (const e of events) {
    const d = fmtDate(e.date_obj);
    if (!d) { noDate.push(e); continue; }
    const key = d.toDateString();
    if (!groups[key]) groups[key] = { dateObj: d, events: [] };
    groups[key].events.push(e);
  }

  const sorted = Object.values(groups).sort((a, b) => a.dateObj - b.dateObj);
  if (noDate.length) sorted.push({ dateObj: null, events: noDate });
  return sorted;
}

function renderEvents(events) {
  const container = document.getElementById("events-container");
  currentEvents = events || [];

  if (!events || events.length === 0) {
    container.innerHTML = `<div class="empty-state">No events found in the next 14 days.</div>`;
    container.classList.remove("hidden");
    return;
  }

  const groups = groupByDate(events);
  let html = "";

  for (const group of groups) {
    const lbl = group.dateObj ? dateLabel(group.dateObj) : { label: "Unknown Date", cls: "" };
    html += `<div class="date-section">`;
    html += `<div class="date-heading ${lbl.cls}">${lbl.label}</div>`;
    for (const e of group.events) {
      html += buildEventCard(e);
    }
    html += `</div>`;
  }

  container.innerHTML = html;
  container.classList.remove("hidden");
}

async function loadEvents(force = false) {
  const loading   = document.getElementById("loading");
  const container = document.getElementById("events-container");
  const errorMsg  = document.getElementById("error-msg");
  const btn       = document.getElementById("refresh-btn");

  loading.classList.remove("hidden");
  container.classList.add("hidden");
  errorMsg.classList.add("hidden");
  btn.classList.add("spinning");

  try {
    const url = force ? "/api/refresh" : "/api/events";
    const res  = await fetch(url);
    if (!res.ok) throw new Error(res.statusText);
    const data = await res.json();

    renderEvents(data.events);
    updateWindowLabel();
    updateLastUpdated(data.fetched_at);
  } catch (err) {
    console.error("Failed to load events:", err);
    errorMsg.classList.remove("hidden");
  } finally {
    loading.classList.add("hidden");
    btn.classList.remove("spinning");
  }
}

function refresh() {
  loadEvents(true);
}

function updateWindowLabel() {
  const el = document.getElementById("window-label");
  const now = new Date();
  const end = new Date(now); end.setDate(now.getDate() + 14);
  const fmt = d => d.toLocaleDateString("en-US", { month: "short", day: "numeric" });
  const past = new Date(now); past.setDate(now.getDate() - 2);
  el.textContent = `${fmt(past)} – ${fmt(end)}`;
}

function updateLastUpdated(isoStr) {
  const el = document.getElementById("last-updated");
  if (!isoStr) { el.textContent = ""; return; }
  const d = new Date(isoStr);
  el.textContent = `Updated ${d.toLocaleTimeString("en-US", { hour: "numeric", minute: "2-digit" })}`;
}

// ── Full card modal ──

function showCard(idx) {
  const event = currentEvents[idx];
  if (!event) return;

  const modal   = document.getElementById("card-modal");
  const title   = document.getElementById("modal-title");
  const content = document.getElementById("modal-card-content");

  title.textContent = event.name;
  renderCard(content, event.card, event.description);
  modal.classList.remove("hidden");
}

function renderCard(container, bouts, description) {
  if (!bouts || bouts.length === 0) {
    if (description) {
      container.innerHTML = `<p class="card-description">${escHtml(description)}</p>`;
    } else {
      container.innerHTML = `<p class="no-card-msg">Fight card not yet announced or unavailable.</p>`;
    }
    return;
  }

  let html = "";
  bouts.forEach((bout, i) => {
    // Sources list bouts chronologically (opener first, main event last).
    const isMain = i === bouts.length - 1;
    const wc = bout.weight_class ? `<span class="weight-class">${escHtml(bout.weight_class)}</span>` : "";
    html += `
      <div class="bout-row">
        <div class="bout-number">${i + 1}</div>
        <div style="flex:1">
          ${isMain ? `<div class="bout-main">MAIN EVENT</div>` : ""}
          <div class="bout-fighters">
            <span class="fighter-name">${escHtml(bout.fighter_a)}</span>
            <span class="vs-divider">vs</span>
            <span class="fighter-name">${escHtml(bout.fighter_b)}</span>
          </div>
        </div>
        ${wc}
      </div>
    `;
  });

  container.innerHTML = html;
}

function closeModal(e) {
  if (e.target === document.getElementById("card-modal")) closeModalDirect();
}
function closeModalDirect() {
  document.getElementById("card-modal").classList.add("hidden");
}

document.addEventListener("keydown", e => {
  if (e.key === "Escape") closeModalDirect();
});

// ── Helpers ──
function escHtml(s) {
  return String(s ?? "")
    .replace(/&/g, "&amp;").replace(/</g, "&lt;")
    .replace(/>/g, "&gt;").replace(/"/g, "&quot;");
}
function escAttr(s) {
  return String(s ?? "").replace(/'/g, "\\'").replace(/"/g, "&quot;");
}

// ── Boot ──
loadEvents(false);
