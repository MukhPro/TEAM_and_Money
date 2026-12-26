document.addEventListener("DOMContentLoaded", async () => {
  const {
    request,
    getToken,
    setAuth,
    clearAuth,
    showToast,
    openModal,
    closeModal,
    esc,
    formatDate,
    formatTokens,
    renderSiteRankBadge,
  } = window.SquadAPI;

  const gate = document.getElementById("profileAuthGate");
  const dash = document.getElementById("profileDashboard");

  document.querySelectorAll("[data-close-modal]").forEach((btn) => {
    btn.addEventListener("click", () => closeModal(btn.dataset.closeModal));
  });

  if (!getToken()) {
    gate.style.display = "block";
    return;
  }

  dash.style.display = "grid";

  async function loadAll() {
    try {
      const requests = [
        request("/api/auth/account/"),
        request("/api/profile/"),
        request("/api/games/"),
        request("/api/tokens/transactions/"),
      ];
      const [account, profile, games, txs] = await Promise.all(requests);
      let usersList = [];
      if (account.is_superuser) {
        usersList = await request("/api/users/").catch(() => []);
      }
      setAuth(getToken(), { ...account, profile });
      populateGames(games);
      populateAdminUsers(usersList, account);
      renderAll(account, profile, txs);
    } catch (err) {
      if (err.status === 401) {
        gate.style.display = "block";
        dash.style.display = "none";
      } else {
        showToast(err.message, "error");
      }
    }
  }

  function populateGames(games) {
    const sel = document.getElementById("rankGame");
    sel.innerHTML = games
      .map((g) => `<option value="${g.id}">${esc(g.name)}</option>`)
      .join("");
  }

  function populateAdminUsers(users, currentAccount) {
    const sel = document.getElementById("adminTokenUserSelect");
    if (!sel) return;
    const prevVal = sel.value;
    const options = [
      `<option value="">-- O'zimga (${esc(currentAccount.username)}) yoki pastga yozing --</option>`,
      ...users.map((u) => {
        const bal =
          typeof u.token_balance === "number"
            ? ` — ${formatTokens(u.token_balance)} Token`
            : "";
        return `<option value="${u.id}">${esc(u.nickname)} (@${esc(u.username)})${
          u.id === currentAccount.id ? " [siz]" : ""
        }${esc(bal)}</option>`;
      }),
    ];
    sel.innerHTML = options.join("");
    if (prevVal) sel.value = prevVal;
  }

  function renderAll(account, profile, txs = []) {
    const nick = profile?.nickname || account.username;
    document.getElementById("gamerAvatar").textContent = nick.slice(0, 2).toUpperCase();
    document.getElementById("gamerNick").textContent = nick;
    document.getElementById("gamerUsername").textContent = `@${account.username}`;
    document.getElementById("gamerBio").textContent = profile?.bio || "Bio kiritilmagan.";
    document.getElementById("walletBalance").textContent = `🪙 ${formatTokens(profile?.token_balance || 0)} Token`;

    const passEl = document.getElementById("walletPassStatus");
    const rankText = profile?.site_rank_label ? ` • Unvon: ${profile.site_rank_label}` : "";
    if (account.is_superuser) {
      passEl.textContent = `Ruxsatnoma: Superadmin (Bepul & Cheksiz)${rankText}`;
    } else if (profile?.has_active_organizer_pass) {
      if (profile.organizer_plan === "lifetime") {
        passEl.textContent = `Ruxsatnoma: Bir umrlik${rankText}`;
      } else {
        passEl.textContent = `Ruxsatnoma: ${profile.organizer_plan} (${formatDate(profile.organizer_expires_at)} gacha)${rankText}`;
      }
    } else {
      passEl.textContent = `Turnir ruxsatnomasi: Faol emas${rankText}`;
    }

    const txBox = document.getElementById("tokenTxList");
    const clearTxBtn = document.getElementById("clearTokenTxBtn");
    if (clearTxBtn) {
      clearTxBtn.style.display = txs.length ? "inline-flex" : "none";
    }
    if (!txs.length) {
      txBox.innerHTML = `<div style="color:var(--text-muted);font-size:0.88rem;">Hozircha token harakatlari yo'q.</div>`;
    } else {
      txBox.innerHTML = txs
        .map((tx) => {
          const pos = tx.amount >= 0;
          return `
            <div class="tx-row">
              <div>
                <strong>${esc(tx.note || tx.tx_type)}</strong>
                <div style="font-size:0.76rem;color:var(--text-dim);">${esc(formatDate(tx.created_at))} • Qoldiq: ${esc(formatTokens(tx.balance_after))}</div>
              </div>
              <div class="tx-right">
                <span class="${pos ? "tx-amt-pos" : "tx-amt-neg"}">${pos ? "+" : ""}${esc(formatTokens(tx.amount))}</span>
                <button type="button" class="btn btn-danger btn-sm" data-del-tx="${tx.id}" title="O'chirish">×</button>
              </div>
            </div>`;
        })
        .join("");

      txBox.querySelectorAll("[data-del-tx]").forEach((btn) => {
        btn.addEventListener("click", async () => {
          try {
            await request(`/api/tokens/transactions/${btn.dataset.delTx}/`, {
              method: "DELETE",
            });
            showToast("Tarix yozuvi o'chirildi.", "info");
            await loadAll();
          } catch (err) {
            showToast(err.message, "error");
          }
        });
      });
    }

    const badges = [];
    if (account.is_superuser) badges.push(`<span class="badge badge-amber">SUPERADMIN</span>`);
    else if (account.is_staff) badges.push(`<span class="badge badge-amber">ADMIN / STAFF</span>`);
    if (profile?.site_rank) {
      badges.push(renderSiteRankBadge(profile.site_rank, profile.site_rank_label));
    }
    if (profile?.gender === "male") badges.push(`<span class="badge badge-purple">♂️ Male</span>`);
    if (profile?.gender === "female") badges.push(`<span class="badge badge-purple">♀️ Female</span>`);
    if (profile?.telegram_username) {
      badges.push(`<span class="badge badge-cyan">TG: @${esc(profile.telegram_username)}</span>`);
    }
    document.getElementById("gamerBadges").innerHTML = badges.join("");

    document.getElementById("profNickname").value = profile?.nickname || "";
    document.getElementById("profGender").value = profile?.gender || "";
    document.getElementById("profTelegram").value = profile?.telegram_username || "";
    document.getElementById("profBio").value = profile?.bio || "";

    document.getElementById("accUsername").value = account.username || "";
    document.getElementById("accEmail").value = account.email || "";
    document.getElementById("accFirstName").value = account.first_name || "";
    document.getElementById("accLastName").value = account.last_name || "";

    const adminTokenCard = document.getElementById("adminTokenCard");
    if (adminTokenCard) {
      adminTokenCard.style.display = account.is_superuser ? "block" : "none";
    }

    renderRanks(profile?.ranks || []);
  }

  function renderRanks(ranks) {
    const list = document.getElementById("ranksList");
    if (!ranks.length) {
      list.innerHTML = `<div style="color:var(--text-muted);font-size:0.88rem;">Hozircha rank qo'shilmagan.</div>`;
      return;
    }
    list.innerHTML = ranks
      .map(
        (r) => `
        <div class="rank-item">
          <div>
            <div class="rank-item-title">${esc(r.game_name)}</div>
            <div class="rank-item-sub">${esc(r.rank_label)}${r.role ? ` • ${esc(r.role)}` : ""}</div>
          </div>
          <button type="button" class="btn btn-danger btn-sm" data-del-rank="${r.id}">×</button>
        </div>`
      )
      .join("");

    list.querySelectorAll("[data-del-rank]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        try {
          await request(`/api/profile/ranks/${btn.dataset.delRank}/`, { method: "DELETE" });
          showToast("Rank o'chirildi.", "success");
          await loadAll();
        } catch (err) {
          showToast(err.message, "error");
        }
      });
    });
  }

  document.getElementById("profileForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      await request("/api/profile/", {
        method: "PATCH",
        body: {
          nickname: document.getElementById("profNickname").value.trim(),
          gender: document.getElementById("profGender").value,
          telegram_username: document.getElementById("profTelegram").value.trim(),
          bio: document.getElementById("profBio").value.trim(),
        },
      });
      showToast("Profil yangilandi!", "success");
      await loadAll();
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  document.getElementById("deleteProfileBtn").addEventListener("click", async () => {
    try {
      await request("/api/profile/", { method: "DELETE" });
      showToast("Profil o'chirildi (keyingi kirishda avtomatik yangilanadi).", "info");
      await loadAll();
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  document.getElementById("rankForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      await request("/api/profile/ranks/", {
        method: "POST",
        body: {
          game: Number(document.getElementById("rankGame").value),
          rank_label: document.getElementById("rankLabel").value.trim(),
          role: document.getElementById("rankRole").value.trim(),
        },
      });
      document.getElementById("rankLabel").value = "";
      document.getElementById("rankRole").value = "";
      showToast("O'yin ranki saqlandi!", "success");
      await loadAll();
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  document.getElementById("accountForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      const updated = await request("/api/auth/account/", {
        method: "PATCH",
        body: {
          username: document.getElementById("accUsername").value.trim(),
          email: document.getElementById("accEmail").value.trim(),
          first_name: document.getElementById("accFirstName").value.trim(),
          last_name: document.getElementById("accLastName").value.trim(),
        },
      });
      setAuth(getToken(), updated);
      showToast("Akkaunt ma'lumotlari yangilandi!", "success");
      await loadAll();
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  document.getElementById("passwordForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      const res = await request("/api/auth/change-password/", {
        method: "POST",
        body: {
          current_password: document.getElementById("curPassword").value,
          new_password: document.getElementById("newPassword").value,
        },
      });
      setAuth(res.token, window.SquadAPI.getUser());
      e.target.reset();
      showToast("Parol muvaffaqiyatli almashtirildi!", "success");
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  document.getElementById("logoutBtn").addEventListener("click", async () => {
    try {
      await request("/api/auth/logout/", { method: "POST" });
    } catch {
      // ignore
    }
    clearAuth();
    showToast("Tizimdan chiqdingiz.", "info");
    window.location.href = "/auth/";
  });

  document.getElementById("openDeleteAccountBtn").addEventListener("click", () => {
    openModal("deleteAccountModal");
  });

  document.getElementById("deleteAccountForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const pwd = document.getElementById("delAccPassword").value;
    const body = pwd ? { password: pwd } : {};
    try {
      await request("/api/auth/account/", {
        method: "DELETE",
        body,
      });
      clearAuth();
      closeModal("deleteAccountModal");
      showToast("Akkaunt o'chirildi.", "info");
      window.location.href = "/auth/";
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  document.querySelectorAll("[data-self-token]").forEach((btn) => {
    btn.addEventListener("click", async () => {
      const amount = Number(btn.dataset.selfToken);
      try {
        await request("/api/tokens/grant/", {
          method: "POST",
          body: { amount, note: "Admin o'z hisobiga token tashladi" },
        });
        showToast(`Hisobingizga +${formatTokens(amount)} Token qo'shildi!`, "success");
        await loadAll();
      } catch (err) {
        showToast(err.message, "error");
      }
    });
  });

  const clearTxBtn = document.getElementById("clearTokenTxBtn");
  if (clearTxBtn) {
    clearTxBtn.addEventListener("click", async () => {
      try {
        await request("/api/tokens/transactions/", { method: "DELETE" });
        showToast("Token tarixi tozalandi.", "success");
        await loadAll();
      } catch (err) {
        showToast(err.message, "error");
      }
    });
  }

  document.getElementById("adminTokenUserSelect").addEventListener("change", (e) => {
    if (e.target.value) {
      document.getElementById("adminTokenUsername").value = "";
    }
  });

  async function submitAdminTokenAction(actionType) {
    const selectedUserId = document.getElementById("adminTokenUserSelect").value;
    const username = document.getElementById("adminTokenUsername").value.trim();
    const amount = Number(document.getElementById("adminTokenAmount").value);
    const note = document.getElementById("adminTokenNote").value.trim();
    if (!amount || amount < 1) {
      showToast("Token miqdorini kiriting.", "error");
      return;
    }
    const payload = { amount, note };
    if (username) {
      payload.username = username;
    } else if (selectedUserId) {
      payload.user_id = Number(selectedUserId);
    }

    const endpoint = actionType === "deduct" ? "/api/tokens/deduct/" : "/api/tokens/grant/";
    try {
      const res = await request(endpoint, {
        method: "POST",
        body: payload,
      });
      const actionMsg =
        actionType === "deduct"
          ? `${res.username} hisobidan -${formatTokens(amount)} Token yechildi! Qoldiq: ${formatTokens(res.token_balance)} Token`
          : `${res.username} hisobiga +${formatTokens(amount)} Token tushirildi! Yangi balans: ${formatTokens(res.token_balance)} Token`;
      showToast(actionMsg, actionType === "deduct" ? "info" : "success");
      document.getElementById("adminTokenNote").value = "";
      await loadAll();
    } catch (err) {
      showToast(err.message, "error");
    }
  }

  document.getElementById("adminTokenForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    await submitAdminTokenAction("grant");
  });

  document.getElementById("deductTokenBtn").addEventListener("click", async () => {
    await submitAdminTokenAction("deduct");
  });

  await loadAll();
});
