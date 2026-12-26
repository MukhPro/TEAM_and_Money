document.addEventListener("DOMContentLoaded", async () => {
  const { request, getToken, getUser, showToast, openModal, closeModal, esc, formatDate } =
    window.SquadAPI;

  const teamsGrid = document.getElementById("teamsGrid");
  const chatModal = document.getElementById("teamChatModal");
  const chatMessagesBox = document.getElementById("chatMessagesBox");
  const clearChatBtn = document.getElementById("clearChatBtn");
  let teamsCache = [];
  let teamsSnapshot = "";
  let chatSnapshot = "";
  let searchTimer = null;
  let activeChatTeamId = null;
  let clearConfirmPending = false;
  let clearConfirmTimer = null;

  document.querySelectorAll("[data-close-modal]").forEach((btn) => {
    btn.addEventListener("click", () => {
      closeModal(btn.dataset.closeModal);
      if (btn.dataset.closeModal === "teamChatModal") {
        activeChatTeamId = null;
        resetClearButton();
      }
    });
  });

  function resetClearButton() {
    clearConfirmPending = false;
    if (clearConfirmTimer) clearTimeout(clearConfirmTimer);
    clearChatBtn.textContent = "🗑️ Chatni tozalash";
  }

  async function init() {
    try {
      const games = await request("/api/games/");
      document.getElementById("teamGame").innerHTML = games
        .map((g) => `<option value="${g.id}">${esc(g.name)}</option>`)
        .join("");
      await loadTeams(true);
    } catch (err) {
      showToast(err.message, "error");
    }
  }

  async function loadTeams(force = false) {
    try {
      const data = await request("/api/teams/");
      const snap = JSON.stringify(data);
      if (!force && snap === teamsSnapshot) return;
      teamsSnapshot = snap;
      teamsCache = data;
      renderTeams(teamsCache);
    } catch (err) {
      if (force) showToast(err.message, "error");
    }
  }

  function renderTeams(teams) {
    if (!teams.length) {
      teamsGrid.innerHTML = `
        <div class="empty-state" style="grid-column:1/-1;">
          <h3>Hozircha jamoalar yo'q</h3>
          <p>Birinchi bo'lib o'z jamoangizni yarating!</p>
        </div>`;
      return;
    }

    const user = getUser();
    const roleMap = {
      captain: { label: "Kapitan", cls: "badge-amber" },
      player: { label: "O'yinchi", cls: "badge-cyan" },
      sub: { label: "Zaxira", cls: "badge-muted" },
    };

    teamsGrid.innerHTML = teams
      .map((team) => {
        const isCap = user && (user.id === team.captain || user.is_staff);
        const isMember =
          user &&
          (isCap || (team.memberships || []).some((m) => m.user === user.id));

        const membersHtml = (team.memberships || [])
          .map((m) => {
            const roleInfo = roleMap[m.role] || { label: m.role, cls: "badge-muted" };
            const canRemove = isCap && m.user !== team.captain;
            return `
              <div class="roster-row">
                <div class="roster-user">
                  <span>👤 ${esc(m.username)}</span>
                  <span class="badge ${roleInfo.cls}">${esc(roleInfo.label)}</span>
                </div>
                ${
                  canRemove
                    ? `<button type="button" class="btn btn-danger btn-sm" data-rem-team="${team.id}" data-rem-user="${m.user}" title="A'zoni chiqarish">×</button>`
                    : ""
                }
              </div>`;
          })
          .join("");

        return `
          <article class="card team-card">
            <div>
              <div class="team-header">
                <div>
                  <div class="team-title-row">
                    ${team.tag ? `<span class="team-tag">[${esc(team.tag)}]</span>` : ""}
                    <h3 class="team-name">${esc(team.name)}</h3>
                  </div>
                  <div class="team-meta">👑 Kapitan: <strong>${esc(team.captain_username)}</strong></div>
                </div>
                <span class="badge badge-purple">${esc(team.game_name)}</span>
              </div>

              <div class="roster-box" style="margin-top:14px;">
                <div class="roster-title">Roster (${(team.memberships || []).length} a'zo)</div>
                <div class="roster-list">${membersHtml}</div>
              </div>
            </div>

            ${
              isMember
                ? `<div class="team-actions">
                    <button type="button" class="btn btn-primary btn-sm" data-open-chat="${team.id}">💬 Jamoa chati</button>
                    ${
                      isCap
                        ? `<button type="button" class="btn btn-success btn-sm" data-add-member="${team.id}">+ A'zo qo'shish</button>
                           <button type="button" class="btn btn-danger btn-sm" data-del-team="${team.id}">O'chirish</button>`
                        : ""
                    }
                  </div>`
                : ""
            }
          </article>`;
      })
      .join("");

    teamsGrid.querySelectorAll("[data-open-chat]").forEach((btn) => {
      btn.addEventListener("click", () => openTeamChat(Number(btn.dataset.openChat)));
    });

    teamsGrid.querySelectorAll("[data-add-member]").forEach((btn) => {
      btn.addEventListener("click", () => {
        document.getElementById("addMemberTeamId").value = btn.dataset.addMember;
        document.getElementById("memberSearchInput").value = "";
        document.getElementById("memberUsername").value = "";
        document.getElementById("userSearchResults").innerHTML = "";
        openModal("addMemberModal");
      });
    });

    teamsGrid.querySelectorAll("[data-rem-user]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const teamId = btn.dataset.remTeam;
        const userId = Number(btn.dataset.remUser);
        try {
          await request(`/api/teams/${teamId}/remove-member/`, {
            method: "POST",
            body: { user_id: userId },
          });
          showToast("A'zo jamoadan chiqarildi.", "success");
          await loadTeams(true);
        } catch (err) {
          showToast(err.message, "error");
        }
      });
    });

    teamsGrid.querySelectorAll("[data-del-team]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        try {
          await request(`/api/teams/${btn.dataset.delTeam}/`, { method: "DELETE" });
          showToast("Jamoa o'chirildi.", "success");
          await loadTeams(true);
        } catch (err) {
          showToast(err.message, "error");
        }
      });
    });
  }

  async function openTeamChat(teamId) {
    const team = teamsCache.find((t) => t.id === teamId);
    const user = getUser();
    const isCapOrStaff = Boolean(team && user && (team.captain === user.id || user.is_staff));

    activeChatTeamId = teamId;
    chatSnapshot = "";
    resetClearButton();
    clearChatBtn.style.display = isCapOrStaff ? "inline-flex" : "none";

    document.getElementById("chatTeamId").value = String(teamId);
    document.getElementById("chatTeamTitle").textContent = team
      ? `${team.name} — Jamoa Chati`
      : "Jamoa Chati";
    chatMessagesBox.innerHTML = `<div class="chat-empty">Xabarlar yuklanmoqda...</div>`;
    openModal("teamChatModal");
    await fetchChatMessages(true);
    document.getElementById("chatInput").focus();
  }

  function renderMessageBubble(m) {
    const user = getUser();
    const team = teamsCache.find((t) => t.id === m.team);
    const isMine = user && user.id === m.sender;
    const canDelete =
      user && (isMine || user.is_staff || (team && team.captain === user.id));

    return `
      <div class="chat-msg ${isMine ? "mine" : ""}" data-msg-id="${m.id}">
        <div class="chat-msg-meta">
          <span class="chat-msg-sender">${esc(m.sender_nickname || m.sender_username)}</span>
          <div class="chat-msg-actions">
            <span>${esc(formatDate(m.created_at))}</span>
            ${
              canDelete
                ? `<button type="button" class="chat-del-btn" data-del-msg="${m.id}" title="Xabarni o'chirish">&times;</button>`
                : ""
            }
          </div>
        </div>
        <div class="chat-msg-text">${esc(m.content)}</div>
        ${
          m.is_censored
            ? `<div class="chat-shadow-note">🔒 Taqiqlangan so'z ### qilindi (faqat sizga ko'rinadi)</div>`
            : ""
        }
      </div>`;
  }

  function bindMessageDeleteHandlers() {
    chatMessagesBox.querySelectorAll("[data-del-msg]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        if (!activeChatTeamId) return;
        const msgId = btn.dataset.delMsg;
        try {
          await request(`/api/teams/${activeChatTeamId}/messages/${msgId}/`, {
            method: "DELETE",
          });
          showToast("Xabar o'chirildi.", "info");
          await fetchChatMessages(true);
        } catch (err) {
          showToast(err.message, "error");
        }
      });
    });
  }

  async function fetchChatMessages(force = false) {
    if (!activeChatTeamId || !chatModal.classList.contains("open")) {
      activeChatTeamId = null;
      return;
    }
    try {
      const msgs = await request(`/api/teams/${activeChatTeamId}/messages/`);
      const snap = JSON.stringify(msgs);
      if (!force && snap === chatSnapshot) return;

      const wasAtBottom =
        force ||
        chatMessagesBox.scrollHeight - chatMessagesBox.scrollTop - chatMessagesBox.clientHeight < 90;

      chatSnapshot = snap;
      if (!msgs.length) {
        chatMessagesBox.innerHTML = `<div class="chat-empty">Hali xabarlar yo'q. Birinchi bo'lib yozing!</div>`;
        return;
      }

      chatMessagesBox.innerHTML = msgs.map(renderMessageBubble).join("");
      bindMessageDeleteHandlers();
      if (wasAtBottom) {
        chatMessagesBox.scrollTop = chatMessagesBox.scrollHeight;
      }
    } catch (err) {
      if (force) showToast(err.message, "error");
    }
  }

  clearChatBtn.addEventListener("click", async () => {
    if (!activeChatTeamId) return;
    if (!clearConfirmPending) {
      clearConfirmPending = true;
      clearChatBtn.textContent = "Tasdiqlang: Tozalash";
      clearConfirmTimer = setTimeout(resetClearButton, 3500);
      return;
    }
    try {
      await request(`/api/teams/${activeChatTeamId}/messages/`, { method: "DELETE" });
      resetClearButton();
      showToast("Jamoa chati tozalandi.", "success");
      await fetchChatMessages(true);
    } catch (err) {
      resetClearButton();
      showToast(err.message, "error");
    }
  });

  document.getElementById("teamChatForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const teamId = Number(document.getElementById("chatTeamId").value);
    const input = document.getElementById("chatInput");
    const content = input.value.trim();
    if (!teamId || !content) return;
    input.value = "";
    try {
      const msg = await request(`/api/teams/${teamId}/messages/`, {
        method: "POST",
        body: { content },
      });
      if (msg.was_censored) {
        showToast("Taqiqlangan so'zlar ### qilindi — bu xabar faqat sizga ko'rinadi.", "info");
      }
      await fetchChatMessages(true);
    } catch (err) {
      input.value = content;
      showToast(err.message, "error");
    }
  });

  document.getElementById("newTeamBtn").addEventListener("click", () => {
    if (!getToken()) {
      showToast("Jamoa yaratish uchun tizimga kiring.", "error");
      window.location.href = "/auth/";
      return;
    }
    document.getElementById("createTeamForm").reset();
    openModal("createTeamModal");
  });

  document.getElementById("createTeamForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      await request("/api/teams/", {
        method: "POST",
        body: {
          name: document.getElementById("teamName").value.trim(),
          tag: document.getElementById("teamTag").value.trim(),
          game: Number(document.getElementById("teamGame").value),
        },
      });
      closeModal("createTeamModal");
      showToast("Jamoa yaratildi!", "success");
      await loadTeams(true);
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  document.getElementById("memberSearchInput").addEventListener("input", (e) => {
    const q = e.target.value.trim();
    clearTimeout(searchTimer);
    if (!q) {
      document.getElementById("userSearchResults").innerHTML = "";
      return;
    }
    searchTimer = setTimeout(async () => {
      try {
        const users = await request(`/api/users/?q=${encodeURIComponent(q)}`);
        const box = document.getElementById("userSearchResults");
        if (!users.length) {
          box.innerHTML = `<div style="color:var(--text-dim);font-size:0.85rem;">O'yinchi topilmadi.</div>`;
          return;
        }
        box.innerHTML = users
          .map(
            (u) => `
            <button type="button" class="search-result-btn" data-pick-username="${esc(u.username)}">
              <span><strong>${esc(u.nickname)}</strong> <span style="color:var(--text-muted);">(@${esc(u.username)})</span></span>
              <span class="badge badge-cyan">Tanlash</span>
            </button>`
          )
          .join("");
        box.querySelectorAll("[data-pick-username]").forEach((btn) => {
          btn.addEventListener("click", () => {
            document.getElementById("memberUsername").value = btn.dataset.pickUsername;
          });
        });
      } catch (err) {
        showToast(err.message, "error");
      }
    }, 240);
  });

  document.getElementById("addMemberForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const teamId = document.getElementById("addMemberTeamId").value;
    const username = document.getElementById("memberUsername").value.trim();
    const role = document.getElementById("memberRole").value;
    if (!username) {
      showToast("Username kiriting yoki ro'yxatdan tanlang.", "error");
      return;
    }
    try {
      await request(`/api/teams/${teamId}/add-member/`, {
        method: "POST",
        body: { username, role },
      });
      closeModal("addMemberModal");
      showToast("O'yinchi jamoaga qo'shildi!", "success");
      await loadTeams(true);
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  // Live auto-refresh: team chat every 2.5s, teams list every 5s (zero flicker)
  setInterval(() => {
    if (document.hidden) return;
    if (activeChatTeamId && chatModal.classList.contains("open")) {
      fetchChatMessages(false);
    }
  }, 2500);

  setInterval(() => {
    if (document.hidden) return;
    loadTeams(false);
  }, 5000);

  window.addEventListener("auth:changed", () => renderTeams(teamsCache));
  await init();
});
