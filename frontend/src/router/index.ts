import { createRouter, createWebHistory } from "vue-router";

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: "/", redirect: "/home" },
    { path: "/home", component: () => import("../pages/HomePage.vue") },

    { path: "/guide", component: () => import("../pages/QaPage.vue") },
    { path: "/qa", redirect: "/guide" },

    { path: "/explore", component: () => import("../pages/UserGraphPage.vue") },
    { path: "/graph", redirect: "/explore" },

    { path: "/routes", component: () => import("../pages/ThemeRoutesPage.vue") },
    { path: "/history", component: () => import("../pages/HistoryPage.vue") },
    { path: "/feedback", component: () => import("../pages/FeedbackPage.vue") },
    { path: "/login", component: () => import("../pages/LoginPage.vue") },
    { path: "/register", component: () => import("../pages/RegisterPage.vue") },
    { path: "/me", component: () => import("../pages/MePage.vue") },

    { path: "/admin", component: () => import("../pages/AdminHomePage.vue") },
    { path: "/admin/login", component: () => import("../pages/AdminLoginPage.vue") },
    { path: "/admin/docs", component: () => import("../pages/AdminDocsPage.vue") },
    { path: "/admin/graph", component: () => import("../pages/AdminGraphPage.vue") },
    { path: "/admin/feedback", component: () => import("../pages/AdminFeedbackPage.vue") },
    { path: "/admin/safety", component: () => import("../pages/AdminSensitivePage.vue") },
    { path: "/admin/sensitive", redirect: "/admin/safety" },
    { path: "/admin/users", component: () => import("../pages/AdminUsersPage.vue") },
    { path: "/admin/audit", component: () => import("../pages/AdminAuditPage.vue") },
    { path: "/admin/logs", component: () => import("../pages/AdminLogsPage.vue") },

    { path: "/health", component: () => import("../pages/HealthPage.vue") },
  ],
});

export default router;
