document.addEventListener("DOMContentLoaded", async () => {
  const {
    request,
    getToken,
    getUser,
    showToast,
    esc,
    formatDate,
    renderSiteRankBadge,
  } = window.SquadAPI;

  const MAX_MESSAGES = 50;
  const feedEl = document.getElementById("globalChatMessages");
  const formEl = document.getElementById("globalChatForm");
  const inputEl = document.getElementById("globalChatInput");
  const loginPromptEl = document.getElementById("globalChatLoginPrompt");
  const countBadgeEl = document.getElementById("chatCountBadge");
  const clearBtnEl = document.getElementById("clearGlobalChatBtn");

  let chatSnapshot = "";
  let clearConfirmPending = false;
  let clearConfirmTimer = null;

  function resetClearButton() {
    clearConfirmPending = false;
    if (clearConfirmTimer) clearTimeout(clearConfirmTimer);
    if (clearBtnEl) clearBtnEl.textContent = "🗑️ Chatni tozalash";
  }

  function updateComposerVisibility() {
    const token = getToken();
    const user = getUser();
    const isLoggedIn = Boolean(token && user);
    formEl.style.display = isLoggedIn ? "flex" : "none";
    loginPromptEl.style.display = isLoggedIn ? "none" : "flex";
    clearBtnEl.style.display = user && user.is_staff ? "inline-flex" : "none";
  }

  function renderMessage(msg, index) {
    const user = getUser();
    const isMine = Boolean(user && user.id === msg.sender);
    const canDelete = Boolean(user && (isMine || user.is_staff));
    const displayName = msg.sender_nickname || msg.sender_username;
    const rankBadge = renderSiteRankBadge(
      msg.sender_site_rank,
      msg.sender_site_rank_label
    );
    const staffBadge = msg.sender_is_superuser
      ? `<span class="badge badge-amber">SUPERADMIN</span>`
      : msg.sender_is_staff
      ? `<span class="badge badge-amber">ADMIN</span>`
      : "";

    return `
      <div class="chats-msg ${isMine ? "mine" : ""}" data-msg-id="${msg.id}">
        <div class="chats-msg-meta">
          <div class="chats-msg-author">
            <span class="chats-msg-sender">${esc(displayName)}</span>
            ${rankBadge}
            ${staffBadge}
          </div>
          <div class="chats-msg-actions">
            <span title="Navbatdagi o'rni">#${index + 1}</span>
            <span>•</span>
            <span>${esc(formatDate(msg.created_at))}</span>
            ${
              canDelete
                ? `<button type="button" class="chats-del-btn" data-del-msg="${msg.id}" title="Xabarni o'chirish">&times;</button>`
                : ""
            }
          </div>
        </div>
        <div class="chats-msg-text">${esc(msg.content)}</div>
        ${
          msg.is_censored
            ? `<div class="chats-censor-note">🛡️ Taqiqlangan so'zlar ### bilan berkitildi</div>`
            : ""
        }
      </div>`;
  }

  function bindDeleteHandlers() {
    feedEl.querySelectorAll("[data-del-msg]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const msgId = btn.dataset.delMsg;
        try {
          await request(`/api/chats/${msgId}/`, { method: "DELETE" });
          showToast("Xabar o'chirildi.", "info");
          await fetchMessages(true);
        } catch (err) {
          showToast(err.message, "error");
        }
      });
    });
  }

  async function fetchMessages(force = false) {
    try {
      const msgs = await request("/api/chats/");
      const snap = JSON.stringify(msgs);
      if (!force && snap === chatSnapshot) return;

      const wasAtBottom =
        force ||
        feedEl.scrollHeight - feedEl.scrollTop - feedEl.clientHeight < 90;

      chatSnapshot = snap;
      countBadgeEl.textContent = `${msgs.length} / ${MAX_MESSAGES}`;

      if (!msgs.length) {
        feedEl.innerHTML = `<div class="chats-empty">Hali xabarlar yo'q. Birinchi bo'lib salom yozing!</div>`;
        return;
      }

      feedEl.innerHTML = msgs.map((m, idx) => renderMessage(m, idx)).join("");
      bindDeleteHandlers();
      if (wasAtBottom) {
        feedEl.scrollTop = feedEl.scrollHeight;
      }
    } catch (err) {
      if (force) showToast(err.message, "error");
    }
  }

  formEl.addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!getToken()) {
      showToast("Xabar yozish uchun tizimga kiring.", "error");
      window.location.href = "/auth/";
      return;
    }

    const content = inputEl.value.trim();
    if (!content) return;
    inputEl.value = "";

    try {
      const msg = await request("/api/chats/", {
        method: "POST",
        body: { content },
      });
      if (msg.was_censored) {
        showToast("Taqiqlangan so'zlar ### bilan almashtirildi.", "info");
      }
      await fetchMessages(true);
    } catch (err) {
      inputEl.value = content;
      showToast(err.message, "error");
    }
  });

  clearBtnEl.addEventListener("click", async () => {
    if (!clearConfirmPending) {
      clearConfirmPending = true;
      clearBtnEl.textContent = "Tasdiqlang: Tozalash";
      clearConfirmTimer = setTimeout(resetClearButton, 3500);
      return;
    }
    try {
      await request("/api/chats/", { method: "DELETE" });
      resetClearButton();
      showToast("Umumiy chat tozalandi.", "success");
      await fetchMessages(true);
    } catch (err) {
      resetClearButton();
      showToast(err.message, "error");
    }
  });

  window.addEventListener("auth:changed", () => {
    updateComposerVisibility();
    fetchMessages(true);
  });

  updateComposerVisibility();
  await fetchMessages(true);

  setInterval(() => {
    if (!document.hidden) {
      fetchMessages(false);
    }
  }, 2000);
});
