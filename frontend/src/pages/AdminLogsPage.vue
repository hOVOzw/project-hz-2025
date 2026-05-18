<template>
  <PageScaffold title="操作日志" subtitle="查看管理员在系统中的关键操作记录。">
    <template #notice>
      <el-alert v-if="auth.role !== 'admin'" title="请先使用管理员账号登录。" type="warning" :closable="false" class="mt-2 ui-feedback" />
    </template>

    <div class="ui-stack">
      <el-card class="ui-card" shadow="never">
        <template #header>
          <div class="ui-card__header">
            <span>日志概览</span>
            <el-button size="small" :loading="loading" :disabled="auth.role !== 'admin'" @click="loadList">刷新</el-button>
          </div>
        </template>
        <div class="stats-grid">
          <div v-for="item in summaryCards" :key="item.label" class="stat-card" :class="item.tone">
            <span>{{ item.label }}</span>
            <strong>{{ item.value }}</strong>
            <small>{{ item.subtitle }}</small>
          </div>
        </div>
      </el-card>

      <el-card class="ui-card ui-table" shadow="never">
        <template #header>
          <div class="ui-card__header table-header">
            <span>日志列表</span>
            <div class="table-tools">
              <el-input v-model="filters.keyword" clearable placeholder="搜索模块、动作、详情" style="width: 220px" />
              <el-select v-model="filters.module" clearable placeholder="全部模块" style="width: 150px">
                <el-option v-for="item in moduleOptions" :key="item" :label="item" :value="item" />
              </el-select>
              <el-select v-model="filters.action" clearable placeholder="全部动作" style="width: 150px">
                <el-option v-for="item in actionOptions" :key="item" :label="item" :value="item" />
              </el-select>
              <el-tag type="info">{{ pagedList.length }}/{{ filteredList.length }}</el-tag>
            </div>
          </div>
        </template>

        <el-alert v-if="error" :title="error" type="error" :closable="false" show-icon class="ui-feedback mb" />
        <el-table :data="pagedList" size="small" stripe :loading="loading" @row-click="pick">
          <el-table-column prop="logId" label="ID" width="80" />
          <el-table-column prop="adminId" label="管理员 ID" width="110" />
          <el-table-column prop="module" label="模块" width="150" show-overflow-tooltip />
          <el-table-column prop="action" label="动作" width="150" show-overflow-tooltip />
          <el-table-column prop="targetId" label="目标 ID" width="120" show-overflow-tooltip />
          <el-table-column prop="detail" label="详情" min-width="240" show-overflow-tooltip />
          <el-table-column prop="createTime" label="时间" min-width="170" />
          <template #empty>
            <el-empty class="ui-empty" description="暂无日志记录" />
          </template>
        </el-table>
        <el-pagination
          v-if="filteredList.length > pageSize"
          class="table-pagination"
          background
          layout="prev, pager, next"
          :page-size="pageSize"
          :total="filteredList.length"
          :current-page="page"
          @current-change="page = $event"
        />
      </el-card>
    </div>

    <template #side>
      <el-card v-if="selected" class="ui-card" shadow="never">
        <template #header>
          <div class="ui-card__header">
            <span>日志详情 #{{ selected.logId }}</span>
            <el-tag type="info">{{ selected.module }}</el-tag>
          </div>
        </template>
        <div class="detail-block">
          <div class="detail-row"><span>管理员 ID</span><strong>{{ selected.adminId }}</strong></div>
          <div class="detail-row"><span>动作</span><strong>{{ selected.action }}</strong></div>
          <div class="detail-row"><span>目标 ID</span><strong>{{ selected.targetId || "-" }}</strong></div>
          <div class="detail-row"><span>时间</span><strong>{{ selected.createTime }}</strong></div>
          <div class="detail-column"><span>详情</span><p>{{ selected.detail || "无详情" }}</p></div>
        </div>
      </el-card>
      <el-card v-else class="ui-card" shadow="never">
        <el-empty class="ui-empty" description="请选择一条日志" />
      </el-card>
    </template>
  </PageScaffold>
</template>

<script setup lang="ts">
import { computed, reactive, ref, watch } from "vue";
import { http } from "../api/http";
import { useAuthStore } from "../stores/auth";
import PageScaffold from "../components/PageScaffold.vue";

const auth = useAuthStore();
const pageSize = 10;

type LogItem = {
  logId: number;
  adminId: number;
  module: string;
  action: string;
  targetId: string | null;
  detail: string | null;
  createTime: string;
};

const list = ref<LogItem[]>([]);
const selected = ref<LogItem | null>(null);
const loading = ref(false);
const error = ref<string | null>(null);
const page = ref(1);
const filters = reactive<{ keyword: string; module: string | null; action: string | null }>({ keyword: "", module: null, action: null });

const moduleOptions = computed(() => Array.from(new Set(list.value.map((item) => item.module).filter(Boolean))).sort());
const actionOptions = computed(() => Array.from(new Set(list.value.map((item) => item.action).filter(Boolean))).sort());
const filteredList = computed(() =>
  list.value.filter((item) => {
    const keyword = filters.keyword.trim();
    const matchKeyword = !keyword || item.module?.includes(keyword) || item.action?.includes(keyword) || item.detail?.includes(keyword) || item.targetId?.includes(keyword);
    return matchKeyword && (!filters.module || item.module === filters.module) && (!filters.action || item.action === filters.action);
  }),
);
const pagedList = computed(() => filteredList.value.slice((page.value - 1) * pageSize, page.value * pageSize));
const summaryCards = computed(() => [
  { label: "日志总数", value: list.value.length, subtitle: "当前已加载记录", tone: "stat-card--info" },
  { label: "反馈处理", value: list.value.filter((item) => item.module === "feedback").length, subtitle: "反馈相关操作", tone: "stat-card--warning" },
  { label: "敏感词", value: list.value.filter((item) => item.module === "sensitive_word").length, subtitle: "安全配置相关操作", tone: "stat-card--success" },
]);

watch(
  () => `${filters.keyword}|${filters.module}|${filters.action}|${filteredList.value.length}`,
  () => {
    page.value = 1;
    if (selected.value && !filteredList.value.some((item) => item.logId === selected.value?.logId)) {
      selected.value = filteredList.value[0] ?? null;
    }
  },
);

function pick(item: LogItem) {
  selected.value = item;
}

async function loadList() {
  if (auth.role !== "admin") return;
  loading.value = true;
  error.value = null;
  try {
    const resp = await http.get("/api/admin/log/list", { params: { limit: 300 } });
    list.value = Array.isArray(resp.data) ? resp.data : [];
    if (!selected.value && list.value.length > 0) selected.value = list.value[0];
  } catch (e: any) {
    error.value = e?.response?.data?.message ?? e?.message ?? "加载日志失败";
  } finally {
    loading.value = false;
  }
}

loadList();
</script>

<style scoped>
.mb {
  margin-bottom: var(--space-2);
}

.stats-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: var(--space-3);
}

.stat-card,
.detail-block {
  display: grid;
  gap: var(--space-2);
}

.stat-card {
  min-height: 120px;
  padding: var(--space-3);
  border: 1px solid var(--border-color);
  border-radius: var(--radius-md);
  background: var(--bg-soft);
}

.stat-card strong {
  color: var(--brand);
  font-size: 34px;
}

.stat-card small,
.detail-row span,
.detail-column span {
  color: var(--text-secondary);
}

.stat-card--info {
  background: var(--info-soft);
}

.stat-card--warning {
  background: var(--warning-soft);
}

.stat-card--success {
  background: var(--success-soft);
}

.table-header,
.table-tools,
.detail-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--space-2);
  flex-wrap: wrap;
}

.table-pagination {
  margin-top: var(--space-3);
  justify-content: center;
}

.detail-column p {
  margin: 0;
  line-height: 1.7;
}
</style>
