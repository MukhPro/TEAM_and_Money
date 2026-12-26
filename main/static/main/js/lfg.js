document.addEventListener("DOMContentLoaded", async () => {
  const { request, getToken, getUser, showToast, openModal, closeModal, esc, formatDate } =
    window.SquadAPI;

  let games = [];
  let postsCache = [];
  let postsSnapshot = "";
  let debounceTimer = null;

  const filterGame = document.getElementById("filterGame");
  const filterType = document.getElementById("filterType");
  const filterMic = document.getElementById("filterMic");
  const filterRank = document.getElementById("filterRank");
  const filterActive = document.getElementById("filterActive");
  const lfgGrid = document.getElementById("lfgGrid");

  document.querySelectorAll("[data-close-modal]").forEach((btn) => {
    btn.addEventListener("click", () => closeModal(btn.dataset.closeModal));
  });

  async function init() {
    try {
      games = await request("/api/games/");
      const opts = games.map((g) => `<option value="${esc(g.slug)}">${esc(g.name)}</option>`).join("");
      filterGame.innerHTML = `<option value="">Barcha o'yinlar</option>${opts}`;
      document.getElementById("lfgGame").innerHTML = games
        .map((g) => `<option value="${g.id}">${esc(g.name)}</option>`)
        .join("");

      const urlParams = new URLSearchParams(window.location.search);
      if (urlParams.get("game")) {
        filterGame.value = urlParams.get("game");
      }
      await loadPosts(true);
    } catch (err) {
      showToast(err.message, "error");
    }
  }

  async function loadPosts(force = false) {
    const params = new URLSearchParams();
    if (filterGame.value) params.set("game", filterGame.value);
    if (filterType.value) params.set("post_type", filterType.value);
    if (filterMic.value) params.set("has_mic", filterMic.value);
    if (filterRank.value.trim()) params.set("rank_requirement", filterRank.value.trim());
    if (filterActive.value !== "") params.set("is_active", filterActive.value);

    const qs = params.toString();
    try {
      const data = await request(`/api/lfg/${qs ? `?${qs}` : ""}`);
      const snap = JSON.stringify(data);
      if (!force && snap === postsSnapshot) return;
      postsSnapshot = snap;
      postsCache = data;
      renderPosts(postsCache);
    } catch (err) {
      if (force) showToast(err.message, "error");
    }
  }

  function renderPosts(posts) {
    if (!posts.length) {
      lfgGrid.innerHTML = `
        <div class="empty-state" style="grid-column:1/-1;">
          <h3>Mos e'lonlar topilmadi</h3>
          <p>Filterni o'zgartiring yoki birinchi bo'lib yangi e'lon qo'shing.</p>
        </div>`;
      return;
    }

    const currentUser = getUser();

    lfgGrid.innerHTML = posts
      .map((p) => {
        const canEdit =
          currentUser && (currentUser.id === p.author || currentUser.is_staff);
        const typeBadge =
          p.post_type === "need_players"
            ? `<span class="badge badge-cyan">O'yinchi kerak</span>`
            : `<span class="badge badge-purple">Jamoa qidiryapman</span>`;
        const statusBadge = p.is_active
          ? `<span class="badge badge-green">Faol</span>`
          : `<span class="badge badge-muted">Yopilgan</span>`;
        const tgMarkup = p.author_telegram
          ? `<a class="author-tg" href="https://t.me/${encodeURIComponent(p.author_telegram.replace(/^@/, ""))}" target="_blank">@${esc(p.author_telegram.replace(/^@/, ""))}</a>`
          : `<span style="color:var(--text-dim);font-size:0.8rem;">Telegram ko'rsatilmagan</span>`;

        return `
          <article class="card lfg-card ${p.is_active ? "" : "inactive"}">
            <div>
              <div class="lfg-top">
                <span class="badge badge-amber">${esc(p.game_name)}</span>
                <div style="display:flex;gap:6px;">
                  ${typeBadge}
                  ${statusBadge}
                </div>
              </div>
              <h3 class="lfg-title">${esc(p.title)}</h3>
              <div class="lfg-specs">
                <div class="spec-item">
                  <span class="spec-label">Rank</span>
                  <span class="spec-val">${esc(p.rank_requirement || "Farqi yo'q")}</span>
                </div>
                <div class="spec-item">
                  <span class="spec-label">Vaqt</span>
                  <span class="spec-val">${esc(p.play_time)}</span>
                </div>
                <div class="spec-item">
                  <span class="spec-label">Kerakli o'rin</span>
                  <span class="spec-val">${p.slots_needed} ta</span>
                </div>
                <div class="spec-item">
                  <span class="spec-label">Mikrofon</span>
                  <span class="spec-val">${p.has_mic ? "🎙️ Bor / Shart" : "Shart emas"}</span>
                </div>
              </div>
            </div>

            <div class="lfg-footer">
              <div class="author-info">
                <strong>👤 ${esc(p.author_nickname)} ${
                  p.author_site_rank
                    ? `<span class="badge badge-amber" style="margin-left:4px;">${esc(p.author_site_rank)}</span>`
                    : ""
                }</strong>
                ${tgMarkup}
                <span style="color:var(--text-dim);font-size:0.76rem;">${esc(formatDate(p.created_at))}</span>
              </div>
              ${
                canEdit
                  ? `<div class="card-actions">
                      <button type="button" class="btn btn-secondary btn-sm" data-edit-lfg="${p.id}">Tahrirlash</button>
                      <button type="button" class="btn btn-danger btn-sm" data-del-lfg="${p.id}">O'chirish</button>
                    </div>`
                  : ""
              }
            </div>
          </article>`;
      })
      .join("");

    lfgGrid.querySelectorAll("[data-edit-lfg]").forEach((btn) => {
      btn.addEventListener("click", () => openEditModal(Number(btn.dataset.editLfg)));
    });

    lfgGrid.querySelectorAll("[data-del-lfg]").forEach((btn) => {
      btn.addEventListener("click", () => deletePost(Number(btn.dataset.delLfg)));
    });
  }

  function openCreateModal() {
    if (!getToken()) {
      showToast("E'lon berish uchun avval tizimga kiring.", "error");
      window.location.href = "/auth/";
      return;
    }
    document.getElementById("lfgModalTitle").textContent = "Yangi LFG e'loni";
    document.getElementById("lfgEditId").value = "";
    document.getElementById("lfgForm").reset();
    document.getElementById("lfgHasMic").checked = true;
    document.getElementById("lfgActiveWrap").style.display = "none";
    openModal("lfgModal");
  }

  function openEditModal(id) {
    const post = postsCache.find((p) => p.id === id);
    if (!post) return;
    document.getElementById("lfgModalTitle").textContent = "E'lonni tahrirlash";
    document.getElementById("lfgEditId").value = String(post.id);
    document.getElementById("lfgGame").value = String(post.game);
    document.getElementById("lfgType").value = post.post_type;
    document.getElementById("lfgTitle").value = post.title;
    document.getElementById("lfgRank").value = post.rank_requirement || "";
    document.getElementById("lfgSlots").value = post.slots_needed;
    document.getElementById("lfgPlayTime").value = post.play_time;
    document.getElementById("lfgHasMic").checked = Boolean(post.has_mic);
    document.getElementById("lfgActiveWrap").style.display = "inline-flex";
    document.getElementById("lfgIsActive").checked = Boolean(post.is_active);
    openModal("lfgModal");
  }

  async function deletePost(id) {
    try {
      await request(`/api/lfg/${id}/`, { method: "DELETE" });
      showToast("E'lon o'chirildi.", "success");
      await loadPosts();
    } catch (err) {
      showToast(err.message, "error");
    }
  }

  document.getElementById("newLfgBtn").addEventListener("click", openCreateModal);

  document.getElementById("lfgForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const editId = document.getElementById("lfgEditId").value;
    const payload = {
      game: Number(document.getElementById("lfgGame").value),
      post_type: document.getElementById("lfgType").value,
      title: document.getElementById("lfgTitle").value.trim(),
      rank_requirement: document.getElementById("lfgRank").value.trim(),
      slots_needed: Number(document.getElementById("lfgSlots").value),
      play_time: document.getElementById("lfgPlayTime").value.trim(),
      has_mic: document.getElementById("lfgHasMic").checked,
    };
    if (editId) {
      payload.is_active = document.getElementById("lfgIsActive").checked;
    }

    try {
      if (editId) {
        await request(`/api/lfg/${editId}/`, { method: "PATCH", body: payload });
        showToast("E'lon yangilandi!", "success");
      } else {
        await request("/api/lfg/", { method: "POST", body: payload });
        showToast("Yangi e'lon joylandi!", "success");
      }
      closeModal("lfgModal");
      await loadPosts(true);
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  [filterGame, filterType, filterMic, filterActive].forEach((el) => {
    el.addEventListener("change", () => loadPosts(true));
  });

  filterRank.addEventListener("input", () => {
    clearTimeout(debounceTimer);
    debounceTimer = setTimeout(() => loadPosts(true), 280);
  });

  document.getElementById("resetFiltersBtn").addEventListener("click", () => {
    filterGame.value = "";
    filterType.value = "";
    filterMic.value = "";
    filterRank.value = "";
    filterActive.value = "true";
    loadPosts(true);
  });

  setInterval(() => {
    if (!document.hidden) loadPosts(false);
  }, 5000);

  window.addEventListener("auth:changed", () => renderPosts(postsCache));
  await init();
});
