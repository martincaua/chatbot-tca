(() => {
  "use strict";

  const $ = (id) => document.getElementById(id);
  let currentUser = null;

  function setFeedback(id, message, isError = false) {
    const element = $(id);
    element.textContent = message;
    element.classList.toggle("error", isError);
  }

  function logout() {
    AppAPI.logout();
    window.location.replace("/");
  }

  function renderImage(user) {
    const image = $("profile-image");
    const initial = $("profile-initial");
    const letter = (user.nome_completo || user.username || "U").trim().charAt(0).toUpperCase();
    initial.textContent = letter;

    if (user.imagem_perfil) {
      // A API retorna o caminho servido pelo próprio FastAPI.
      image.src = user.imagem_perfil.startsWith("http")
        ? user.imagem_perfil
        : user.imagem_perfil.startsWith("/")
          ? user.imagem_perfil
          : `/${user.imagem_perfil}`;
      image.onload = () => {
        image.classList.remove("hidden");
        initial.classList.add("hidden");
      };
      image.onerror = () => {
        image.classList.add("hidden");
        initial.classList.remove("hidden");
      };
    } else {
      image.removeAttribute("src");
      image.classList.add("hidden");
      initial.classList.remove("hidden");
    }
  }

  function fillForm(user) {
    currentUser = user;
    $("full-name").value = user.nome_completo || "";
    $("username").value = user.username || "";
    $("email").value = user.email || "";
    $("description").value = user.descricao || "";
    renderImage(user);
  }

  async function loadProfile() {
    if (!localStorage.getItem(AppAPI.TOKEN_KEY)) {
      window.location.replace("/");
      return;
    }
    try {
      // Endpoint específico da área de perfil.
      const user = await AppAPI.request("/users/me");
      fillForm(user);
    } catch (error) {
      if (error.status === 401) logout();
      else setFeedback("profile-feedback", `Não foi possível carregar o perfil: ${error.message}`, true);
    }
  }

  async function saveProfile(event) {
    event.preventDefault();
    const button = $("save-profile");
    button.disabled = true;
    button.textContent = "Salvando...";
    setFeedback("profile-feedback", "");

    const payload = {
      nome_completo: $("full-name").value.trim(),
      descricao: $("description").value.trim()
    };

    try {
      const updated = await AppAPI.request("/users/me", {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload)
      });
      fillForm(updated);
      setFeedback("profile-feedback", "Perfil atualizado com sucesso.");
    } catch (error) {
      setFeedback("profile-feedback", `Não foi possível salvar as alterações: ${error.message}`, true);
    } finally {
      button.disabled = false;
      button.textContent = "Salvar alterações";
    }
  }

  async function uploadImage(event) {
    const file = event.target.files && event.target.files[0];
    if (!file) return;
    setFeedback("photo-feedback", "");

    const allowed = ["image/png", "image/jpeg", "image/webp"];
    if (!allowed.includes(file.type)) {
      setFeedback("photo-feedback", "Escolha uma imagem PNG, JPG ou WEBP.", true);
      event.target.value = "";
      return;
    }
    if (file.size > 2 * 1024 * 1024) {
      setFeedback("photo-feedback", "A imagem deve ter no máximo 2 MB.", true);
      event.target.value = "";
      return;
    }

    const form = new FormData();
    form.append("imagem", file);
    try {
      const result = await AppAPI.request("/users/me/imagem", {
        method: "POST",
        body: form
      });
      const refreshed = await AppAPI.request("/users/me");
      fillForm(refreshed);
      setFeedback("photo-feedback", "Foto de perfil atualizada.");
    } catch (error) {
      setFeedback("photo-feedback", `Não foi possível enviar a imagem: ${error.message}`, true);
    } finally {
      event.target.value = "";
    }
  }

  async function deleteImage() {
    if (!currentUser || !currentUser.imagem_perfil) {
      setFeedback("photo-feedback", "Sua conta não possui uma foto de perfil.", true);
      return;
    }
    if (!window.confirm("Deseja remover sua foto de perfil?")) return;
    try {
      await AppAPI.request("/users/me/imagem", { method: "DELETE" });
      const refreshed = await AppAPI.request("/users/me");
      fillForm(refreshed);
      setFeedback("photo-feedback", "Foto de perfil removida.");
    } catch (error) {
      setFeedback("photo-feedback", `Não foi possível remover a imagem: ${error.message}`, true);
    }
  }

  $("profile-form").addEventListener("submit", saveProfile);
  $("profile-file").addEventListener("change", uploadImage);
  $("delete-image").addEventListener("click", deleteImage);
  $("logout-button").addEventListener("click", logout);

  loadProfile();
})();
