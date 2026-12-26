document.addEventListener("DOMContentLoaded", async () => {
  const { request, esc, getUser, formatDate, formatTokens } = window.SquadAPI;

  const user = getUser();
  const heroAuthBtn = document.getElementById("heroAuthBtn");
  if (heroAuthBtn && user) {
    heroAuthBtn.href = "/profile/";
    heroAuthBtn.textContent = "Mening profilim →";
  }

  let homeSnapshot = "";

  async function refreshHome(initial = false) {
    try {
      const [games, lfgPosts, teams, tournaments] = await Promise.all([
        request("/api/games/"),
        request("/api/lfg/?is_active=true"),
        request("/api/teams/"),
        request("/api/tournaments/"),
      ]);

      const snap = JSON.stringify([games, lfgPosts, teams, tournaments]);
      if (!initial && snap === homeSnapshot) return;
      homeSnapshot = snap;

      document.getElementById("statGames").textContent = games.length;
      document.getElementById("statLfg").textContent = lfgPosts.length;
      document.getElementById("statTeams").textContent = teams.length;
      document.getElementById("statTournaments").textContent = tournaments.length;

      renderGames(games);
      renderRecentLfg(lfgPosts.slice(0, 4));
      renderRecentTournaments(tournaments.slice(0, 4));
    } catch (err) {
      if (initial) window.SquadAPI.showToast(err.message, "error");
    }
  }

  await refreshHome(true);
  setInterval(() => {
    if (!document.hidden) refreshHome(false);
  }, 6000);

  function renderGames(games) {
    const strip = document.getElementById("gamesStrip");
    if (!games.length) {
      strip.innerHTML = `<div class="empty-state">O'yinlar topilmadi.</div>`;
      return;
    }
    strip.innerHTML = games
      .map(
        (g) => `
        <a href="/lfg/?game=${encodeURIComponent(g.slug)}" class="card game-chip-card">
          <div>
            <strong>${esc(g.name)}</strong>
            <div style="font-size:0.82rem;color:var(--text-muted);">${esc(g.slug)}</div>
          </div>
          <span class="badge badge-cyan">${g.team_size}v${g.team_size}</span>
        </a>`
      )
      .join("");
  }

  function renderRecentLfg(posts) {
    const container = document.getElementById("recentLfgList");
    if (!posts.length) {
      container.innerHTML = `<div class="empty-state"><h3>Hozircha faol e'lon yo'q</h3><p>Birinchi bo'lib Squad Finder'da e'lon bering!</p></div>`;
      return;
    }
    container.innerHTML = posts
      .map((p) => {
        const typeBadge =
          p.post_type === "need_players"
            ? `<span class="badge badge-cyan">O'yinchi kerak</span>`
            : `<span class="badge badge-purple">Jamoa qidiryapman</span>`;
        return `
          <a href="/lfg/" class="card preview-item">
            <div class="preview-top">
              <h3 class="preview-title">${esc(p.title)}</h3>
              ${typeBadge}
            </div>
            <div class="preview-meta">
              <span>🎮 ${esc(p.game_name)}</span>
              <span>👤 ${esc(p.author_nickname)}</span>
              <span>🕒 ${esc(p.play_time)}</span>
              ${p.has_mic ? `<span>🎙️ Mic bor</span>` : ""}
            </div>
          </a>`;
      })
      .join("");
  }

  function renderRecentTournaments(list) {
    const container = document.getElementById("recentTournamentsList");
    if (!list.length) {
      container.innerHTML = `<div class="empty-state"><h3>Turnirlar hali yo'q</h3><p>Birinchi turnir yaratilgach bu yerda ko'rinadi.</p></div>`;
      return;
    }
    const statusMap = {
      draft: { label: "Qoralama", cls: "badge-muted" },
      registration: { label: "Ro'yxatdan o'tish", cls: "badge-green" },
      ongoing: { label: "Jonli / Davom etmoqda", cls: "badge-amber" },
      finished: { label: "Yakunlangan", cls: "badge-purple" },
    };
    container.innerHTML = list
      .map((t) => {
        const st = statusMap[t.status] || { label: t.status, cls: "badge-muted" };
        return `
          <a href="/tournaments/?id=${t.id}" class="card preview-item">
            <div class="preview-top">
              <h3 class="preview-title">${esc(t.title)}</h3>
              <span class="badge ${st.cls}">${esc(st.label)}</span>
            </div>
            <div class="preview-meta">
              <span>🎮 ${esc(t.game_name)}</span>
              <span>🪙 ${esc(formatTokens(t.prize_tokens ?? 1000000))} Token</span>
              <span>👥 Max ${t.max_teams} jamoa</span>
              <span>📅 ${esc(formatDate(t.starts_at))}</span>
            </div>
          </a>`;
      })
      .join("");
  }
});
