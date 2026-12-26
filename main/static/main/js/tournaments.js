document.addEventListener("DOMContentLoaded", async () => {
  const {
    request,
    getToken,
    getUser,
    syncCurrentUser,
    showToast,
    openModal,
    closeModal,
    esc,
    formatDate,
    formatTokens,
    renderSiteRankBadge,
  } = window.SquadAPI;

  const listView = document.getElementById("tournamentListView");
  const detailView = document.getElementById("tournamentDetailView");
  const tournamentsGrid = document.getElementById("tournamentsGrid");
  const newTourBtn = document.getElementById("newTournamentBtn");
  const viewPassesBtn = document.getElementById("viewPassesBtn");
  const adminGrantTokenBtn = document.getElementById("adminGrantTokenBtn");

  let currentTournament = null;
  let gamesCache = [];
  let plansMetaCache = null;
  let listSnapshot = "";
  let detailSnapshot = "";

  const statusMeta = {
    draft: { label: "Qoralama", cls: "badge-muted" },
    registration: { label: "Ro'yxatdan o'tish", cls: "badge-green" },
    ongoing: { label: "Jonli / Davom etmoqda", cls: "badge-amber" },
    finished: { label: "Yakunlangan", cls: "badge-purple" },
  };

  document.querySelectorAll("[data-close-modal]").forEach((btn) => {
    btn.addEventListener("click", () => closeModal(btn.dataset.closeModal));
  });

  function updateAdminVisibility() {
    const user = getUser();
    newTourBtn.style.display = "inline-flex";
    adminGrantTokenBtn.style.display = user?.is_superuser ? "inline-flex" : "none";
  }

  async function init() {
    updateAdminVisibility();
    try {
      gamesCache = await request("/api/games/");
      document.getElementById("tourGame").innerHTML = gamesCache
        .map((g) => `<option value="${g.id}">${esc(g.name)}</option>`)
        .join("");

      const params = new URLSearchParams(window.location.search);
      const id = params.get("id");
      if (id) {
        await openTournamentDetail(Number(id), true);
      } else {
        await loadTournaments(true);
      }
    } catch (err) {
      showToast(err.message, "error");
    }
  }

  async function loadTournaments(force = true) {
    listView.style.display = "block";
    detailView.style.display = "none";
    currentTournament = null;
    detailSnapshot = "";

    try {
      const list = await request("/api/tournaments/");
      const snap = JSON.stringify(list);
      if (!force && snap === listSnapshot) return;
      listSnapshot = snap;

      if (!list.length) {
        tournamentsGrid.innerHTML = `
          <div class="empty-state" style="grid-column:1/-1;">
            <h3>Hozircha turnirlar yo'q</h3>
            <p>Birinchi bo'lib turnir yarating — o'zingizga mos tarifni tanlab darhol boshlashingiz mumkin!</p>
          </div>`;
        return;
      }

      tournamentsGrid.innerHTML = list
        .map((t) => {
          const st = statusMeta[t.status] || { label: t.status, cls: "badge-muted" };
          return `
            <article class="card tournament-card" data-open-tour="${t.id}">
              <div>
                <div class="tour-top">
                  <span class="badge badge-cyan">${esc(t.game_name)}</span>
                  <span class="badge ${st.cls}">${esc(st.label)}</span>
                </div>
                <h3 class="tour-title">${esc(t.title)}</h3>
                <div class="tour-meta">
                  <span>🪙 Sovrin: <strong>${esc(formatTokens(t.prize_tokens ?? 1000000))} Token</strong>${t.prize_info ? ` (${esc(t.prize_info)})` : ""}</span>
                  <span>👥 Jamoalar: ${(t.registrations || []).length} / ${t.max_teams}</span>
                  <span>📅 ${esc(formatDate(t.starts_at))}</span>
                </div>
              </div>
              <div style="display:flex;justify-content:flex-end;">
                <span class="btn btn-secondary btn-sm">Batafsil & Bracket →</span>
              </div>
            </article>`;
        })
        .join("");

      tournamentsGrid.querySelectorAll("[data-open-tour]").forEach((card) => {
        card.addEventListener("click", () => {
          const id = Number(card.dataset.openTour);
          const url = new URL(window.location.href);
          url.searchParams.set("id", String(id));
          window.history.pushState({}, "", url);
          openTournamentDetail(id, true);
        });
      });
    } catch (err) {
      if (force) showToast(err.message, "error");
    }
  }

  async function openTournamentDetail(id, force = true) {
    listView.style.display = "none";
    detailView.style.display = "block";
    listSnapshot = "";

    try {
      const [tour, teams] = await Promise.all([
        request(`/api/tournaments/${id}/`),
        request("/api/teams/"),
      ]);
      const snap = JSON.stringify([tour, teams]);
      if (!force && snap === detailSnapshot) return;
      detailSnapshot = snap;
      currentTournament = tour;
      renderTournamentDetail(tour, teams);
    } catch (err) {
      if (force) showToast(err.message, "error");
    }
  }

  function renderTournamentDetail(tour, allTeams) {
    const user = getUser();
    const canManage = Boolean(user && (user.is_staff || user.is_superuser || tour.created_by === user.id));
    const st = statusMeta[tour.status] || { label: tour.status, cls: "badge-muted" };

    document.getElementById("tournamentHero").innerHTML = `
      <div class="tour-hero-grid">
        <div>
          <div style="display:flex;gap:8px;flex-wrap:wrap;">
            <span class="badge badge-cyan">${esc(tour.game_name)}</span>
            <span class="badge ${st.cls}">${esc(st.label)}</span>
          </div>
          <h2 class="tour-hero-title">${esc(tour.title)}</h2>
          <div style="display:flex;flex-wrap:wrap;gap:16px;color:var(--text-muted);font-size:0.94rem;">
            <span>🪙 Sovrin: <strong>${esc(formatTokens(tour.prize_tokens ?? 1000000))} Token</strong>${tour.prize_info ? ` (${esc(tour.prize_info)})` : ""}</span>
            <span>👥 Max jamoa: <strong>${tour.max_teams}</strong></span>
            <span>📅 Boshlanishi: <strong>${esc(formatDate(tour.starts_at))}</strong></span>
            ${tour.created_by_username ? `<span>🛡️ Tashkilotchi: <strong>${esc(tour.created_by_username)}</strong></span>` : ""}
          </div>
        </div>
        ${
          canManage && tour.status === "draft"
            ? `<button type="button" class="btn btn-success btn-sm" id="openRegPhaseBtn">Ro'yxatdan o'tishni ochish</button>`
            : ""
        }
      </div>
      ${tour.rules ? `<div class="tour-rules">${esc(tour.rules)}</div>` : ""}
    `;

    const openRegBtn = document.getElementById("openRegPhaseBtn");
    if (openRegBtn) {
      openRegBtn.addEventListener("click", async () => {
        try {
          await request(`/api/tournaments/${tour.id}/`, {
            method: "PATCH",
            body: { status: "registration" },
          });
          showToast("Ro'yxatdan o'tish ochildi!", "success");
          await openTournamentDetail(tour.id, true);
        } catch (err) {
          showToast(err.message, "error");
        }
      });
    }

    renderCaptainRegisterBox(tour, allTeams, user);
    renderRegistrations(tour, canManage);
    renderBracket(tour, allTeams, canManage);
  }

  function renderCaptainRegisterBox(tour, allTeams, user) {
    const box = document.getElementById("captainRegisterBox");
    if (!user) {
      box.innerHTML = `<p style="color:var(--text-muted);margin:0;">Ariza berish uchun <a href="/auth/" style="color:var(--neon-cyan);text-decoration:underline;">tizimga kiring</a>.</p>`;
      return;
    }
    if (tour.status !== "registration") {
      box.innerHTML = `<p style="color:var(--text-muted);margin:0;">Hozirda ushbu turnirga ro'yxatdan o'tish yopiq.</p>`;
      return;
    }

    const myEligibleTeams = allTeams.filter(
      (t) => t.game === tour.game && (t.captain === user.id || user.is_staff)
    );
    if (!myEligibleTeams.length) {
      box.innerHTML = `
        <p style="color:var(--text-muted);margin:0 0 10px;">
          Sizda <strong>${esc(tour.game_name)}</strong> o'yini bo'yicha jamoa yo'q.
        </p>
        <a href="/teams/" class="btn btn-secondary btn-sm">Jamoa yaratish →</a>`;
      return;
    }

    box.innerHTML = `
      <form id="tourRegForm" class="form-grid">
        <div class="form-group">
          <label for="regTeamSelect">Jamoangizni tanlang</label>
          <select id="regTeamSelect" class="select">
            ${myEligibleTeams.map((t) => `<option value="${t.id}">${esc(t.name)}</option>`).join("")}
          </select>
        </div>
        <button type="submit" class="btn btn-primary btn-sm">Turnirga ariza berish</button>
      </form>`;

    document.getElementById("tourRegForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      try {
        await request(`/api/tournaments/${tour.id}/register/`, {
          method: "POST",
          body: { team_id: Number(document.getElementById("regTeamSelect").value) },
        });
        showToast("Ariza yuborildi (tasdiqlash kutilmoqda)!", "success");
        await openTournamentDetail(tour.id, true);
      } catch (err) {
        showToast(err.message, "error");
      }
    });
  }

  function renderRegistrations(tour, canManage) {
    const regs = tour.registrations || [];
    document.getElementById("regCount").textContent = regs.length;

    const genBtn = document.getElementById("generateBracketBtn");
    const hasMatches = (tour.matches || []).length > 0;
    genBtn.style.display = canManage && !hasMatches ? "inline-flex" : "none";
    genBtn.onclick = () => startTournamentNow(tour.id);

    const list = document.getElementById("registrationsList");
    if (!regs.length) {
      list.innerHTML = `<div style="color:var(--text-muted);font-size:0.9rem;">Hali jamoalar ariza bermagan.</div>`;
      return;
    }

    const regBadge = {
      pending: { label: "Kutilmoqda", cls: "badge-amber" },
      approved: { label: "Tasdiqlangan", cls: "badge-green" },
      rejected: { label: "Rad etilgan", cls: "badge-red" },
    };

    list.innerHTML = regs
      .map((r) => {
        const rb = regBadge[r.status] || { label: r.status, cls: "badge-muted" };
        return `
          <div class="reg-row">
            <div>
              <strong>${esc(r.team_name)}</strong>
              <span class="badge ${rb.cls}" style="margin-left:8px;">${esc(rb.label)}</span>
            </div>
            ${
              canManage && !hasMatches
                ? `<div class="reg-actions">
                    <button type="button" class="btn btn-success btn-sm" data-app-reg="${r.id}" data-status="approved">Tasdiqlash</button>
                    <button type="button" class="btn btn-danger btn-sm" data-app-reg="${r.id}" data-status="rejected">Rad etish</button>
                  </div>`
                : ""
            }
          </div>`;
      })
      .join("");

    list.querySelectorAll("[data-app-reg]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        try {
          await request(`/api/tournaments/${tour.id}/approve-registration/`, {
            method: "POST",
            body: {
              registration_id: Number(btn.dataset.appReg),
              status: btn.dataset.status,
            },
          });
          showToast("Ariza holati yangilandi.", "success");
          await openTournamentDetail(tour.id, true);
        } catch (err) {
          showToast(err.message, "error");
        }
      });
    });
  }

  async function startTournamentNow(tourId) {
    try {
      const started = await request(`/api/tournaments/${tourId}/start/`, {
        method: "POST",
        body: { auto_approve: true },
      });
      showToast(
        `Turnir boshlandi! Chat uchun kod: ${started.start_code}`,
        "success"
      );
      await openTournamentDetail(tourId, true);
    } catch (err) {
      showToast(err.message, "error");
    }
  }

  function renderBracket(tour, allTeams, canManage) {
    const matches = tour.matches || [];
    const board = document.getElementById("bracketBoard");
    const badge = document.getElementById("bracketMetaBadge");
    const codeBanner = document.getElementById("startCodeBanner");
    const user = getUser();
    const teamCaptainMap = new Map(allTeams.map((t) => [t.id, t.captain]));

    if (tour.start_code) {
      codeBanner.style.display = "flex";
      codeBanner.innerHTML = `
        <div>
          <div style="font-size:0.84rem;color:var(--text-muted);margin-bottom:4px;">
            🔑 O'yinchilar chatga yozib screenshot olishi kerak bo'lgan Turnir Kodi:
          </div>
          <span class="start-code-value" id="copyableStartCode">${esc(tour.start_code)}</span>
          <div style="font-size:0.8rem;color:var(--text-muted);margin-top:6px;">
            🏆 Finalda shu kodli screenshotni tasdiqlagan g'olib jamoaning <strong>BARCHA a'zolariga</strong> <strong>${esc(formatTokens(tour.prize_tokens ?? 1000000))} Token</strong> beriladi!
          </div>
        </div>
        <button type="button" class="btn btn-secondary btn-sm" id="copyStartCodeBtn">📋 Kodni nusxalash</button>
      `;
      document.getElementById("copyStartCodeBtn").addEventListener("click", async () => {
        try {
          await navigator.clipboard.writeText(tour.start_code);
          showToast(`Kod nusxalandi: ${tour.start_code}`, "success");
        } catch {
          showToast(`Kod: ${tour.start_code}`, "info");
        }
      });
    } else {
      codeBanner.style.display = "none";
    }

    if (!matches.length) {
      badge.textContent = "Setka yaratilmagan";
      const regCount = (tour.registrations || []).length;
      board.innerHTML = `
        <div class="empty-state" style="width:100%;">
          <h3>Turnir hali boshlanmagan</h3>
          <p>
            ${
              canManage
                ? `Hozirda <strong>${regCount}</strong> ta ariza bor. Kamida 2 ta jamoa yozilgach pastdagi tugmani bosing — kod beriladi va setka boshlanadi!`
                : "Superadmin yoki tashkilotchi turnirni boshlagach bu yerda kod va bracket daraxti chiqadi."
            }
          </p>
          ${
            canManage
              ? `<button type="button" class="btn btn-primary" id="startBracketCenterBtn" style="margin-top:14px;">
                  🚀 Turnirni Boshlash va Kod Berish
                </button>`
              : ""
          }
        </div>`;
      const centerBtn = document.getElementById("startBracketCenterBtn");
      if (centerBtn) {
        centerBtn.addEventListener("click", () => startTournamentNow(tour.id));
      }
      return;
    }

    const roundsMap = new Map();
    for (const m of matches) {
      if (!roundsMap.has(m.round_number)) roundsMap.set(m.round_number, []);
      roundsMap.get(m.round_number).push(m);
    }

    const roundNums = Array.from(roundsMap.keys()).sort((a, b) => a - b);
    const totalRounds = roundNums[roundNums.length - 1];
    badge.textContent = `${totalRounds} raund • ${matches.length} match`;

    function getRoundLabel(rnd) {
      if (rnd === totalRounds) return "🏆 Final";
      if (rnd === totalRounds - 1 && totalRounds >= 2) return "Yarim Final";
      if (rnd === totalRounds - 2 && totalRounds >= 3) return "Chorak Final";
      return `Raund ${rnd}`;
    }

    board.innerHTML = roundNums
      .map((rnd) => {
        const roundMatches = roundsMap.get(rnd).sort((a, b) => a.bracket_slot - b.bracket_slot);
        const cardsHtml = roundMatches
          .map((m) => {
            const aWin = m.winner && m.winner === m.team_a;
            const bWin = m.winner && m.winner === m.team_b;
            const isFinished = m.status === "finished";
            const isBye = isFinished && (!m.team_a || !m.team_b);
            const bothTeams = Boolean(m.team_a && m.team_b);
            const isParticipantCap =
              user &&
              bothTeams &&
              (teamCaptainMap.get(m.team_a) === user.id ||
                teamCaptainMap.get(m.team_b) === user.id ||
                user.is_staff);
            const canSubmitResult = canManage && !isFinished && bothTeams;
            const proofsCount = (m.proofs || []).length;

            return `
              <div class="match-card ${isFinished ? "finished" : ""}">
                <div class="match-head">
                  <span>Match #${m.bracket_slot}</span>
                  <span>${isBye ? "BYE" : isFinished ? "Yakunlangan" : "Kutilmoqda"}</span>
                </div>
                ${
                  !isBye
                    ? `<div class="match-code-row">
                        <span>🔑 Kod: <strong>${esc(m.match_code || "—")}</strong></span>
                        ${m.is_disputed ? `<span class="badge badge-red">⚠️ E'tiroz</span>` : ""}
                      </div>`
                    : ""
                }
                <div class="match-team ${aWin ? "winner" : ""} ${!m.team_a ? "tbd" : ""}">
                  <span>${esc(m.team_a_name || "TBD")}</span>
                  <span class="match-score">${m.team_a ? m.score_a : "—"}</span>
                </div>
                <div class="match-team ${bWin ? "winner" : ""} ${!m.team_b ? "tbd" : ""}">
                  <span>${esc(m.team_b_name || (isBye ? "BYE" : "TBD"))}</span>
                  <span class="match-score">${m.team_b ? m.score_b : "—"}</span>
                </div>
                ${
                  bothTeams
                    ? `<div class="match-proofs-bar">
                        <span>📸 Dalillar: <strong>${proofsCount}</strong></span>
                        ${m.dispute_reason ? `<span title="${esc(m.dispute_reason)}">⚠️ ${esc(m.dispute_reason.slice(0, 24))}</span>` : ""}
                      </div>`
                    : ""
                }
                ${
                  (!isFinished && isParticipantCap) || canSubmitResult
                    ? `<div class="match-footer">
                        ${
                          !isFinished && isParticipantCap
                            ? `<button type="button" class="btn btn-secondary btn-sm" data-proof-match="${m.id}">📸 Dalil</button>
                               <button type="button" class="btn btn-danger btn-sm" data-dispute-match="${m.id}">⚠️ E'tiroz</button>`
                            : ""
                        }
                        ${
                          canSubmitResult
                            ? `<button type="button" class="btn btn-primary btn-sm" data-result-match="${m.id}">Natija</button>`
                            : ""
                        }
                      </div>`
                    : ""
                }
              </div>`;
          })
          .join("");

        return `
          <div class="bracket-round">
            <div class="round-header">${esc(getRoundLabel(rnd))}</div>
            <div class="round-matches">${cardsHtml}</div>
          </div>`;
      })
      .join("");

    board.querySelectorAll("[data-proof-match]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const matchId = Number(btn.dataset.proofMatch);
        const match = matches.find((m) => m.id === matchId);
        if (!match) return;
        document.getElementById("proofMatchId").value = String(match.id);
        document.getElementById("proofMatchCodeBadge").textContent = tour.start_code
          ? `${tour.start_code} / ${match.match_code}`
          : match.match_code || "SQGG";
        document.getElementById("matchProofForm").reset();

        const teamSelect = document.getElementById("proofTeamSelect");
        const options = [];
        if (match.team_a && (teamCaptainMap.get(match.team_a) === user.id || user.is_staff)) {
          options.push(`<option value="${match.team_a}">${esc(match.team_a_name)}</option>`);
        }
        if (match.team_b && (teamCaptainMap.get(match.team_b) === user.id || user.is_staff)) {
          options.push(`<option value="${match.team_b}">${esc(match.team_b_name)}</option>`);
        }
        teamSelect.innerHTML = options.join("");
        openModal("matchProofModal");
      });
    });

    board.querySelectorAll("[data-dispute-match]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const matchId = Number(btn.dataset.disputeMatch);
        try {
          await request(`/api/matches/${matchId}/dispute/`, {
            method: "POST",
            body: { reason: "Screenshot / natija bo'yicha e'tiroz bildirildi" },
          });
          showToast("E'tiroz yuborildi — tashkilotchi tekshiradi.", "info");
          await openTournamentDetail(tour.id, true);
        } catch (err) {
          showToast(err.message, "error");
        }
      });
    });

    board.querySelectorAll("[data-result-match]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const matchId = Number(btn.dataset.resultMatch);
        const match = matches.find((m) => m.id === matchId);
        if (!match) return;

        const proofsBox = document.getElementById("resProofsPreview");
        const proofs = match.proofs || [];
        if (!proofs.length) {
          proofsBox.innerHTML = `<div style="color:var(--text-muted);font-size:0.86rem;">🔑 Match kodi: <strong>${esc(match.match_code)}</strong> — Hali screenshot dalil yuklanmagan.</div>`;
        } else {
          proofsBox.innerHTML = proofs
            .map(
              (p) => `
              <div class="proof-item">
                <div>
                  <strong>${esc(p.team_name)}</strong> (${esc(p.submitted_by_username)})
                  <div style="color:var(--text-muted);font-size:0.8rem;">${esc(p.note || "Izohsiz")}</div>
                </div>
                ${
                  p.screenshot
                    ? `<a href="${esc(p.screenshot)}" target="_blank" rel="noopener noreferrer">
                        <img src="${esc(p.screenshot)}" alt="Screenshot" class="proof-thumb" />
                      </a>`
                    : ""
                }
              </div>`
            )
            .join("");
        }

        const finalNote = document.getElementById("resFinalPrizeNote");
        if (!match.next_match && (tour.prize_tokens ?? 0) > 0) {
          finalNote.style.display = "block";
          finalNote.textContent = `🏆 Final g'olibi jamoasining BARCHA a'zolariga har biriga 🪙 ${formatTokens(tour.prize_tokens)} Token beriladi!`;
        } else {
          finalNote.style.display = "none";
        }

        document.getElementById("resMatchId").value = String(match.id);
        document.getElementById("resTeamALabel").textContent = `${match.team_a_name} (Hisob)`;
        document.getElementById("resTeamBLabel").textContent = `${match.team_b_name} (Hisob)`;
        document.getElementById("resScoreA").value = "0";
        document.getElementById("resScoreB").value = "0";
        document.getElementById("resWinner").innerHTML = `
          <option value="${match.team_a}">${esc(match.team_a_name)}</option>
          <option value="${match.team_b}">${esc(match.team_b_name)}</option>
        `;
        openModal("matchResultModal");
      });
    });
  }

  async function openOrganizerPassModal(afterUnlockCreate = false) {
    const user = await syncCurrentUser();
    const balance = user?.profile?.token_balance || 0;
    document.getElementById("passBalanceValue").textContent = `🪙 ${formatTokens(balance)} Token`;
    document.getElementById("passCurrentRankBadge").innerHTML = renderSiteRankBadge(
      user?.profile?.site_rank,
      user?.profile?.site_rank_label
    );

    try {
      plansMetaCache = await request("/api/tournaments/plans/");
    } catch (err) {
      showToast(err.message, "error");
      return;
    }

    const plans = plansMetaCache.plans || [];
    const isFree = Boolean(plansMetaCache.is_free_for_user);
    const grid = document.getElementById("plansGrid");

    grid.innerHTML = plans
      .map((plan) => {
        const isLifetime = plan.id === "lifetime";
        const durText = plan.days ? `${plan.days} kun amal qiladi` : "Cheksiz (Butun umrga)";
        const priceHtml = isFree
          ? `<div class="plan-price" style="color:var(--neon-green);">BEPUL (Superadmin)</div>`
          : `<div class="plan-price">🪙 ${esc(formatTokens(plan.price))} Token</div>`;

        return `
          <div class="plan-card ${isLifetime ? "legendary" : ""}">
            <div>
              <span class="badge ${isLifetime ? "badge-amber" : "badge-cyan"}">
                Unvon: ${esc(plan.rank_label)}
              </span>
              <h4 class="plan-title" style="margin-top:10px;">${esc(plan.label)}</h4>
              <div class="plan-duration">${esc(durText)}</div>
            </div>
            <div>
              ${priceHtml}
              <button
                type="button"
                class="btn ${isLifetime ? "btn-primary" : "btn-secondary"} btn-sm"
                style="width:100%;margin-top:10px;"
                data-buy-plan="${esc(plan.id)}"
              >
                ${isFree ? "Bepul faollashtirish" : "Token bilan olish"}
              </button>
            </div>
          </div>`;
      })
      .join("");

    grid.querySelectorAll("[data-buy-plan]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        if (!getToken()) {
          showToast("Ruxsatnoma olish uchun tizimga kiring.", "error");
          window.location.href = "/auth/";
          return;
        }
        try {
          const updatedProfile = await request("/api/tournaments/buy-pass/", {
            method: "POST",
            body: { plan: btn.dataset.buyPlan },
          });
          await syncCurrentUser();
          closeModal("organizerPassModal");
          showToast(
            `Ruxsatnoma faollashtirildi! Yangi unvoningiz: ${updatedProfile.site_rank_label || "Faol"}`,
            "success"
          );
          if (afterUnlockCreate) {
            document.getElementById("createTournamentForm").reset();
            document.getElementById("tourPrizeTokens").value = "1000000";
            openModal("createTournamentModal");
          }
        } catch (err) {
          showToast(err.message, "error");
        }
      });
    });

    openModal("organizerPassModal");
  }

  document.getElementById("backToListBtn").addEventListener("click", () => {
    const url = new URL(window.location.href);
    url.searchParams.delete("id");
    window.history.pushState({}, "", url);
    loadTournaments(true);
  });

  viewPassesBtn.addEventListener("click", () => openOrganizerPassModal(false));

  newTourBtn.addEventListener("click", async () => {
    if (!getToken()) {
      showToast("Turnir yaratish uchun avval tizimga kiring.", "error");
      window.location.href = "/auth/";
      return;
    }
    const user = (await syncCurrentUser()) || getUser();
    if (user?.is_superuser || user?.profile?.has_active_organizer_pass) {
      document.getElementById("createTournamentForm").reset();
      document.getElementById("tourPrizeTokens").value = "1000000";
      openModal("createTournamentModal");
    } else {
      await openOrganizerPassModal(true);
    }
  });

  adminGrantTokenBtn.addEventListener("click", () => {
    document.getElementById("grantTokenForm").reset();
    document.getElementById("grantAmount").value = "25000";
    openModal("grantTokenModal");
  });

  document.getElementById("grantTokenForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    try {
      const res = await request("/api/tokens/grant/", {
        method: "POST",
        body: {
          username: document.getElementById("grantUsername").value.trim(),
          amount: Number(document.getElementById("grantAmount").value),
          note: document.getElementById("grantNote").value.trim(),
        },
      });
      await syncCurrentUser();
      closeModal("grantTokenModal");
      showToast(
        `${res.username} hisobiga token o'tkazildi! Yangi balans: ${formatTokens(res.token_balance)} Token`,
        "success"
      );
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  document.getElementById("createTournamentForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const startsLocal = document.getElementById("tourStartsAt").value;
    const startsIso = startsLocal ? new Date(startsLocal).toISOString() : new Date().toISOString();
    try {
      const created = await request("/api/tournaments/", {
        method: "POST",
        body: {
          title: document.getElementById("tourTitle").value.trim(),
          game: Number(document.getElementById("tourGame").value),
          max_teams: Number(document.getElementById("tourMaxTeams").value),
          starts_at: startsIso,
          status: document.getElementById("tourStatus").value,
          prize_tokens: Number(document.getElementById("tourPrizeTokens").value || 0),
          prize_info: document.getElementById("tourPrize").value.trim(),
          rules: document.getElementById("tourRules").value.trim(),
        },
      });
      closeModal("createTournamentModal");
      showToast("Turnir yaratildi!", "success");
      await openTournamentDetail(created.id, true);
    } catch (err) {
      if (err.data?.code === "pass_required") {
        closeModal("createTournamentModal");
        await openOrganizerPassModal(true);
      } else {
        showToast(err.message, "error");
      }
    }
  });

  document.getElementById("matchProofForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const matchId = document.getElementById("proofMatchId").value;
    const fileInput = document.getElementById("proofScreenshot");
    if (!fileInput.files || !fileInput.files[0]) {
      showToast("Screenshot faylini tanlang.", "error");
      return;
    }
    const formData = new FormData();
    formData.append("team_id", document.getElementById("proofTeamSelect").value);
    formData.append("screenshot", fileInput.files[0]);
    formData.append("note", document.getElementById("proofNote").value.trim());

    try {
      await request(`/api/matches/${matchId}/submit-proof/`, {
        method: "POST",
        body: formData,
      });
      closeModal("matchProofModal");
      showToast("Dalil (screenshot) muvaffaqiyatli yuklandi!", "success");
      if (currentTournament) await openTournamentDetail(currentTournament.id, true);
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  document.getElementById("matchResultForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const matchId = document.getElementById("resMatchId").value;
    try {
      await request(`/api/matches/${matchId}/result/`, {
        method: "POST",
        body: {
          score_a: Number(document.getElementById("resScoreA").value),
          score_b: Number(document.getElementById("resScoreB").value),
          winner_id: Number(document.getElementById("resWinner").value),
        },
      });
      closeModal("matchResultModal");
      await syncCurrentUser();
      showToast("Match natijasi kiritildi va g'olib keyingi bosqichga o'tdi!", "success");
      if (currentTournament) {
        await openTournamentDetail(currentTournament.id, true);
      }
    } catch (err) {
      showToast(err.message, "error");
    }
  });

  setInterval(() => {
    if (document.hidden) return;
    if (currentTournament) {
      openTournamentDetail(currentTournament.id, false);
    } else {
      loadTournaments(false);
    }
  }, 4000);

  window.addEventListener("auth:changed", () => {
    updateAdminVisibility();
    if (currentTournament) {
      openTournamentDetail(currentTournament.id, true);
    } else {
      loadTournaments(true);
    }
  });

  await init();
});
