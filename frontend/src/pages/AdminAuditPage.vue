<template>
  <PageScaffold title="系统审计" subtitle="服务健康状态、管理员操作日志与审计追踪。" single-column>
    <!-- Health stats -->
    <div class="audit-stats">
      <div class="audit-stat" :class="`audit-stat--${springStatus}`">
        <span class="audit-stat__icon">🖥️</span>
        <div class="audit-stat__body">
          <strong>{{ healthLabel(springStatus) }}</strong>
          <span>业务后端 :8080</span>
        </div>
        <span class="audit-stat__dot" :class="`audit-stat__dot--${springStatus}`" />
      </div>
      <div class="audit-stat" :class="`audit-stat--${aiStatus}`">
        <span class="audit-stat__icon">🧠</span>
        <div class="audit-stat__body">
          <strong>{{ healthLabel(aiStatus) }}</strong>
          <span>AI 服务 :8001</span>
        </div>
        <span class="audit-stat__dot" :class="`audit-stat__dot--${aiStatus}`" />
      </div>
      <div class="audit-stat">
        <span class="audit-stat__icon">📋</span>
        <div class="audit-stat__body">
          <strong>{{ logTotal }}</strong>
          <span>操作日志总数</span>
        </div>
      </div>
    </div>

    <!-- Logs table -->
    <el-card class="audit-card" shadow="never">
      <template #header>
        <div class="audit-card__head">
          <span>操作日志</span>
          <div class="audit-card__filters">
            <el-select v-model="logModule" placeholder="模块" clearable size="small" class="audit-filter" @change="loadLogs">
              <el-option label="用户管理" value="user" />
              <el-option label="知识库" value="document" />
              <el-option label="图谱" value="graph" />
              <el-option label="反馈" value="feedback" />
              <el-option label="安全" value="sensitive" />
            </el-select>
            <el-button size="small" :loading="loading" @click="loadLogs">刷新</el-button>
          </div>
        </div>
      </template>
      <el-table :data="logs" size="medium" stripe v-loading="loading">
        <el-table-column prop="logId" label="ID" width="70" />
        <el-table-column label="模块" width="100">
          <template #default="{ row }">
            <el-tag size="small" :type="moduleTag(row.module)">{{ moduleLabel(row.module) }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="action" label="操作" width="120" />
        <el-table-column prop="targetId" label="目标" width="100" />
        <el-table-column prop="detail" label="详情" min-width="180" show-overflow-tooltip />
        <el-table-column label="时间" width="160">
          <template #default="{ row }">{{ fmt(row.createTime) }}</template>
        </el-table-column>
        <template #empty><el-empty description="暂无操作日志" /></template>
      </el-table>

      <div class="audit-pager">
        <el-pagination v-model:current-page="logPage" :page-size="15" :total="logTotal"
          layout="prev, pager, next" @current-change="loadLogs" size="small" />
      </div>
    </el-card>
  </PageScaffold>
</template>

<script setup lang="ts">
import { onMounted, ref } from "vue";
import { http } from "../api/http";
import PageScaffold from "../components/PageScaffold.vue";

const springStatus = ref("unknown");
const aiStatus = ref("unknown");
const logs = ref<any[]>([]);
const logTotal = ref(0);
const logPage = ref(1);
const logModule = ref("");
const loading = ref(false);

function healthLabel(s: string) { return s === "ok" ? "正常" : s === "error" ? "异常" : "未知"; }

function fmt(iso: string) {
  if (!iso) return "-";
  const d = new Date(iso);
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

function moduleLabel(m: string) {
  const map: Record<string, string> = { user: "用户", document: "文档", graph: "图谱", feedback: "反馈", sensitive: "安全", system: "系统" };
  return map[m] || m;
}
function moduleTag(m: string) {
  const map: Record<string, string> = { user: "info", document: "success", graph: "warning", feedback: "", sensitive: "danger", system: "info" };
  return map[m] || "info";
}

async function loadLogs() {
  loading.value = true;
  try {
    const resp = await http.get("/api/admin/log/search", {
      params: { page: logPage.value, size: 15, module: logModule.value || undefined },
    });
    const data = resp.data;
    logs.value = Array.isArray(data.rows) ? data.rows : [];
    logTotal.value = data.total || 0;
  } catch { /* ignore */ }
  finally { loading.value = false; }
}

async function loadHealth() {
  const [s, a] = await Promise.allSettled([http.get("/api/health"), http.get("/api/ai/health")]);
  springStatus.value = s.status === "fulfilled" ? s.value?.data?.status ?? "ok" : "error";
  aiStatus.value = a.status === "fulfilled" ? a.value?.data?.status ?? "ok" : "error";
}

onMounted(() => { loadHealth(); loadLogs(); });
</script>

<style scoped>
.audit-stats { display: grid; grid-template-columns: repeat(3, 1fr); gap: var(--space-4); margin-bottom: var(--space-5); }
.audit-stat {
  display: flex; align-items: center; gap: var(--space-3);
  background: var(--bg-card); border: 1px solid var(--border-color);
  border-radius: 14px; padding: var(--space-4) var(--space-5);
  position: relative;
}
.audit-stat--ok { border-left: 3px solid var(--success); }
.audit-stat--error { border-left: 3px solid var(--danger); }
.audit-stat__icon { font-size: 28px; line-height: 1; }
.audit-stat__body { display: flex; flex-direction: column; gap: 2px; }
.audit-stat__body strong { font-size: 22px; font-weight: 800; color: var(--text-primary); line-height: 1.1; }
.audit-stat__body span { font-size: 13px; color: var(--text-tertiary); }
.audit-stat__dot { width: 10px; height: 10px; border-radius: 50%; position: absolute; top: 12px; right: 14px; }
.audit-stat__dot--ok { background: var(--success); }
.audit-stat__dot--error { background: var(--danger); }
.audit-stat__dot--unknown { background: var(--text-tertiary); }

.audit-card { border: 1px solid var(--border-color); border-radius: var(--radius-md); }
.audit-card__head { display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 8px; }
.audit-card__filters { display: flex; gap: 8px; align-items: center; }
.audit-filter { width: 120px; }
.audit-pager { display: flex; justify-content: center; padding-top: var(--space-4); }
</style>
