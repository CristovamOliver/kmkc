import apiClient from "./apiClient";

export const authService = {
  async login({ email, password, rememberMe }) {
    const { data } = await apiClient.post("/auth/login", {
      email,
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
  async forgotPassword(email) {
    const { data } = await apiClient.post("/auth/forgot-password", { email });
    return data;
  },
  async resetPassword({ token, newPassword }) {
    const { data } = await apiClient.post("/auth/reset-password", {
      token,
      new_password: newPassword,
    });
    return data;
  },
};
