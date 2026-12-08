(() => {
  "use strict";

  const $ = (id) => document.getElementById(id);
  const authView = $("auth-view");
  const welcomeView = $("welcome-view");
  const feedback = $("feedback");
  const loginPanel = $("login-panel");
  const registerPanel = $("register-panel");
  const loginTab = $("tab-login");
  const registerTab = $("tab-register");

  function showFeedback(message, success = false) {
    feedback.textContent = message;
    feedback.classList.toggle("success", success);
  }

  function setTab(tab) {
    const login = tab === "login";
    loginPanel.classList.toggle("hidden", !login);
    registerPanel.classList.toggle("hidden", login);
    loginTab.classList.toggle("active", login);
    registerTab.classList.toggle("active", !login);
    loginTab.setAttribute("aria-selected", String(login));
    registerTab.setAttribute("aria-selected", String(!login));
    showFeedback("");
  }

  function showWelcome(user) {
    // A autenticação concluída leva ao painel principal.
    window.location.replace("/frontend/dashboard.html");
  }

  async function verifyExistingSession() {
    if (!localStorage.getItem(AppAPI.TOKEN_KEY)) return;
    try {
      const user = await AppAPI.me();
      showWelcome(user);
    } catch (_) {
      AppAPI.logout();
    }
  }

  loginTab.addEventListener("click", () => setTab("login"));
  registerTab.addEventListener("click", () => setTab("register"));

  $("login-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const button = $("login-submit");
    const username = $("login-username").value.trim();
    const password = $("login-password").value;

    button.disabled = true;
    button.textContent = "Entrando...";
    showFeedback("");

    try {
      await AppAPI.login(username, password);
      const user = await AppAPI.me();
      showWelcome(user);
    } catch (error) {
      AppAPI.logout();
      showFeedback(error.message || "Não foi possível entrar. Verifique seus dados.");
    } finally {
      button.disabled = false;
      button.textContent = "Entrar";
    }
  });

  $("register-form").addEventListener("submit", async (event) => {
    event.preventDefault();
    const button = $("register-submit");
    const data = {
      nome_completo: $("register-name").value.trim(),
      username: $("register-username").value.trim(),
      email: $("register-email").value.trim(),
      senha: $("register-password").value,
      descricao: $("register-description").value.trim()
    };

    button.disabled = true;
    button.textContent = "Criando conta...";
    showFeedback("");

    try {
      await AppAPI.register(data);
      $("login-username").value = data.username;
      $("login-password").value = "";
      $("register-form").reset();
      setTab("login");
      showFeedback("Conta criada com sucesso. Agora entre com seu usuário e senha.", true);
    } catch (error) {
      showFeedback(error.message || "Não foi possível criar a conta.");
    } finally {
      button.disabled = false;
      button.textContent = "Criar conta";
    }
  });

  $("logout-button").addEventListener("click", () => {
    AppAPI.logout();
    welcomeView.classList.add("hidden");
    authView.classList.remove("hidden");
    $("login-password").value = "";
    setTab("login");
  });

  verifyExistingSession();
})();
