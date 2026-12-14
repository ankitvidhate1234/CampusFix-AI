/**
 * CampusFix AI REST API Client
 */
const Api = {
  getToken() {
    return localStorage.getItem("campusfix_token") || "";
  },

  setSession(token, user) {
    localStorage.setItem("campusfix_token", token);
    localStorage.setItem("campusfix_user", JSON.stringify(user));
  },

  clearSession() {
    localStorage.removeItem("campusfix_token");
    localStorage.removeItem("campusfix_user");
  },

  getStoredUser() {
    try {
      const raw = localStorage.getItem("campusfix_user");
      return raw ? JSON.parse(raw) : null;
    } catch {
      return null;
    }
  },

  async request(path, options = {}) {
    const headers = { ...(options.headers || {}) };
    const token = this.getToken();
    if (token) {
      headers["Authorization"] = `Bearer ${token}`;
    }
    if (options.body && !(options.body instanceof FormData) && !headers["Content-Type"]) {
      headers["Content-Type"] = "application/json";
    }

    const res = await fetch(path, { ...options, headers });
    const contentType = res.headers.get("content-type") || "";
    const data = contentType.includes("application/json") ? await res.json() : await res.text();

    if (!res.ok) {
      if (res.status === 401 && !path.includes("/api/auth/login")) {
        this.clearSession();
      }
      const msg = (data && data.detail) ? (typeof data.detail === "string" ? data.detail : JSON.stringify(data.detail)) : "Request failed";
      throw new Error(msg);
    }
    return data;
  },

  async fetchAuthenticatedImage(url) {
    const token = this.getToken();
    const res = await fetch(url, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
    });
    if (!res.ok) return null;
    const blob = await res.blob();
    return URL.createObjectURL(blob);
  },

  get(path) {
    return this.request(path, { method: "GET" });
  },

  post(path, body) {
    return this.request(path, {
      method: "POST",
      body: body instanceof FormData ? body : JSON.stringify(body),
    });
  },

  patch(path, body) {
    return this.request(path, {
      method: "PATCH",
      body: JSON.stringify(body),
    });
  },

  del(path) {
    return this.request(path, { method: "DELETE" });
  },
};
