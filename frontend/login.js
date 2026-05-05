(function () {
  const LS_API = "print_tracking_api_base";
  const LS_TOKEN = "print_tracking_admin_token";

  const $ = (id) => document.getElementById(id);
  const errEl = $("loginError");

  if (sessionStorage.getItem(LS_TOKEN)) {
    window.location.replace("index.html");
    return;
  }

  function getApiBase() {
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

  $("btnLogin").addEventListener("click", async () => {
    errEl.textContent = "";
    const base = getApiBase();
    const username = $("username").value.trim();
    const password = $("password").value;
    if (!base) {
      errEl.textContent =
        "This site has no API URL configured. Set PRINT_TRACKING_API_BASE in config.js and reload.";
      return;
    }
    if (!username || !password) {
      errEl.textContent = "Enter username and password.";
      return;
    }
    try {
      const res = await fetch(`${base}/auth/login`, {
        method: "POST",
        headers: { "Content-Type": "application/json", Accept: "application/json" },
        body: JSON.stringify({ username, password }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        let msg = data.detail || `Login failed (${res.status})`;
        if (Array.isArray(data.detail)) {
          msg = data.detail.map((x) => x.msg || JSON.stringify(x)).join("; ");
        }
        errEl.textContent = msg;
        return;
      }
      if (!data.access_token) {
        errEl.textContent = "Invalid response from server.";
        return;
      }
      try {
        localStorage.setItem(LS_API, base);
      } catch {
        /* ignore */
      }
      sessionStorage.setItem(LS_TOKEN, data.access_token);
      window.location.replace("index.html");
    } catch (e) {
      errEl.textContent = e.message || "Network error — check config.js API URL and that the server is running.";
    }
  });
})();
