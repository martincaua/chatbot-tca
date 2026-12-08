(() => {
  "use strict";

  const TOKEN_KEY = "chatbot_tca_token";
  const API_BASE = ""; // A página é servida pelo próprio FastAPI.

  async function request(path, options = {}) {
    const headers = new Headers(options.headers || {});
    const token = localStorage.getItem(TOKEN_KEY);

    if (token) headers.set("Authorization", `Bearer ${token}`);

    const response = await fetch(`${API_BASE}${path}`, {
      ...options,
      headers
    });

    if (!response.ok) {
      let message = `Erro ${response.status}`;
      try {
        const data = await response.json();
        if (data.detail) {
          message = Array.isArray(data.detail)
            ? data.detail.map(item => item.msg || "Dados inválidos").join("; ")
            : data.detail;
        }
      } catch (_) {}
      const error = new Error(message);
      error.status = response.status;
      throw error;
    }

    if (response.status === 204) return null;
    return response.json();
  }

  window.AppAPI = {
    TOKEN_KEY,
    request,
    register(data) {
      return request("/auth/register", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(data)
      });
    },
    async login(username, password) {
      const body = new URLSearchParams({ username, password });
      const result = await request("/auth/login", {
        method: "POST",
        headers: { "Content-Type": "application/x-www-form-urlencoded" },
        body
      });
      localStorage.setItem(TOKEN_KEY, result.access_token);
      return result;
    },
    me() {
      return request("/auth/me");
    },
    logout() {
      localStorage.removeItem(TOKEN_KEY);
    }
  };
})();
