import { defineStore } from "pinia";

type Role = "user" | "admin" | null;

export const useAuthStore = defineStore("auth", {
  state: () => ({
    token: (localStorage.getItem("token") as string | null) ?? null,
    role: (localStorage.getItem("role") as Role) ?? null,
  }),
  actions: {
    setSession(token: string, role: Role) {
      this.token = token;
      this.role = role;
      localStorage.setItem("token", token);
      if (role) localStorage.setItem("role", role);
    },
    clear() {
      this.token = null;
      this.role = null;
      localStorage.removeItem("token");
      localStorage.removeItem("role");
    },
  },
});

