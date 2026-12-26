document.addEventListener("DOMContentLoaded", () => {
  const { request, setAuth, showToast, getToken } = window.SquadAPI;

  if (getToken()) {
    window.location.href = "/profile/";
    return;
  }

  const tabs = document.querySelectorAll(".auth-tab");
  const loginForm = document.getElementById("loginForm");
  const registerForm = document.getElementById("registerForm");

  tabs.forEach((tab) => {
    tab.addEventListener("click", () => {
      tabs.forEach((t) => t.classList.remove("active"));
      tab.classList.add("active");
      const mode = tab.dataset.tab;
      loginForm.classList.toggle("active", mode === "login");
      registerForm.classList.toggle("active", mode === "register");
    });
  });

  loginForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const btn = document.getElementById("loginSubmit");
    btn.disabled = true;
    try {
      const data = await request("/api/auth/login/", {
        method: "POST",
        body: {
          username: document.getElementById("loginUsername").value.trim(),
          password: document.getElementById("loginPassword").value,
        },
        skipAuthClear: true,
      });
      setAuth(data.token, data.user);
      showToast("Xush kelibsiz!", "success");
      window.location.href = "/profile/";
    } catch (err) {
      showToast(err.message, "error");
    } finally {
      btn.disabled = false;
    }
  });

  registerForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const btn = document.getElementById("regSubmit");
    btn.disabled = true;
    try {
      const genderEl = document.querySelector('input[name="regGender"]:checked');
      const payload = {
        username: document.getElementById("regUsername").value.trim(),
        password: document.getElementById("regPassword").value,
        email: document.getElementById("regEmail").value.trim(),
        nickname: document.getElementById("regNickname").value.trim(),
        gender: genderEl ? genderEl.value : "",
        telegram_username: document.getElementById("regTelegram").value.trim(),
        bio: document.getElementById("regBio").value.trim(),
      };
      const data = await request("/api/auth/register/", {
        method: "POST",
        body: payload,
        skipAuthClear: true,
      });
      setAuth(data.token, data.user);
      showToast("Akkaunt muvaffaqiyatli yaratildi!", "success");
      window.location.href = "/profile/";
    } catch (err) {
      showToast(err.message, "error");
    } finally {
      btn.disabled = false;
    }
  });
});
