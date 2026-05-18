<template>
  <el-container class="layout">
    <el-header class="header">
      <div class="brand" role="button" tabindex="0" @click="go('/home')" @keydown.enter.prevent="go('/home')">
        <img src="/logo.png" alt="智览杭州" class="brand-logo" />
        <div class="brand-copy">
          <span class="brand-text">&#x667a;&#x89c8;&#x676d;&#x5dde;</span>
          <small class="brand-subtitle">&#x6587;&#x65c5;&#x667a;&#x80fd;&#x5bfc;&#x89c8;&#x7cfb;&#x7edf;</small>
        </div>
      </div>

      <nav class="primary-nav" :aria-label="auth.role === 'admin' ? '管理端主导航' : '用户端主导航'">
        <template v-if="auth.role === 'admin'">
          <el-button :class="{ active: isActive('/admin') }" text @click="go('/admin')">&#x7ba1;&#x7406;&#x9996;&#x9875;</el-button>
          <el-button :class="{ active: isActive('/admin/docs') }" text @click="go('/admin/docs')">&#x77e5;&#x8bc6;&#x5e93;</el-button>
          <el-button :class="{ active: isActive('/admin/graph') }" text @click="go('/admin/graph')">&#x56fe;&#x8c31;&#x8fd0;&#x8425;</el-button>
          <el-button :class="{ active: isActive('/admin/feedback') }" text @click="go('/admin/feedback')">&#x53cd;&#x9988;&#x4e2d;&#x5fc3;</el-button>
          <el-button :class="{ active: isActive('/admin/users') }" text @click="go('/admin/users')">&#x7528;&#x6237;&#x7ba1;&#x7406;</el-button>
          <el-dropdown trigger="click">
            <el-button :class="{ active: activeAny(['/admin/safety', '/admin/audit']) }" text>&#x66f4;&#x591a;</el-button>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item @click="go('/admin/safety')">&#x5185;&#x5bb9;&#x5b89;&#x5168;</el-dropdown-item>
                <el-dropdown-item @click="go('/admin/audit')">&#x7cfb;&#x7edf;&#x5ba1;&#x8ba1;</el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
        </template>

        <template v-else>
          <el-button :class="{ active: isActive('/home') }" text @click="go('/home')">&#x9996;&#x9875;</el-button>
          <el-button :class="{ active: isActive('/guide') }" text @click="go('/guide')">&#x667a;&#x80fd;&#x95ee;&#x7b54;</el-button>
          <el-button :class="{ active: isActive('/explore') }" text @click="go('/explore')">&#x56fe;&#x8c31;&#x63a2;&#x7d22;</el-button>
          <el-button :class="{ active: isActive('/routes') }" text @click="go('/routes')">&#x4e3b;&#x9898;&#x8def;&#x7ebf;</el-button>
          <el-dropdown trigger="click">
            <el-button :class="{ active: activeAny(['/history', '/feedback', '/me']) }" text>&#x6211;&#x7684;&#x670d;&#x52a1;</el-button>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item @click="go('/history')">&#x95ee;&#x7b54;&#x5386;&#x53f2;</el-dropdown-item>
                <el-dropdown-item @click="go('/feedback')">&#x95ee;&#x9898;&#x53cd;&#x9988;</el-dropdown-item>
                <el-dropdown-item @click="go('/me')">&#x4e2a;&#x4eba;&#x4e2d;&#x5fc3;</el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
        </template>
      </nav>

      <div class="utility-nav">
        <el-tag v-if="auth.role === 'admin'" type="warning" effect="dark">&#x7ba1;&#x7406;&#x5458;</el-tag>
        <el-button v-if="!auth.token" text @click="go('/login')">&#x767b;&#x5f55;</el-button>
        <el-button v-if="!auth.token" type="primary" size="small" @click="go('/register')">&#x6ce8;&#x518c;</el-button>
        <el-button v-else plain size="small" @click="logout">&#x9000;&#x51fa;&#x767b;&#x5f55;</el-button>
      </div>
    </el-header>

    <el-main class="main">
      <router-view />
    </el-main>

    <el-footer class="footer">
      <div class="footer__inner">
        <div class="footer__brand">
          <img src="/logo.png" alt="智览杭州" class="footer-logo" />
          <span>智览杭州 · 文旅智能导览系统</span>
        </div>
        <div class="footer__info">
          <span>地图数据来源：高德开放平台</span>
          <span class="footer__divider">|</span>
          <span>© 2026 智览杭州</span>
        </div>
      </div>
    </el-footer>
  </el-container>
</template>

<script setup lang="ts">
import { useRoute, useRouter } from "vue-router";
import { useAuthStore } from "./stores/auth";

const router = useRouter();
const route = useRoute();
const auth = useAuthStore();

function go(path: string) {
  router.push(path);
}

function logout() {
  auth.clear();
  router.push("/home");
}

function isActive(path: string) {
  return route.path === path;
}

function activeAny(prefixes: string[]) {
  return prefixes.some((prefix) => route.path === prefix || route.path.startsWith(`${prefix}/`));
}
</script>

<style scoped>
.layout {
  min-height: 100vh;
}

.header {
  position: sticky;
  top: 0;
  z-index: 100;
  display: grid;
  grid-template-columns: auto 1fr auto;
  align-items: center;
  gap: 20px;
  height: 72px;
  padding: 0 34px;
  border-bottom: 1px solid var(--border-color);
  background:
    linear-gradient(180deg, rgba(255, 255, 255, 0.96), rgba(255, 255, 255, 0.92)),
    radial-gradient(circle at top left, rgba(238, 76, 44, 0.12), transparent 32%);
  backdrop-filter: saturate(140%) blur(14px);
}

.brand {
  display: inline-flex;
  align-items: center;
  gap: 12px;
  min-width: 0;
  color: var(--text-primary);
  cursor: pointer;
}

.brand:focus-visible {
  outline: none;
  box-shadow: var(--focus-ring);
}

.brand-logo {
  width: 38px;
  height: 38px;
  border-radius: 10px;
  object-fit: cover;
}

.brand-copy {
  display: grid;
  gap: 2px;
}

.brand-text {
  font-weight: 800;
  letter-spacing: 0.02em;
}

.brand-subtitle {
  color: var(--text-tertiary);
  font-size: 12px;
}

.primary-nav {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
}

.primary-nav :deep(.el-button.is-text),
.utility-nav :deep(.el-button.is-text) {
  position: relative;
  height: 38px;
  padding: 0 12px;
  border-radius: 999px;
  color: var(--text-primary);
  font-weight: 600;
}

.primary-nav :deep(.el-button.is-text:hover),
.utility-nav :deep(.el-button.is-text:hover) {
  background: var(--brand-weak);
  color: var(--brand-hover);
}

.primary-nav :deep(.el-button.active) {
  background: var(--brand-weak);
  color: var(--brand);
}

.primary-nav :deep(.el-button.active)::after {
  position: absolute;
  right: 14px;
  bottom: 6px;
  left: 14px;
  height: 2px;
  border-radius: 999px;
  background: var(--brand);
  content: "";
}

.utility-nav {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 8px;
}

.main {
  flex: 1;
  width: 100%;
  padding: 0;
}

.footer {
  height: auto;
  padding: var(--space-4) 34px;
  border-top: 1px solid var(--border-color);
  background: var(--bg-soft);
}

.footer__inner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-4);
  max-width: 1180px;
  margin: 0 auto;
  flex-wrap: wrap;
}

.footer__brand {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 13px;
  font-weight: 600;
  color: var(--text-secondary);
}

.footer-logo {
  width: 24px;
  height: 24px;
  border-radius: 6px;
  object-fit: cover;
}

.footer__info {
  display: flex;
  align-items: center;
  gap: var(--space-2);
  font-size: 12px;
  color: var(--text-tertiary);
}

.footer__divider {
  opacity: 0.4;
}

@media (max-width: 980px) {
  .header {
    grid-template-columns: 1fr;
    height: auto;
    gap: 10px;
    padding: 14px 18px;
  }

  .primary-nav,
  .utility-nav {
    justify-content: flex-start;
    flex-wrap: wrap;
  }

  .footer {
    padding: var(--space-3) 18px;
  }

  .footer__inner {
    flex-direction: column;
    align-items: flex-start;
    gap: var(--space-2);
  }
}
</style>
