(function () {
  const LS_API = "print_tracking_api_base";
  const LS_TOKEN = "print_tracking_admin_token";

  if (!sessionStorage.getItem(LS_TOKEN)) {
    window.location.replace("login.html");
    return;
  }

  const $ = (id) => document.getElementById(id);

  const groupsContainer = $("groupsContainer");
  const statusEl = $("status");
  const notifyWrap = $("notifyWrap");
  const btnNotify = $("btnNotify");
  const notifyBadge = $("notifyBadge");
  const notifyPanel = $("notifyPanel");
  const notifyList = $("notifyList");
  const notifyEmpty = $("notifyEmpty");
  const toastEl = $("toast");
  const filterUser = $("filterUser");
  const filterDate = $("filterDate");
  const filterDevice = $("filterDevice");
  const quotaUser = $("quotaUser");
  const quotaManual = $("quotaManual");
  const quotaLimit = $("quotaLimit");

  let lastNotifyId = 0;
  let unseenNotifyCount = 0;
  let notifyAudioCtx = null;
  let notifyTimer = null;
  let toastTimer = null;
  const MAX_NOTIFY_LIST = 50;

  function getToken() {
    return sessionStorage.getItem(LS_TOKEN) || "";
  }

  function authHeaders(jsonContentType) {
    const h = {
      Authorization: `Bearer ${getToken()}`,
      Accept: "application/json",
    };
    if (jsonContentType) h["Content-Type"] = "application/json";
    return h;
  }

  function redirectLogin() {
    sessionStorage.removeItem(LS_TOKEN);
    window.location.replace("login.html");
  }

  async function apiFetch(url, options = {}) {
    const headers = { ...authHeaders(Boolean(options.body)), ...(options.headers || {}) };
    const res = await fetch(url, { ...options, headers });
    if (res.status === 401) {
      redirectLogin();
      throw new Error("Session expired — sign in again.");
    }
    return res;
  }

  function apiBase() {
    try {
      const fromStorage = (localStorage.getItem(LS_API) || "").trim();
      const fromWindow = (window.PRINT_TRACKING_API_BASE || "").trim();
      const fromDefault = (window.PRINT_TRACKING_API_BASE_DEFAULT || "").trim();
      return (fromStorage || fromWindow || fromDefault).replace(/\/$/, "");
    } catch {
      return (window.PRINT_TRACKING_API_BASE || window.PRINT_TRACKING_API_BASE_DEFAULT || "")
        .trim()
        .replace(/\/$/, "");
    }
  }

  const MSG_NO_API =
    "No API URL configured. Edit config.js (PRINT_TRACKING_API_BASE), deploy, and reload.";

  function setStatus(text, isError) {
    statusEl.textContent = text;
    statusEl.classList.toggle("error", Boolean(isError));
  }

  function showToast(message, kind) {
    if (toastTimer) clearTimeout(toastTimer);
    toastEl.textContent = message;
    toastEl.classList.remove("toast-ok", "toast-err");
    toastEl.classList.add(kind === "error" ? "toast-err" : "toast-ok", "toast-visible");
    toastTimer = setTimeout(() => {
      toastEl.classList.remove("toast-visible");
    }, 4500);
  }

  async function parseErrorBody(res) {
    const t = await res.text();
    try {
      const j = JSON.parse(t);
      if (typeof j.detail === "string") return j.detail;
      if (Array.isArray(j.detail)) return j.detail.map((x) => x.msg || JSON.stringify(x)).join("; ");
      return t || `HTTP ${res.status}`;
    } catch {
      return t || `HTTP ${res.status}`;
    }
  }

  function buildLogsQuery() {
    const params = new URLSearchParams();
    const u = filterUser.value.trim();
    const d = filterDate.value;
    const dev = filterDevice.value.trim();
    if (u) params.set("username", u);
    if (d) params.set("date", d);
    if (dev) params.set("device", dev);
    const qs = params.toString();
    return qs ? `/logs/filter?${qs}` : "/logs";
  }

  function buildExportQuery() {
    const params = new URLSearchParams();
    const u = filterUser.value.trim();
    const d = filterDate.value;
    const dev = filterDevice.value.trim();
    if (u) params.set("username", u);
    if (d) params.set("date", d);
    if (dev) params.set("device", dev);
    const qs = params.toString();
    return qs ? `/logs/export?${qs}` : "/logs/export";
  }

  const DISPLAY_TZ = "Asia/Kolkata";
  const DISPLAY_LOCALE = "en-IN";

  function parseTimestamp(iso) {
    if (iso == null || iso === "") return null;
    let s = typeof iso === "string" ? iso.trim() : String(iso);
    // Backend may send ISO without "Z"; DB times are UTC — parse as UTC so IST display is correct.
    if (/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}/.test(s) && !/[zZ]|[+-]\d{2}:?\d{2}$/.test(s)) {
      s = s.endsWith("Z") ? s : `${s}Z`;
    }
    const dt = new Date(s);
    return Number.isNaN(dt.getTime()) ? null : dt;
  }

  /** Always show civil date + clock time in IST (dd/mm/yyyy-style date from en-IN). */
  function formatTime(iso) {
    const dt = parseTimestamp(iso);
    if (!dt) return iso ? String(iso) : "";
    try {
      const dateOpts = {
        timeZone: DISPLAY_TZ,
        day: "2-digit",
        month: "2-digit",
        year: "numeric",
      };
      const timeOpts = {
        timeZone: DISPLAY_TZ,
        hour: "2-digit",
        minute: "2-digit",
        second: "2-digit",
        hour12: true,
      };
      const datePart = new Intl.DateTimeFormat(DISPLAY_LOCALE, dateOpts).format(dt);
      const timePart = new Intl.DateTimeFormat(DISPLAY_LOCALE, timeOpts).format(dt);
      return `${datePart}, ${timePart}`;
    } catch {
      return String(iso);
    }
  }

  function notifyIdsInDom() {
    return new Set(
      [...notifyList.querySelectorAll(".notify-item")].map((li) => parseInt(li.dataset.id, 10)),
    );
  }

  function updateNotifyBadge() {
    if (unseenNotifyCount <= 0) {
      notifyBadge.hidden = true;
      return;
    }
    notifyBadge.hidden = false;
    notifyBadge.textContent = unseenNotifyCount > 99 ? "99+" : String(unseenNotifyCount);
  }

  function syncNotifyEmpty() {
    notifyEmpty.hidden = notifyList.children.length > 0;
  }

  function playNotifySound() {
    try {
      if (!notifyAudioCtx) {
        notifyAudioCtx = new (window.AudioContext || window.webkitAudioContext)();
      }
      if (notifyAudioCtx.state === "suspended") {
        notifyAudioCtx.resume();
      }
      const ctx = notifyAudioCtx;
      const o = ctx.createOscillator();
      const g = ctx.createGain();
      o.type = "sine";
      o.frequency.setValueAtTime(880, ctx.currentTime);
      g.gain.setValueAtTime(0.0001, ctx.currentTime);
      g.gain.exponentialRampToValueAtTime(0.11, ctx.currentTime + 0.02);
      g.gain.exponentialRampToValueAtTime(0.0001, ctx.currentTime + 0.18);
      o.connect(g);
      g.connect(ctx.destination);
      o.start(ctx.currentTime);
      o.stop(ctx.currentTime + 0.2);
    } catch {
      /* autoplay / API blocked */
    }
  }

  function buildNotificationLi(rec, animate, isUnread) {
    const li = document.createElement("li");
    li.className = "notify-item";
    li.classList.add(isUnread ? "notify-item-unread" : "notify-item-read");
    li.dataset.id = String(rec.id);
    if (rec.message && String(rec.message).startsWith("Quota:")) li.classList.add("notify-item-warn");
    const msg = document.createElement("span");
    msg.className = "notify-item-msg";
    msg.textContent = rec.message || "";
    const foot = document.createElement("div");
    foot.className = "notify-item-foot";
    const timeEl = document.createElement("span");
    timeEl.className = "notify-item-time";
    timeEl.textContent = formatTime(rec.created_at);
    const statusEl = document.createElement("span");
    statusEl.className = "notify-item-status";
    statusEl.textContent = isUnread ? "New" : "Read";
    foot.appendChild(timeEl);
    foot.appendChild(statusEl);
    li.appendChild(msg);
    li.appendChild(foot);
    if (animate === false) li.style.animation = "none";
    return li;
  }

  function markAllNotificationsRead() {
    for (const li of notifyList.querySelectorAll(".notify-item")) {
      li.classList.remove("notify-item-unread");
      li.classList.add("notify-item-read");
      const st = li.querySelector(".notify-item-status");
      if (st) st.textContent = "Read";
    }
  }

  function trimNotifyList() {
    while (notifyList.children.length > MAX_NOTIFY_LIST) {
      notifyList.removeChild(notifyList.lastChild);
    }
  }

  function mergeNewNotifications(records, { playSound, countUnseen }) {
    if (!Array.isArray(records) || !records.length) return;
    const ascending = [...records].sort((a, b) => a.id - b.id);
    const seen = notifyIdsInDom();
    const panelOpen = !notifyPanel.hidden;
    let added = 0;
    for (const rec of ascending) {
      if (seen.has(rec.id)) continue;
      seen.add(rec.id);
      const isUnread = !panelOpen;
      notifyList.insertBefore(buildNotificationLi(rec, true, isUnread), notifyList.firstChild);
      added++;
    }
    trimNotifyList();
    lastNotifyId = Math.max(lastNotifyId, ...records.map((r) => r.id));
    if (playSound && added) playNotifySound();
    if (countUnseen && added) {
      unseenNotifyCount += added;
      updateNotifyBadge();
    }
    syncNotifyEmpty();
  }

  function setNotifyPanelOpen(open) {
    // Some browsers / CSS resets can fail to visually hide `[hidden]`.
    // Force the visual state as well as the attribute state.
    notifyPanel.hidden = !open;
    notifyPanel.style.display = open ? "" : "none";
    btnNotify.setAttribute("aria-expanded", open ? "true" : "false");
    if (open) {
      unseenNotifyCount = 0;
      updateNotifyBadge();
      markAllNotificationsRead();
      if (notifyAudioCtx && notifyAudioCtx.state === "suspended") {
        notifyAudioCtx.resume().catch(() => {});
      }
    }
  }

  async function loadNotificationHistory(strict) {
    const base = apiBase();
    if (!base || !getToken()) {
      if (strict) throw new Error("Not signed in or API not configured.");
      return;
    }
    try {
      const res = await apiFetch(`${base}/admin/notifications?limit=40`);
      if (!res.ok) {
        if (strict) throw new Error(await parseErrorBody(res));
        return;
      }
      const list = await res.json();
      notifyList.innerHTML = "";
      if (!Array.isArray(list) || !list.length) {
        lastNotifyId = 0;
        syncNotifyEmpty();
        return;
      }
      const sorted = [...list].sort((a, b) => b.id - a.id);
      for (const rec of sorted) {
        notifyList.appendChild(buildNotificationLi(rec, false, false));
      }
      lastNotifyId = sorted[0].id;
      syncNotifyEmpty();
    } catch (e) {
      if (strict) throw e;
    }
  }

  function escapeHtml(s) {
    return String(s)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function displayForSource(src, map) {
    const d = map.get(src);
    if (d) return d;
    if (!src) return "";
    return src.charAt(0).toUpperCase() + src.slice(1);
  }

  function populateQuotaSelect(rows, quotaMap) {
    const labelBySource = new Map();
    for (const r of rows) {
      if (r.username_source) labelBySource.set(r.username_source, r.username || r.username_source);
    }
    for (const q of quotaMap.keys()) {
      if (!labelBySource.has(q)) labelBySource.set(q, displayForSource(q, labelBySource));
    }
    const pairs = [...labelBySource.entries()].sort((a, b) =>
      a[1].localeCompare(b[1], undefined, { sensitivity: "base" }),
    );
    const sel = quotaUser;
    const keep = sel.value;
    sel.innerHTML = "";
    const opt0 = document.createElement("option");
    opt0.value = "";
    opt0.textContent = "Choose someone who has printed…";
    sel.appendChild(opt0);
    for (const [src, label] of pairs) {
      const o = document.createElement("option");
      o.value = src;
      o.textContent = label;
      sel.appendChild(o);
    }
    if (keep && [...sel.options].some((o) => o.value === keep)) sel.value = keep;
  }

  function getQuotaSourceKey() {
    const fromSelect = (quotaUser.value || "").trim();
    if (fromSelect) return fromSelect;
    const manual = (quotaManual.value || "").trim().toLowerCase();
    return manual;
  }

  function getQuotaDisplayName() {
    const fromSelect = (quotaUser.value || "").trim();
    if (fromSelect) {
      const opt = quotaUser.options[quotaUser.selectedIndex];
      return opt ? opt.textContent : fromSelect;
    }
    return (quotaManual.value || "").trim() || "this person";
  }

  async function fetchQuotas(base) {
    try {
      const res = await apiFetch(`${base}/admin/quotas`);
      if (!res.ok) return new Map();
      const list = await res.json();
      const m = new Map();
      for (const q of list) {
        m.set(q.source_username, q.monthly_page_limit);
      }
      return m;
    } catch {
      return new Map();
    }
  }

  async function fetchMonthlyUsage(base) {
    try {
      const res = await apiFetch(`${base}/admin/monthly-usage`);
      if (!res.ok) return {};
      return res.json();
    } catch {
      return {};
    }
  }

  function renderGroups(rows, quotaMap, usageMap) {
    groupsContainer.innerHTML = "";
    if (!rows.length) {
      const p = document.createElement("p");
      p.className = "empty";
      p.textContent = "No print logs yet.";
      groupsContainer.appendChild(p);
      return;
    }

    const bySource = new Map();
    for (const r of rows) {
      const k = r.username_source || r.username;
      if (!bySource.has(k)) bySource.set(k, []);
      bySource.get(k).push(r);
    }

    function tsMs(t) {
      return parseTimestamp(t)?.getTime() ?? 0;
    }

    for (const [, list] of bySource) {
      list.sort((a, b) => tsMs(b.timestamp) - tsMs(a.timestamp));
    }

    const groups = [...bySource.entries()].sort(
      (a, b) => tsMs(b[1][0].timestamp) - tsMs(a[1][0].timestamp),
    );

    for (const [sourceKey, items] of groups) {
      const display = items[0].username;
      const used = usageMap[sourceKey] ?? 0;
      const limit = quotaMap.get(sourceKey);

      const details = document.createElement("details");
      details.className = "user-group";
      details.open = true;

      const summary = document.createElement("summary");
      summary.title = `Windows sign-in (internal): ${sourceKey}`;

      const title = document.createElement("span");
      title.className = "user-title";
      title.textContent = `${display} · ${items.length} print${items.length === 1 ? "" : "s"}`;

      const meta = document.createElement("span");
      meta.className = "user-meta";
      let metaText = `This month (IST): ${used} page${used === 1 ? "" : "s"}`;
      if (limit != null) metaText += ` / limit ${limit}`;
      else metaText += " · no limit set";
      meta.textContent = metaText;

      summary.appendChild(title);
      summary.appendChild(meta);

      const toolbar = document.createElement("div");
      toolbar.className = "user-group-toolbar";

      const editWrap = document.createElement("div");
      editWrap.className = "edit-name-wrap";

      const editBtn = document.createElement("button");
      editBtn.type = "button";
      editBtn.className = "btn btn-sm";
      editBtn.textContent = "Edit display name";
      editBtn.title = "Change how this person appears in the dashboard";

      const editForm = document.createElement("div");
      editForm.className = "edit-name-form";
      editForm.hidden = true;
      const nameInput = document.createElement("input");
      nameInput.type = "text";
      nameInput.className = "edit-name-input";
      nameInput.value = display;
      nameInput.setAttribute("aria-label", "New display name");
      const saveBtn = document.createElement("button");
      saveBtn.type = "button";
      saveBtn.className = "btn btn-sm primary";
      saveBtn.textContent = "Save";
      const cancelBtn = document.createElement("button");
      cancelBtn.type = "button";
      cancelBtn.className = "btn btn-sm";
      cancelBtn.textContent = "Cancel";

      function showEditor(show) {
        editBtn.hidden = show;
        editForm.hidden = !show;
        if (show) {
          nameInput.value = display;
          nameInput.focus();
          nameInput.select();
        }
      }

      function commitSave() {
        const nv = nameInput.value.trim();
        if (!nv) {
          showToast("Enter a display name.", "error");
          return;
        }
        showEditor(false);
        saveAlias(sourceKey, nv, display);
      }

      editBtn.addEventListener("click", (ev) => {
        ev.preventDefault();
        ev.stopPropagation();
        showEditor(true);
      });
      editBtn.addEventListener("mousedown", (ev) => {
        ev.stopPropagation();
      });
      saveBtn.addEventListener("click", (ev) => {
        ev.preventDefault();
        ev.stopPropagation();
        commitSave();
      });
      cancelBtn.addEventListener("click", (ev) => {
        ev.preventDefault();
        ev.stopPropagation();
        showEditor(false);
      });
      nameInput.addEventListener("keydown", (ev) => {
        if (ev.key === "Enter") {
          ev.preventDefault();
          commitSave();
        }
        if (ev.key === "Escape") {
          ev.preventDefault();
          showEditor(false);
        }
      });
      nameInput.addEventListener("click", (ev) => ev.stopPropagation());

      editForm.appendChild(nameInput);
      editForm.appendChild(saveBtn);
      editForm.appendChild(cancelBtn);
      editWrap.appendChild(editBtn);
      editWrap.appendChild(editForm);
      toolbar.appendChild(editWrap);

      const wrap = document.createElement("div");
      wrap.className = "nested-wrap";
      const table = document.createElement("table");
      table.className = "nested-table";
      table.innerHTML = `
        <thead>
          <tr>
            <th>Device</th>
            <th>Printer</th>
            <th>Print type</th>
            <th class="num">Pages</th>
            <th>Date &amp; time (IST)</th>
          </tr>
        </thead>
        <tbody></tbody>
      `;
      const tb = table.querySelector("tbody");
      for (const row of items) {
        const tr = document.createElement("tr");
        tr.innerHTML = `
          <td>${escapeHtml(row.device_name)}</td>
          <td>${escapeHtml(row.printer_name)}</td>
          <td>${escapeHtml(row.print_type || "")}</td>
          <td class="num">${escapeHtml(String(row.pages))}</td>
          <td>${escapeHtml(formatTime(row.timestamp))}</td>
        `;
        tb.appendChild(tr);
      }
      wrap.appendChild(table);

      details.appendChild(summary);
      details.appendChild(toolbar);
      details.appendChild(wrap);
      groupsContainer.appendChild(details);
    }
  }

  async function saveAlias(sourceKey, displayName, previousName) {
    const base = apiBase();
    if (!base) {
      showToast(MSG_NO_API, "error");
      return;
    }
    try {
      const res = await apiFetch(`${base}/admin/user-alias`, {
        method: "POST",
        headers: authHeaders(true),
        body: JSON.stringify({ source_username: sourceKey, display_name: displayName }),
      });
      if (!res.ok) throw new Error(await parseErrorBody(res));
      showToast(`Saved display name: “${displayName}” (was “${previousName}”).`, "ok");
      await loadLogs();
    } catch (e) {
      console.error(e);
      showToast(`Could not save name: ${e.message || e}`, "error");
      setStatus(`Save name failed: ${e.message || e}`, true);
    }
  }

  async function loadLogs(options) {
    const rethrow = options && options.rethrow === true;
    setStatus("Loading…", false);
    const base = apiBase();
    if (!base) {
      setStatus(MSG_NO_API, true);
      if (rethrow) throw new Error(MSG_NO_API);
      return;
    }
    try {
      const logRes = await apiFetch(`${base}${buildLogsQuery()}`);
      if (!logRes.ok) throw new Error(await parseErrorBody(logRes));
      const data = await logRes.json();
      const rows = Array.isArray(data) ? data : [];

      const [quotaMap, usageMap] = await Promise.all([fetchQuotas(base), fetchMonthlyUsage(base)]);

      populateQuotaSelect(rows, quotaMap);
      renderGroups(rows, quotaMap, usageMap);
      setStatus(
        `${rows.length} entr${rows.length === 1 ? "y" : "ies"} · ${quotaMap.size} monthly limit rule(s)`,
        false,
      );
    } catch (e) {
      console.error(e);
      groupsContainer.innerHTML = "";
      setStatus(`Failed to load: ${e.message || e}`, true);
      if (rethrow) throw e;
    }
  }

  async function pollNotifications(strict) {
    const base = apiBase();
    if (!base || !getToken()) {
      if (strict) throw new Error("Not signed in or API not configured.");
      return;
    }
    try {
      const url = `${base}/admin/notifications?after_id=${lastNotifyId}&limit=15`;
      const res = await apiFetch(url);
      if (!res.ok) {
        if (strict) throw new Error(await parseErrorBody(res));
        return;
      }
      const list = await res.json();
      if (!Array.isArray(list) || !list.length) return;
      mergeNewNotifications(list, {
        playSound: !strict,
        countUnseen: !strict,
      });
    } catch (e) {
      if (strict) throw e;
    }
  }

  function startNotifyPolling() {
    if (notifyTimer) clearInterval(notifyTimer);
    unseenNotifyCount = 0;
    updateNotifyBadge();
    void (async () => {
      await loadNotificationHistory(false);
      await pollNotifications(false);
      notifyTimer = setInterval(() => pollNotifications(false), 3500);
    })();
  }

  async function downloadExport() {
    const base = apiBase();
    if (!base) {
      showToast(MSG_NO_API, "error");
      return;
    }
    try {
      const res = await apiFetch(`${base}${buildExportQuery()}`, {
        headers: { Authorization: `Bearer ${getToken()}`, Accept: "text/csv" },
      });
      if (!res.ok) throw new Error(await parseErrorBody(res));
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "print_logs.csv";
      a.click();
      URL.revokeObjectURL(url);
      showToast("Download started — open the CSV in Excel.", "ok");
    } catch (e) {
      showToast(`Download failed: ${e.message || e}`, "error");
    }
  }

  btnNotify.addEventListener("click", (e) => {
    e.preventDefault();
    setNotifyPanelOpen(notifyPanel.hidden);
  });

  // Close button (defensive: if the element is missing, don't break the app).
  const btnNotifyClose = $("btnNotifyClose");
  if (btnNotifyClose) {
    btnNotifyClose.addEventListener("click", (e) => {
      e.preventDefault();
      e.stopPropagation();
      setNotifyPanelOpen(false);
    });
  }

  // Fallback: clicking inside the panel on the close control should always close.
  notifyPanel.addEventListener("click", (e) => {
    const t = e.target instanceof Element ? e.target : null;
    if (t && t.closest && t.closest("#btnNotifyClose")) {
      e.preventDefault();
      e.stopPropagation();
      setNotifyPanelOpen(false);
    }
  });

  /** Outside-close: mousedown/touchstart + closest() is reliable for SVG paths, touch, and nested targets. */
  function closeNotifyIfOutside(e) {
    if (notifyPanel.hasAttribute("hidden")) return;
    const raw = e.target;
    const el = raw instanceof Element ? raw : raw && raw.parentElement;
    if (el && typeof el.closest === "function" && el.closest("#notifyWrap")) return;
    setNotifyPanelOpen(false);
  }

  document.addEventListener("mousedown", closeNotifyIfOutside);
  document.addEventListener("touchstart", closeNotifyIfOutside, { passive: true });

  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && !notifyPanel.hasAttribute("hidden")) setNotifyPanelOpen(false);
  });

  $("btnRefresh").addEventListener("click", async () => {
    setNotifyPanelOpen(false);
    setStatus("Refreshing…", false);
    try {
      await loadLogs({ rethrow: true });
      await loadNotificationHistory(true);
      await pollNotifications(true);
      showToast("Dashboard refreshed.", "ok");
    } catch (err) {
      console.error(err);
      showToast(`Refresh failed: ${err.message || err}`, "error");
    }
  });
  $("btnApply").addEventListener("click", loadLogs);
  $("btnReset").addEventListener("click", () => {
    filterUser.value = "";
    filterDate.value = "";
    filterDevice.value = "";
    loadLogs();
  });
  $("btnDownload").addEventListener("click", downloadExport);
  $("btnLogout").addEventListener("click", () => redirectLogin());

  $("btnSaveQuota").addEventListener("click", async () => {
    const base = apiBase();
    const src = getQuotaSourceKey();
    const limRaw = (quotaLimit.value || "").trim();
    const who = getQuotaDisplayName();
    if (!base) {
      showToast(MSG_NO_API, "error");
      return;
    }
    if (!src) {
      showToast("Choose a person from the list or type a Windows sign-in name.", "error");
      return;
    }
    if (!limRaw) {
      showToast("Enter a maximum number of pages for this month.", "error");
      return;
    }
    const lim = parseInt(limRaw, 10);
    if (Number.isNaN(lim) || lim < 1) {
      showToast("Limit must be a whole number greater than zero.", "error");
      return;
    }
    try {
      const res = await apiFetch(`${base}/admin/user-quota`, {
        method: "POST",
        headers: authHeaders(true),
        body: JSON.stringify({ source_username: src, monthly_page_limit: lim }),
      });
      if (!res.ok) throw new Error(await parseErrorBody(res));
      quotaLimit.value = "";
      quotaManual.value = "";
      await loadLogs();
      showToast(`Saved monthly limit for “${who}”: ${lim} pages (IST calendar month).`, "ok");
    } catch (e) {
      showToast(`Could not save limit: ${e.message || e}`, "error");
    }
  });

  $("btnClearQuota").addEventListener("click", async () => {
    const base = apiBase();
    const src = getQuotaSourceKey();
    const who = getQuotaDisplayName();
    if (!base) {
      showToast(MSG_NO_API, "error");
      return;
    }
    if (!src) {
      showToast("Choose a person or enter a Windows sign-in name to remove their limit.", "error");
      return;
    }
    try {
      const res = await apiFetch(`${base}/admin/user-quota`, {
        method: "POST",
        headers: authHeaders(true),
        body: JSON.stringify({ source_username: src, monthly_page_limit: null }),
      });
      if (!res.ok) throw new Error(await parseErrorBody(res));
      await loadLogs();
      showToast(`Removed monthly limit for “${who}”.`, "ok");
    } catch (e) {
      showToast(`Could not remove limit: ${e.message || e}`, "error");
    }
  });

  loadLogs();
  startNotifyPolling();
})();
