/* AI Lead Agent · Command Center - front-end
   Polls /api/state once a second and renders the live agent state. */
(() => {
  "use strict";

  const $ = (id) => document.getElementById(id);
  const CIRC = 2 * Math.PI * 58;   // ring circumference (r = 58)

  const ICONS = {
    lead: '<circle cx="12" cy="8" r="4"/><path d="M4 21c0-4 4-7 8-7s8 3 8 7"/>',
    research: '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c3.2 3.6 3.2 14.4 0 18M12 3c-3.2 3.6-3.2 14.4 0 18"/>',
    analysis: '<path d="M4 20V11M10 20V4M16 20v-7M22 20H2"/>',
    opportunity: '<path d="M12 2l2.3 6.4L21 10l-5.5 4.1 2 6.9L12 17.2 6.5 21l2-6.9L3 10l6.7-1.6z"/>',
    outreach: '<path d="M4 5h16v11H9l-5 4z"/><path d="M8 9.5h8M8 12.5h5"/>',
    email: '<path d="M22 2L11 13"/><path d="M22 2l-7 20-4-9-9-4z"/>',
    completed: '<path d="M5 12.5l5 5L20 7"/>',
  };
  const DESC = {
    lead: "Read from Google Sheet",
    research: "Scrape site or Maps data",
    analysis: "Research agent studies it",
    opportunity: "Spot AI / automation fits",
    outreach: "Write a personal email",
    email: "Deliver via SMTP",
    completed: "Log result to the sheet",
  };
  const STATE_TXT = { pending: "QUEUED", active: "IN PROGRESS", done: "DONE", failed: "FAILED" };
  const STATUS = {
    idle:          { label: "STANDBY",       sub: "Awaiting orders" },
    running:       { label: "AGENT ACTIVE",  sub: "Working through the lead queue" },
    stopping:      { label: "STOPPING",      sub: "Finishing the current step" },
    stopped:       { label: "STOPPED",       sub: "Halted by operator" },
    finished:      { label: "QUEUE EMPTY",   sub: "No pending leads remain" },
    limit_reached: { label: "LIMIT REACHED", sub: "Daily quota complete" },
    error:         { label: "ERROR",         sub: "The agent hit a problem" },
  };

  let lastLogId = 0, logCount = 0, clockOffset = 0, lastActivity = "", typeTimer = null;
  let completedCache = [], lastCompletedSig = "", pipelineBuilt = false, connected = false;
  let autoScroll = true;

  // ───────── pipeline ─────────
  function buildPipeline(steps) {
    const el = $("pipeline");
    el.innerHTML = "";
    steps.forEach((s, i) => {
      const node = document.createElement("div");
      node.className = "node pending";
      node.id = "node-" + s.key;
      node.innerHTML =
        `<div class="node-circle"><svg viewBox="0 0 24 24">${ICONS[s.key] || ""}</svg></div>` +
        `<div class="node-label">${s.label}</div>` +
        `<div class="node-desc">${DESC[s.key] || ""}</div>` +
        `<div class="node-state">QUEUED</div>`;
      el.appendChild(node);
      if (i < steps.length - 1) {
        const c = document.createElement("div");
        c.className = "conn";
        c.id = "conn-" + i;
        c.innerHTML = '<div class="conn-fill"></div><div class="conn-dot"></div>';
        el.appendChild(c);
      }
    });
    pipelineBuilt = true;
  }

  function renderPipeline(steps) {
    if (!pipelineBuilt) buildPipeline(steps);
    steps.forEach((s, i) => {
      const node = $("node-" + s.key);
      node.className = "node " + s.state;
      node.querySelector(".node-state").textContent = STATE_TXT[s.state] || "";
      const conn = $("conn-" + i);
      if (conn) {
        const next = steps[i + 1];
        conn.classList.toggle("done", s.state === "done");
        conn.classList.toggle("flow", s.state === "done" && next && next.state === "active");
      }
    });
  }

  // ───────── helpers ─────────
  const pad = (n) => String(n).padStart(2, "0");
  const nowSec = () => Date.now() / 1000 + clockOffset;
  function hms(ts) { const d = new Date(ts * 1000); return `${pad(d.getHours())}:${pad(d.getMinutes())}:${pad(d.getSeconds())}`; }
  function mmss(sec) { sec = Math.max(0, Math.floor(sec)); return sec >= 3600 ? `${Math.floor(sec / 3600)}:${pad(Math.floor(sec % 3600 / 60))}:${pad(sec % 60)}` : `${pad(Math.floor(sec / 60))}:${pad(sec % 60)}`; }
  function esc(s) { return String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c])); }
  function ago(ts) { const s = nowSec() - ts; if (s < 60) return "just now"; if (s < 3600) return Math.floor(s / 60) + " min ago"; return hms(ts); }

  function typewriter(text) {
    if (text === lastActivity) return;
    lastActivity = text;
    clearInterval(typeTimer);
    const out = $("activityText");
    let i = 0;
    out.textContent = "";
    typeTimer = setInterval(() => {
      i += 1;
      out.textContent = text.slice(0, i);
      if (i >= text.length) clearInterval(typeTimer);
    }, 18);
  }

  function showBanner(msg, kind) {
    const b = $("banner");
    if (!msg) { b.classList.add("hidden"); return; }
    b.className = "banner" + (kind ? " " + kind : "");
    b.textContent = msg;
  }

  // ───────── render ─────────
  function render(s) {
    clockOffset = s.server_time - Date.now() / 1000;
    const st = STATUS[s.status] || STATUS.idle;
    const running = s.status === "running" || s.status === "stopping";

    // top bar
    const sys = $("sysStatus");
    sys.className = "sys-status " + s.status;
    $("sysStatusText").textContent = st.label;
    $("badgeDemo").classList.toggle("hidden", !s.demo);
    $("badgeDry").classList.toggle("hidden", !s.dry_run || s.demo);
    $("btnStart").disabled = running;
    $("btnStop").disabled = s.status !== "running";

    // banner: setup problems or terminal messages
    if (!running && s.config_issues && s.config_issues.length) {
      showBanner("Setup needed before the agent can run: " + s.config_issues.join(" · "), "");
    } else if (s.status === "error") {
      showBanner(s.message, "err");
    } else if (s.status === "limit_reached") {
      showBanner(s.message, "ok");
    } else {
      showBanner("");
    }

    // core
    $("orb").className = "orb " + s.status;
    $("coreState").textContent = st.label;
    $("coreSub").textContent = s.status === "stopped" || s.status === "finished" || s.status === "limit_reached" || s.status === "error" ? s.message : st.sub;
    $("wave").classList.toggle("on", s.status === "running");
    typewriter(s.activity || "Standing by");
    const idx = s.steps.findIndex((x) => x.state === "active");
    const doneN = s.steps.filter((x) => x.state === "done").length;
    $("stepLine").textContent = s.current
      ? (idx >= 0 ? `Step ${idx + 1} / ${s.steps.length} · ${s.steps[idx].label}` : `${doneN} / ${s.steps.length} steps complete`)
      : "Step — / " + s.steps.length;

    // daily limit
    const { sent, limit, failed } = s.daily;
    $("limitNum").textContent = sent;
    $("limitDen").textContent = "/ " + limit;
    $("footLimit").textContent = limit;
    $("ringFg").style.strokeDashoffset = CIRC * (1 - Math.min(1, sent / Math.max(1, limit)));
    const pips = $("pips");
    if (pips.children.length !== limit) { pips.innerHTML = "<i></i>".repeat(limit); }
    [...pips.children].forEach((p, i) => p.classList.toggle("on", i < sent));
    $("statFailed").textContent = failed;
    $("statQueue").textContent = s.queue && s.queue.Pending !== undefined ? s.queue.Pending : "–";
    $("statUptime").textContent = running && s.started_at ? mmss(nowSec() - s.started_at) : "00:00";

    // target
    const cur = s.current;
    $("targetEmpty").classList.toggle("hidden", !!cur);
    $("targetBody").classList.toggle("hidden", !cur);
    if (cur) {
      $("tName").textContent = cur.business_name;
      const mode = $("tMode");
      mode.textContent = cur.mode === "website" ? "WEBSITE SCAN" : "MAPS RESEARCH";
      mode.className = "chip" + (cur.mode === "website" ? "" : " maps");
      $("tRow").textContent = "Sheet row " + cur.row;
      $("tElapsed").textContent = "⏱ " + mmss(nowSec() - cur.started_at);
      $("tSite").textContent = cur.website || "No website – using Google Maps / business info";
      $("tEmail").textContent = cur.email || "to be determined…";
      $("tSource").textContent = cur.source || "pending…";
    }

    renderPipeline(s.steps);
    appendLogs(s.logs);
    renderMissions(s.completed);
  }

  function appendLogs(logs) {
    if (!logs.length) return;
    const term = $("terminal");
    if (logCount === 0) term.innerHTML = "";
    const icons = { agent: "▸", ok: "✓", warn: "!", err: "✕", info: "·" };
    const frag = document.createDocumentFragment();
    logs.forEach((l) => {
      lastLogId = Math.max(lastLogId, l.id);
      logCount += 1;
      const row = document.createElement("div");
      row.className = "line " + l.level;
      row.innerHTML = `<span class="ts">${hms(l.ts)}</span><span class="lv">${icons[l.level] || "·"}</span>` +
        `<span class="msg">${esc(l.msg)}</span>`;
      frag.appendChild(row);
    });
    term.appendChild(frag);
    while (term.children.length > 400) term.removeChild(term.firstChild);
    $("feedCount").textContent = logCount + " events";
    if (autoScroll) term.scrollTop = term.scrollHeight;
  }

  function renderMissions(list) {
    const sig = list.map((m) => m.row + m.status + m.time).join("|");
    $("missionCount").textContent = list.length;
    if (sig === lastCompletedSig) {
      document.querySelectorAll(".m-time").forEach((el, i) => { if (list[i]) el.textContent = ago(list[i].time); });
      return;
    }
    lastCompletedSig = sig;
    completedCache = list;
    const box = $("missions");
    if (!list.length) { box.innerHTML = '<div class="t-empty">// nothing processed yet</div>'; return; }
    const tagTxt = { sent: "SENT", dry_run: "DRY RUN", failed: "FAILED" };
    box.innerHTML = list.map((m, i) => `
      <div class="mission" data-i="${i}">
        <div class="m-name">${esc(m.business_name)}</div>
        <span class="tag ${m.status}">${tagTxt[m.status] || m.status}</span>
        <div class="m-sub">${esc(m.status === "failed" ? m.error : (m.subject || m.email))}</div>
        <div class="m-time">${ago(m.time)}</div>
      </div>`).join("");
  }

  // ───────── modal ─────────
  function openModal(m) {
    $("mHead").textContent = m.business_name;
    $("mMeta").innerHTML = `To: ${esc(m.email || "—")}<br>Source: ${esc(m.source || "—")}<br>Sheet row: ${m.row}`;
    if (m.status === "failed") {
      $("mSubject").classList.add("hidden");
      $("mBody").innerHTML = `<div class="modal-err">${esc(m.error)}</div>` + (m.body ? "\n\nGenerated email (not sent):\n\n" + esc(m.body) : "");
    } else {
      $("mSubject").classList.remove("hidden");
      $("mSubject").textContent = "Subject: " + m.subject;
      $("mBody").textContent = m.body;
    }
    $("modal").classList.remove("hidden");
  }
  $("missions").addEventListener("click", (e) => {
    const card = e.target.closest(".mission");
    if (card) openModal(completedCache[+card.dataset.i]);
  });
  $("modalClose").onclick = () => $("modal").classList.add("hidden");
  $("modal").addEventListener("click", (e) => { if (e.target.id === "modal") $("modal").classList.add("hidden"); });
  document.addEventListener("keydown", (e) => { if (e.key === "Escape") $("modal").classList.add("hidden"); });

  $("terminal").addEventListener("scroll", () => {
    const t = $("terminal");
    autoScroll = t.scrollHeight - t.scrollTop - t.clientHeight < 40;
  });

  // ───────── controls ─────────
  async function post(url) {
    try {
      const r = await fetch(url, { method: "POST" });
      const j = await r.json();
      if (!j.ok) showBanner(j.message, "err");
      poll(true);
    } catch (e) {
      showBanner("Could not reach the server.", "err");
    }
  }
  $("btnStart").onclick = () => { $("btnStart").disabled = true; post("/api/start"); };
  $("btnStop").onclick = () => { $("btnStop").disabled = true; post("/api/stop"); };

  // ───────── polling ─────────
  let timer = null;
  async function poll(once) {
    clearTimeout(timer);
    try {
      const r = await fetch("/api/state?after=" + lastLogId, { cache: "no-store" });
      render(await r.json());
      connected = true;
    } catch (e) {
      connected = false;
      $("sysStatus").className = "sys-status offline";
      $("sysStatusText").textContent = "OFFLINE";
      $("btnStart").disabled = true; $("btnStop").disabled = true;
    }
    timer = setTimeout(poll, 1000);
  }

  setInterval(() => { $("clock").textContent = hms(nowSec()); }, 500);
  poll();
})();
