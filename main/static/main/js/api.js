(function () {
  const TOKEN_KEY = "squad_gg_token";
  const USER_KEY = "squad_gg_user";

  function getToken() {
    return localStorage.getItem(TOKEN_KEY) || "";
  }

  function getUser() {
    try {
      const raw = localStorage.getItem(USER_KEY);
      return raw ? JSON.parse(raw) : null;
    } catch {
      return null;
    }
  }

  function setAuth(token, user) {
    if (token) localStorage.setItem(TOKEN_KEY, token);
    if (user) localStorage.setItem(USER_KEY, JSON.stringify(user));
    renderNavbarAuth();
  }

  function clearAuth() {
    localStorage.removeItem(TOKEN_KEY);
    localStorage.removeItem(USER_KEY);
    renderNavbarAuth();
  }

  function esc(value) {
    if (value === null || value === undefined) return "";
    return String(value)
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function extractErrorMessage(payload, fallback) {
    if (!payload) return fallback;
    if (typeof payload === "string") return payload;
    if (payload.detail) return payload.detail;
    if (Array.isArray(payload.non_field_errors) && payload.non_field_errors.length) {
      return payload.non_field_errors.join(" ");
    }
    const parts = [];
    for (const [key, val] of Object.entries(payload)) {
      if (Array.isArray(val)) {
        parts.push(`${key}: ${val.join(", ")}`);
      } else if (typeof val === "string") {
        parts.push(`${key}: ${val}`);
      }
    }
    return parts.length ? parts.join(" | ") : fallback;
  }

  async function request(path, options = {}) {
    const headers = { ...(options.headers || {}) };
    const token = getToken();
    if (token) {
      headers["Authorization"] = `Token ${token}`;
    }

    let body = options.body;
    if (body && typeof body === "object" && !(body instanceof FormData)) {
      headers["Content-Type"] = "application/json";
      body = JSON.stringify(body);
    }

    const response = await fetch(path, {
      method: options.method || "GET",
      headers,
      body,
    });

    if (response.status === 204) {
      return null;
    }

    const contentType = response.headers.get("content-type") || "";
    const data = contentType.includes("application/json")
      ? await response.json().catch(() => null)
      : await response.text().catch(() => null);

    if (!response.ok) {
      if (response.status === 401 && token && !options.skipAuthClear) {
        clearAuth();
      }
      const message = extractErrorMessage(data, `Xatolik (${response.status})`);
      const err = new Error(message);
      err.status = response.status;
      err.data = data;
      throw err;
    }

    return data;
  }

  async function syncCurrentUser() {
    const token = getToken();
    if (!token) {
      renderNavbarAuth();
      return null;
    }
    try {
      const user = await request("/api/auth/account/");
      setAuth(token, user);
      return user;
    } catch {
      return null;
    }
  }

  function showToast(message, type = "info") {
    const container = document.getElementById("toastContainer");
    if (!container) return;
    const el = document.createElement("div");
    el.className = `toast toast-${type}`;
    el.textContent = message;
    container.appendChild(el);
    setTimeout(() => {
      el.remove();
    }, 3800);
  }

  function openModal(id) {
    const modal = document.getElementById(id);
    if (modal) modal.classList.add("open");
  }

  function closeModal(id) {
    const modal = document.getElementById(id);
    if (modal) modal.classList.remove("open");
  }

  function renderNavbarAuth() {
    const container = document.getElementById("navAuth");
    if (!container) return;
    const token = getToken();
    const user = getUser();

    if (!token || !user) {
      container.innerHTML = `<a href="/auth/" class="btn btn-primary btn-sm">Kirish / Ro'yxatdan o'tish</a>`;
      return;
    }

    const displayName = user.profile?.nickname || user.username;
    const tokens = formatTokens(user.profile?.token_balance || 0);
    const rankBadge = renderSiteRankBadge(
      user.profile?.site_rank,
      user.profile?.site_rank_label
    );
    const adminBadge = user.is_superuser
      ? `<span class="badge badge-amber">SUPERADMIN</span>`
      : user.is_staff
      ? `<span class="badge badge-amber">ADMIN</span>`
      : "";

    container.innerHTML = `
      <a href="/profile/" class="nav-user-pill" title="Profil va Token hamyoni">
        <span class="dot"></span>
        <span>${esc(displayName)}</span>
        ${rankBadge}
        <span class="nav-token-chip">🪙 ${esc(tokens)}</span>
        ${adminBadge}
      </a>
      <button type="button" class="btn btn-ghost btn-sm" id="navLogoutBtn">Chiqish</button>
    `;

    const logoutBtn = document.getElementById("navLogoutBtn");
    if (logoutBtn) {
      logoutBtn.addEventListener("click", async () => {
        try {
          await request("/api/auth/logout/", { method: "POST" });
        } catch {
          // Ignore network errors on logout
        }
        clearAuth();
        showToast("Tizimdan chiqdingiz.", "info");
        if (window.location.pathname === "/profile/") {
          window.location.href = "/auth/";
        } else {
          window.dispatchEvent(new CustomEvent("auth:changed"));
        }
      });
    }
  }

  function renderSiteRankBadge(rankKey, rankLabel) {
    if (!rankKey && !rankLabel) return "";
    const meta = {
      askar: { icon: "🎖️", cls: "badge-muted", label: "Askar" },
      qomondon: { icon: "⚔️", cls: "badge-cyan", label: "Qo'mondon" },
      general: { icon: "⭐", cls: "badge-purple", label: "General" },
      imperator: { icon: "👑", cls: "badge-amber", label: "IMPERATOR" },
    }[rankKey] || { icon: "🎖️", cls: "badge-cyan", label: rankLabel };
    return `<span class="badge ${meta.cls}">${meta.icon} ${esc(rankLabel || meta.label)}</span>`;
  }

  function formatTokens(amount) {
    const num = Number(amount || 0);
    if (!Number.isFinite(num)) return "0";
    return Math.trunc(num)
      .toString()
      .replace(/\B(?=(\d{3})+(?!\d))/g, " ");
  }

  function formatDate(iso) {
    if (!iso) return "—";
    const d = new Date(iso);
    if (Number.isNaN(d.getTime())) return iso;
    return d.toLocaleString("uz-UZ", {
      year: "numeric",
      month: "short",
      day: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    });
  }

  document.addEventListener("DOMContentLoaded", () => {
    renderNavbarAuth();
    syncCurrentUser();

    const toggle = document.getElementById("navToggle");
    const links = document.getElementById("navLinks");
    if (toggle && links) {
      toggle.addEventListener("click", () => {
        links.classList.toggle("open");
      });
    }

    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape") {
        document.querySelectorAll(".modal-backdrop.open").forEach((m) => m.classList.remove("open"));
      }
    });

    document.querySelectorAll(".modal-backdrop").forEach((backdrop) => {
      backdrop.addEventListener("click", (e) => {
        if (e.target === backdrop) backdrop.classList.remove("open");
      });
    });
  });

  window.SquadAPI = {
    getToken,
    getUser,
    setAuth,
    clearAuth,
    request,
    syncCurrentUser,
    showToast,
    openModal,
    closeModal,
    esc,
    formatDate,
    formatTokens,
    renderSiteRankBadge,
  };
})();
