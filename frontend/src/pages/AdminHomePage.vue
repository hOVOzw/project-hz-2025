<template>
  <PageScaffold title="管理后台" subtitle="知识库运营、反馈处理与系统监控。" single-column>
    <template #notice>
      <el-alert v-if="auth.role !== 'admin'" title="请先使用管理员账号登录后再访问后台功能。" type="warning" :closable="false" show-icon class="mt-2" />
    </template>

    <!-- Stats + health in one row -->
    <div class="admin-top-row">
      <div v-for="item in statCards" :key="item.key" class="admin-stat">
        <span class="admin-stat__icon">{{ item.icon }}</span>
        <div class="admin-stat__body">
          <strong>{{ item.value }}</strong>
          <span>{{ item.label }}</span>
        </div>
      </div>
      <!-- Health inline -->
      <div class="admin-stat admin-stat--health">
        <div class="admin-stat__body admin-stat__body--wide">
          <div class="health-inline">
            <div class="health-inline__item">
              <span class="health-inline__dot" :class="`health-inline__dot--${dashboard.springStatus}`" />
              <span>业务后端</span>
            </div>
            <div class="health-inline__item">
              <span class="health-inline__dot" :class="`health-inline__dot--${dashboard.aiStatus}`" />
              <span>AI 服务</span>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- Two-column content -->
    <div class="admin-grid">
      <!-- Left: docs + actions -->
      <div class="admin-grid__main">
        <!-- Recent docs + users side by side -->
        <div class="admin-inline-cards">
          <el-card class="admin-card admin-card--half" shadow="never">
            <template #header>
              <div class="admin-card__head">
                <span>最近文档</span>
                <el-button text size="small" @click="go('/admin/docs')">全部 →</el-button>
              </div>
            </template>
            <el-table :data="recentDocs" size="small" stripe>
              <el-table-column prop="docId" label="ID" width="60" />
              <el-table-column prop="title" label="标题" min-width="150" show-overflow-tooltip />
              <el-table-column label="状态" width="100">
                <template #default="{ row }">
                  <el-tag :type="statusMeta(row.status).type" size="small">{{ statusMeta(row.status).label }}</el-tag>
                </template>
              </el-table-column>
              <template #empty><el-empty description="暂无文档" /></template>
            </el-table>
          </el-card>

          <el-card class="admin-card admin-card--half" shadow="never">
            <template #header>
              <div class="admin-card__head">
                <span>最近用户</span>
                <el-button text size="small" @click="go('/admin/users')">全部 →</el-button>
              </div>
            </template>
            <el-table :data="recentUsers" size="small" stripe>
              <el-table-column prop="userId" label="ID" width="60" />
              <el-table-column prop="username" label="用户" min-width="100" show-overflow-tooltip />
              <el-table-column prop="email" label="邮箱" min-width="150" show-overflow-tooltip />
              <el-table-column label="状态" width="90">
                <template #default="{ row }">
                  <el-tag :type="row.isFrozen ? 'danger' : 'success'" size="small">{{ row.isFrozen ? '已禁用' : '正常' }}</el-tag>
                </template>
              </el-table-column>
              <template #empty><el-empty description="暂无用户" /></template>
            </el-table>
          </el-card>
        </div>

        <el-card v-if="nextActions.length" class="admin-card" shadow="never">
          <template #header>
            <div class="admin-card__head">
              <span>待处理</span>
              <el-tag type="warning" size="small">{{ nextActions.length }}</el-tag>
            </div>
          </template>
          <div class="action-grid">
            <button v-for="item in nextActions" :key="item.key" class="action-chip" :class="`action-chip--${item.tone}`" type="button" @click="go(item.path)">
              <strong>{{ item.title }}</strong>
              <span>{{ item.description }}</span>
            </button>
          </div>
        </el-card>
      </div>

      <!-- Right: quick links -->
      <div class="admin-grid__side">
        <el-card class="admin-card" shadow="never">
          <template #header>
            <div class="admin-card__head"><span>快捷入口</span></div>
          </template>
          <div class="quick-grid">
            <button class="quick-card" @click="go('/admin/docs')">
              <span class="quick-card__icon">📁</span>
              <span>知识库</span>
            </button>
            <button class="quick-card" @click="go('/admin/graph')">
              <span class="quick-card__icon">🔗</span>
              <span>图谱管理</span>
            </button>
            <button class="quick-card" @click="go('/admin/feedback')">
              <span class="quick-card__icon">💬</span>
              <span>反馈处理</span>
            </button>
            <button class="quick-card" @click="go('/admin/safety')">
              <span class="quick-card__icon">🛡️</span>
              <span>敏感词</span>
            </button>
            <button class="quick-card" @click="go('/admin/audit')">
              <span class="quick-card__icon">📋</span>
              <span>操作审计</span>
            </button>
          </div>
        </el-card>
      </div>
    </div>
  </PageScaffold>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from "vue";
import { useRouter } from "vue-router";
import { http } from "../api/http";
import { useAuthStore } from "../stores/auth";
import PageScaffold from "../components/PageScaffold.vue";
import { documentStatusMeta } from "../utils/documentWorkflow.js";

const router = useRouter();
const auth = useAuthStore();
const loading = ref(false);
const error = ref<string | null>(null);

const dashboard = reactive({
  docTotal: 0, processingDocs: 0, indexedDocs: 0, graphBuiltDocs: 0, failedDocs: 0,
  pendingFeedback: 0, sensitiveEnabled: 0, sensitiveTotal: 0,
  springStatus: "unknown", aiStatus: "unknown",
  actions: [] as Array<{ key: string; title: string; description: string; path: string; tone: string }>,
  recentDocs: [] as Array<{ docId: number; title: string; uploadTime: string; status: number }>,
  recentLogs: [] as Array<{ logId: number; module: string; action: string; detail: string | null; createTime: string }>,
});

const recentDocs = computed(() => dashboard.recentDocs);
const recentUsers = ref<any[]>([]);

const statCards = computed(() => [
  { key: "docs", icon: "📄", value: dashboard.docTotal, label: "文档总数" },
  { key: "ready", icon: "✅", value: dashboard.indexedDocs + dashboard.graphBuiltDocs, label: "可检索文档" },
  { key: "graph", icon: "🔗", value: dashboard.graphBuiltDocs, label: "已建图谱" },
  { key: "feedback", icon: "💬", value: dashboard.pendingFeedback, label: "待处理反馈" },
]);

function go(path: string) { router.push(path); }

const actionLabels: Record<string, { title: string; desc: string }> = {
  serviceIssue: { title: "检查服务状态", desc: "后端或 AI 服务可能不可用，请先检查健康状态。" },
  failedDocs: { title: "", desc: "查看失败原因，重建索引或上传替换文件。" },
  graphReady: { title: "", desc: "这些文档已完成索引，可提取实体关系构建图谱。" },
  processingDocs: { title: "", desc: "文档索引作业进行中，稍后刷新查看进展。" },
  pendingFeedback: { title: "", desc: "回复待处理反馈并关闭已处理的问题。" },
  emptyKnowledgeBase: { title: "上传第一篇知识库文档", desc: "知识库为空，上传文旅文档开始解析、索引与图谱管理。" },
};

function translateAction(action: { key: string; title: string; description: string; path: string; tone: string }) {
  const map = actionLabels[action.key];
  if (!map) return action;
  let title = map.title;
  if (!title) {
    // Parse number from title like "Review failed documents: 3" → "处理失败文档：3"
    const num = action.title.match(/\d+/);
    const fallbacks: Record<string, string> = {
      failedDocs: `处理失败文档${num ? '：' + num[0] : ''}`,
      graphReady: `为已索引文档构建图谱${num ? '：' + num[0] : ''}`,
      processingDocs: `等待索引完成${num ? '：' + num[0] : ''}`,
      pendingFeedback: `处理待回复反馈${num ? '：' + num[0] : ''}`,
    };
    title = fallbacks[action.key] || action.title;
  }
  return { key: action.key, path: action.path, tone: action.tone, title, description: map.desc || action.description };
}

const nextActions = computed(() => {
  const actions = dashboard.actions.map(translateAction);
  const serviceIssue = dashboard.springStatus === "error" || dashboard.aiStatus === "error";
  if (serviceIssue && !actions.some(a => a.key === "serviceIssue")) {
    actions.unshift({ key: "serviceIssue", title: "检查服务状态", description: "后端或 AI 服务不可用", path: "/health", tone: "danger" });
  }
  return actions;
});

function statusMeta(status: number) { return documentStatusMeta(status); }

async function loadDashboard() {
  if (auth.role !== "admin") return;
  loading.value = true; error.value = null;
  try {
    const overview = await http.get("/api/admin/dashboard/overview");
    const data = overview.data;
    dashboard.docTotal = data.docTotal ?? 0;
    dashboard.processingDocs = data.processingDocs ?? 0;
    dashboard.indexedDocs = data.indexedDocs ?? 0;
    dashboard.graphBuiltDocs = data.graphBuiltDocs ?? 0;
    dashboard.failedDocs = data.failedDocs ?? 0;
    dashboard.pendingFeedback = data.pendingFeedback ?? 0;
    dashboard.sensitiveTotal = data.sensitiveTotal ?? 0;
    dashboard.sensitiveEnabled = data.sensitiveEnabled ?? 0;
    dashboard.actions = Array.isArray(data.actions) ? data.actions : [];
    dashboard.recentDocs = Array.isArray(data.recentDocs) ? data.recentDocs : [];
    dashboard.recentLogs = Array.isArray(data.recentLogs) ? data.recentLogs : [];
  } catch (e: any) { error.value = e?.response?.data?.message ?? e?.message ?? "加载失败"; }

  const [springHealth, aiHealth] = await Promise.allSettled([
    http.get("/api/health"), http.get("/api/ai/health"),
  ]);
  dashboard.springStatus = springHealth.status === "fulfilled" ? springHealth.value?.data?.status ?? "ok" : "error";
  dashboard.aiStatus = aiHealth.status === "fulfilled" ? aiHealth.value?.data?.status ?? "ok" : "error";
  try {
    const users = await http.get("/api/admin/user/recent", { params: { limit: 5 } });
    recentUsers.value = Array.isArray(users.data) ? users.data : [];
  } catch { /* ignore */ }
  loading.value = false;
}

onMounted(loadDashboard);
</script>

<style scoped>
/* Top row: stats + health */
.admin-top-row {
  display: grid;
  grid-template-columns: repeat(5, 1fr);
  gap: var(--space-4);
  margin-bottom: var(--space-5);
}
.admin-stat {
  display: flex; align-items: center; gap: var(--space-3);
  background: var(--bg-card); border: 1px solid var(--border-color);
  border-radius: 14px; padding: var(--space-4) var(--space-5);
  min-width: 0;
}
.admin-stat--health { }
.admin-stat__icon { font-size: 28px; line-height: 1; flex-shrink: 0; }
.admin-stat__body { display: flex; flex-direction: column; gap: 2px; min-width: 0; }
.admin-stat__body strong { font-size: 28px; font-weight: 800; color: var(--text-primary); line-height: 1.1; }
.admin-stat__body span { font-size: 13px; color: var(--text-tertiary); }
.admin-stat__body--wide { width: 100%; }

/* Inline health */
.health-inline { display: flex; flex-direction: column; gap: 8px; }
.health-inline__item { display: flex; align-items: center; gap: 8px; font-size: 14px; font-weight: 600; }
.health-inline__dot { width: 10px; height: 10px; border-radius: 50%; background: var(--text-tertiary); flex-shrink: 0; }
.health-inline__dot--ok { background: var(--success); }
.health-inline__dot--error { background: var(--danger); }

/* Two-column grid */
.admin-grid { display: grid; grid-template-columns: 2fr 1fr; gap: var(--space-4); }
.admin-grid__main { display: flex; flex-direction: column; gap: var(--space-4); min-width: 0; }
.admin-grid__side { min-width: 0; }

/* Cards */
.admin-card { border: 1px solid var(--border-color); border-radius: var(--radius-md); }
.admin-card__head { display: flex; align-items: center; justify-content: space-between; }
.admin-inline-cards { display: grid; grid-template-columns: 1fr 1fr; gap: var(--space-4); }
.admin-card--half { }

/* Action chips (horizontal) */
.action-grid { display: flex; flex-direction: column; gap: 8px; }
.action-chip {
  display: flex; flex-direction: column; gap: 4px;
  padding: var(--space-3) var(--space-4); border: 1px solid var(--border-color);
  border-radius: 10px; background: var(--bg-soft);
  text-align: left; cursor: pointer; font-size: 13px; transition: box-shadow 0.15s;
}
.action-chip:hover { box-shadow: var(--shadow-card); }
.action-chip strong { font-size: 13px; }
.action-chip span { color: var(--text-secondary); font-size: 12px; }
.action-chip--danger { border-color: #fecaca; background: #fef2f2; }
.action-chip--warning { border-color: #fde68a; background: #fffbeb; }
.action-chip--primary { border-color: #bfdbfe; background: #eff6ff; }
.action-chip--info { border-color: var(--border-color); background: var(--bg-soft); }

/* Quick cards grid */
.quick-grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 8px; }
.quick-card {
  display: flex; flex-direction: column; align-items: center; gap: 8px;
  padding: var(--space-4) var(--space-2); border: 1px solid var(--border-color);
  border-radius: 12px; background: var(--bg-card); cursor: pointer;
  font-size: 13px; color: var(--text-primary); transition: background 0.15s, border-color 0.15s;
}
.quick-card:hover { background: var(--bg-soft); border-color: var(--brand-weak); }
.quick-card__icon { font-size: 24px; line-height: 1; }

@media (max-width: 1000px) {
  .admin-top-row { grid-template-columns: repeat(3, 1fr); }
  .admin-grid { grid-template-columns: 1fr; }
}
@media (max-width: 640px) {
  .admin-top-row { grid-template-columns: repeat(2, 1fr); }
}
</style>
