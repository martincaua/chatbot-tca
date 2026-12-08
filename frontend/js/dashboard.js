
(() => {
  "use strict";

  const $ = (id) => document.getElementById(id);
  const selectedIds = new Set();

  let allFiles = [];
  let searchTimer = null;

  function setFeedback(id, message, isError = false) {
    const element = $(id);
    if (!element) return;

    element.textContent = message;
    element.classList.toggle("error", isError);
  }

  function formatBytes(bytes) {
    if (!bytes) return "0 B";

    const units = ["B", "KB", "MB", "GB"];
    const index = Math.min(
      Math.floor(Math.log(bytes) / Math.log(1024)),
      units.length - 1
    );

    return `${(bytes / Math.pow(1024, index)).toFixed(index === 0 ? 0 : 2)} ${units[index]}`;
  }

  function formatDate(value) {
    if (!value) return "Data não informada";

    const date = new Date(value);
    if (Number.isNaN(date.getTime())) return "Data não informada";

    return date.toLocaleDateString("pt-BR");
  }

  function updateSelectionSummary() {
    const count = selectedIds.size;

    $("selected-count").textContent = count;
    $("selection-message").textContent =
      count === 0
        ? "Nenhum documento selecionado."
        : `${count} documento(s) selecionado(s).`;

    $("validate-selection").disabled = count === 0;
  }

  function renderFiles(files) {
    const container = $("documents-list");
    container.innerHTML = "";

    if (!files.length) {
      container.innerHTML = `
        <div class="empty-state">
          <strong>Nenhum documento encontrado</strong>
          Envie um PDF ou ajuste sua pesquisa.
        </div>
      `;
      return;
    }

    files.forEach((file) => {
      const row = document.createElement("article");
      row.className = "document-row";

      const checkbox = document.createElement("input");
      checkbox.type = "checkbox";
      checkbox.checked = selectedIds.has(file.id);
      checkbox.setAttribute("aria-label", `Selecionar ${file.nome_original}`);

      checkbox.addEventListener("change", () => {
        if (checkbox.checked) {
          selectedIds.add(file.id);
        } else {
          selectedIds.delete(file.id);
        }

        updateSelectionSummary();
      });

      const icon = document.createElement("span");
      icon.className = "document-icon";
      icon.textContent = "PDF";

      const info = document.createElement("div");
      info.className = "document-info";

      const description = document.createElement("div");

      const name = document.createElement("strong");
      name.textContent = file.nome_original;

      const details = document.createElement("small");
      details.textContent =
        `${formatBytes(file.tamanho_bytes)} · ${formatDate(file.criado_em)}`;

      description.append(name, details);
      info.append(icon, description);

      const actions = document.createElement("div");
      actions.className = "document-actions";

      const downloadButton = document.createElement("button");
      downloadButton.type = "button";
      downloadButton.className = "icon-button";
      downloadButton.textContent = "Baixar";
      downloadButton.title = "Baixar documento";
      downloadButton.addEventListener("click", () => downloadFile(file));

      const deleteButton = document.createElement("button");
      deleteButton.type = "button";
      deleteButton.className = "icon-button danger";
      deleteButton.textContent = "Excluir";
      deleteButton.title = "Excluir documento";
      deleteButton.addEventListener("click", () => deleteFile(file));

      actions.append(downloadButton, deleteButton);
      row.append(checkbox, info, actions);
      container.appendChild(row);
    });
  }

  async function loadFiles() {
    const query = $("search-input").value.trim();
    const status = $("list-status");

    status.textContent = "Carregando...";

    try {
      const params = new URLSearchParams({
        limit: "500",
        offset: "0"
      });

      if (query) params.set("busca", query);

      const result = await AppAPI.request(`/arquivos?${params.toString()}`);

      allFiles = Array.isArray(result) ? result : [];

      /*
       * Só reconciliamos a seleção quando carregamos a biblioteca inteira.
       * Uma pesquisa não deve remover documentos que ficaram ocultos pelo filtro.
       */
      if (!query) {
        const libraryIds = new Set(allFiles.map((file) => file.id));

        for (const id of selectedIds) {
          if (!libraryIds.has(id)) {
            selectedIds.delete(id);
          }
        }
      }

      renderFiles(allFiles);

      $("total-files").textContent = allFiles.length;

      const totalSize = allFiles.reduce(
        (sum, file) => sum + (file.tamanho_bytes || 0),
        0
      );

      $("total-size").textContent = formatBytes(totalSize);

      status.textContent = `${allFiles.length} arquivo(s)`;
      updateSelectionSummary();

    } catch (error) {
      status.textContent = "Erro ao carregar";

      $("documents-list").innerHTML = `
        <div class="empty-state">
          <strong>Não foi possível carregar os documentos.</strong>
          ${escapeHTML(error.message)}
        </div>
      `;
    }
  }

  function escapeHTML(value) {
    return String(value).replace(/[&<>"']/g, (character) => ({
      "&": "&amp;",
      "<": "&lt;",
      ">": "&gt;",
      '"': "&quot;",
      "'": "&#039;"
    })[character]);
  }

  async function uploadFiles(event) {
    event.preventDefault();

    const input = $("pdf-files");
    const files = Array.from(input.files || []);

    if (!files.length) {
      setFeedback("upload-feedback", "Selecione pelo menos um PDF.", true);
      return;
    }

    const button = $("upload-button");
    button.disabled = true;
    button.textContent = "Enviando...";

    let successes = 0;
    const errors = [];

    try {
      for (const file of files) {
        const form = new FormData();
        form.append("arquivo", file);

        try {
          await AppAPI.request("/arquivos", {
            method: "POST",
            body: form
          });

          successes++;
        } catch (error) {
          errors.push(`${file.name}: ${error.message}`);
        }
      }

      input.value = "";
      $("upload-selection").textContent = "Nenhum arquivo selecionado.";

      if (errors.length) {
        setFeedback(
          "upload-feedback",
          `${successes} arquivo(s) enviado(s). Falhas: ${errors.join(" | ")}`,
          true
        );
      } else {
        setFeedback(
          "upload-feedback",
          `${successes} arquivo(s) enviado(s) com sucesso!`
        );
      }

      await loadFiles();

    } catch (error) {
      setFeedback("upload-feedback", error.message, true);
    } finally {
      button.disabled = false;
      button.textContent = "Enviar arquivos";
    }
  }

  async function downloadFile(file) {
    try {
      const response = await fetch(
        `/arquivos/${file.id}/download`,
        {
          headers: {
            Authorization: `Bearer ${localStorage.getItem(AppAPI.TOKEN_KEY)}`
          }
        }
      );

      if (!response.ok) {
        throw new Error(`Erro ${response.status} ao baixar arquivo.`);
      }

      const blob = await response.blob();
      const url = URL.createObjectURL(blob);

      const link = document.createElement("a");
      link.href = url;
      link.download = file.nome_original;

      document.body.appendChild(link);
      link.click();
      link.remove();

      URL.revokeObjectURL(url);

    } catch (error) {
      alert(`Não foi possível baixar o arquivo: ${error.message}`);
    }
  }

  async function deleteFile(file) {
    const confirmed = confirm(
      `Deseja realmente excluir "${file.nome_original}"?`
    );

    if (!confirmed) return;

    try {
      await AppAPI.request(`/arquivos/${file.id}`, {
        method: "DELETE"
      });

      selectedIds.delete(file.id);

      setFeedback("selection-feedback", "Documento excluído com sucesso.");
      await loadFiles();

    } catch (error) {
      alert(`Não foi possível excluir o arquivo: ${error.message}`);
    }
  }

  async function validateSelection() {
    if (!selectedIds.size) return;

    const button = $("validate-selection");
    button.disabled = true;
    button.textContent = "Validando...";

    try {
      const result = await AppAPI.request("/arquivos/selecao", {
        method: "POST",
        headers: {
          "Content-Type": "application/json"
        },
        body: JSON.stringify({
          ids: Array.from(selectedIds)
        })
      });

      const message = result.message || "Seleção validada com sucesso.";
      setFeedback("selection-feedback", message);

    } catch (error) {
      setFeedback("selection-feedback", error.message, true);

    } finally {
      button.textContent = "Validar seleção";
      button.disabled = selectedIds.size === 0;
    }
  }

  async function initialize() {
    const token = localStorage.getItem(AppAPI.TOKEN_KEY);

    if (!token) {
      window.location.href = "/";
      return;
    }

    try {
      const user = await AppAPI.me();

      const name =
        user.nome_completo || user.username || "Usuário";

      $("user-name").textContent = name;
      $("user-email").textContent = user.email || "";
      $("user-avatar").textContent = name.charAt(0).toUpperCase();

      if (user.imagem_perfil) {
        $("user-avatar").innerHTML = "";
        $("user-avatar").style.backgroundImage =
          `url("${user.imagem_perfil}")`;
        $("user-avatar").style.backgroundSize = "cover";
        $("user-avatar").style.backgroundPosition = "center";
      }

      await loadFiles();

    } catch (error) {
      AppAPI.logout();
      window.location.href = "/";
    }
  }

  $("upload-form").addEventListener("submit", uploadFiles);

  $("pdf-files").addEventListener("change", (event) => {
    const files = Array.from(event.target.files || []);

    $("upload-selection").textContent =
      files.length
        ? `${files.length} arquivo(s) selecionado(s).`
        : "Nenhum arquivo selecionado.";

    $("upload-button").disabled = files.length === 0;
  });

  $("refresh-button").addEventListener("click", loadFiles);

  $("search-input").addEventListener("input", () => {
    clearTimeout(searchTimer);
    searchTimer = setTimeout(loadFiles, 300);
  });

  $("validate-selection").addEventListener("click", validateSelection);

  $("logout-button").addEventListener("click", () => {
    AppAPI.logout();
    window.location.href = "/";
  });

  initialize();
})();
