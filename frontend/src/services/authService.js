import apiClient from "./apiClient";

export const authService = {
  async login({ username, password, rememberMe }) {
    const { data } = await apiClient.post("/auth/login", {
      username,
      password,
      remember_me: rememberMe,
    });
    return data;
  },
  async getMe() {
    const { data } = await apiClient.get("/auth/me");
    return data;
  },
  async logout(refreshToken) {
    if (!refreshToken) return;
    await apiClient.post("/auth/logout", { refresh_token: refreshToken });
  },
  async changePassword({ currentPassword, newPassword, currentRefreshToken = null }) {
    const payload = {
      current_password: currentPassword,
      new_password: newPassword,
    };
    if (currentRefreshToken) {
      payload.current_refresh_token = currentRefreshToken;
    }
    const { data } = await apiClient.post("/auth/change-password", payload);
    return data;
  },
};
