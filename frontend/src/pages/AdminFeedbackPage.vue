<template>
  <PageScaffold title="反馈处理" subtitle="查看用户反馈，并记录处理结果。">
    <template #notice>
      <el-alert v-if="auth.role !== 'admin'" title="请先使用管理员账号登录。" type="warning" :closable="false" class="mt-2 ui-feedback" />
    </template>

    <div class="ui-stack">
      <el-card class="ui-card" shadow="never">
        <template #header>
          <div class="ui-card__header">
            <span>反馈概览</span>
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
            <span>反馈列表</span>
            <div class="table-tools">
              <el-input v-model="filters.keyword" clearable placeholder="搜索反馈内容" style="width: 220px" />
              <el-select v-model="filters.status" placeholder="全部状态" style="width: 150px">
                <el-option v-for="item in FEEDBACK_STATUS_FILTERS" :key="item.value" :label="item.label" :value="item.value" />
              </el-select>
              <el-tag type="info">{{ pagedList.length }}/{{ filteredList.length }}</el-tag>
            </div>
          </div>
        </template>

        <el-alert v-if="error" :title="error" type="error" show-icon :closable="false" class="ui-feedback mb" />
        <el-table :data="pagedList" size="small" stripe :loading="loading" @row-click="pick">
          <el-table-column prop="feedbackId" label="ID" width="80" />
          <el-table-column prop="userId" label="用户 ID" width="100" />
          <el-table-column label="状态" width="100">
            <template #default="{ row }">
              <el-tag :type="statusTagType(row.status)">{{ statusLabel(row.status) }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column label="类型" width="100">
            <template #default="{ row }">
              <span>{{ typeLabel(row.feedbackType) }}</span>
            </template>
          </el-table-column>
          <el-table-column prop="content" label="反馈内容" min-width="220" show-overflow-tooltip />
          <el-table-column prop="createTime" label="提交时间" min-width="170" />
          <template #empty>
            <el-empty class="ui-empty" description="暂无反馈" />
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
            <span>处理反馈 #{{ selected.feedbackId }}</span>
            <el-tag :type="statusTagType(selected.status)">{{ statusLabel(selected.status) }}</el-tag>
          </div>
        </template>

        <div class="detail-block">
          <div class="detail-row"><span>用户 ID</span><strong>{{ selected.userId }}</strong></div>
          <div v-if="selected.contact" class="detail-row"><span>联系方式</span><strong>{{ selected.contact }}</strong></div>
          <div class="detail-row"><span>提交时间</span><strong>{{ selected.createTime }}</strong></div>
          <div class="detail-column"><span>反馈内容</span><p>{{ selected.content }}</p></div>
          <div v-if="selected.replyContent" class="detail-column"><span>当前回复</span><p>{{ selected.replyContent }}</p></div>
        </div>

        <el-form :model="processForm" class="ui-form-grid ui-form-grid--single" @submit.prevent>
          <el-form-item label="处理状态">
            <el-radio-group v-model="processForm.status">
              <el-radio :label="1">已处理</el-radio>
              <el-radio :label="2">已驳回</el-radio>
            </el-radio-group>
          </el-form-item>
          <el-form-item label="回复内容">
            <el-input v-model="processForm.replyContent" type="textarea" :rows="4" maxlength="2000" show-word-limit />
          </el-form-item>
          <el-form-item>
            <div class="ui-inline-row">
              <el-button type="primary" :loading="processing" @click="processFeedback">保存处理结果</el-button>
              <el-button @click="resetProcessForm">重置</el-button>
            </div>
          </el-form-item>
        </el-form>
      </el-card>
      <el-card v-else class="ui-card" shadow="never">
        <el-empty class="ui-empty" description="请选择一条反馈" />
      </el-card>
    </template>
  </PageScaffold>
</template>

<script setup lang="ts">
import { computed, reactive, ref, watch } from "vue";
import { http } from "../api/http";
import { useAuthStore } from "../stores/auth";
import PageScaffold from "../components/PageScaffold.vue";
import {
  FEEDBACK_STATUS,
  FEEDBACK_STATUS_FILTERS,
  feedbackStatusMeta,
  filterFeedback,
  sortFeedbackForAdmin,
  summarizeFeedback,
} from "../utils/feedbackWorkflow.js";

const auth = useAuthStore();
const pageSize = 8;

type FeedbackItem = {
  feedbackId: number;
  userId: number;
  content: string;
  status: number;
  replyContent: string | null;
  createTime: string;
};

const filters = reactive<{ keyword: string; status: string }>({ keyword: "", status: "pending" });
const list = ref<FeedbackItem[]>([]);
const selected = ref<FeedbackItem | null>(null);
const processForm = reactive({ status: 1, replyContent: "" });
const loading = ref(false);
const processing = ref(false);
const error = ref<string | null>(null);
const page = ref(1);

const filteredList = computed(() => filterFeedback(sortFeedbackForAdmin(list.value), filters));
const pagedList = computed(() => filteredList.value.slice((page.value - 1) * pageSize, page.value * pageSize));
const summaryCards = computed(() => {
  const summary = summarizeFeedback(list.value);
  return [
    { label: "待处理", value: summary.pending, subtitle: "需要管理员回复", tone: "stat-card--warning" },
    { label: "已回复", value: summary.replied, subtitle: "已经完成反馈处理", tone: "stat-card--success" },
    { label: "已关闭", value: summary.closed, subtitle: "无需继续处理", tone: "stat-card--danger" },
  ];
});
watch(
  () => `${filters.keyword}|${filters.status}|${filteredList.value.length}`,
  () => {
    page.value = 1;
    if (selected.value && !filteredList.value.some((item) => item.feedbackId === selected.value?.feedbackId)) {
      selected.value = filteredList.value[0] ?? null;
    }
  },
);

function statusLabel(status: number) {
  return feedbackStatusMeta(status).label;
}

function typeLabel(t: string) {
  return ({ bug: "问题报告", suggestion: "改进建议", correction: "内容修正" } as any)[t] || t || "未知";
}

function statusTagType(status: number) {
  return feedbackStatusMeta(status).type;
}

function pick(item: FeedbackItem) {
  selected.value = item;
  processForm.status = item.status === FEEDBACK_STATUS.CLOSED ? FEEDBACK_STATUS.CLOSED : FEEDBACK_STATUS.REPLIED;
  processForm.replyContent = item.replyContent ?? "";
}

function resetProcessForm() {
  if (selected.value) pick(selected.value);
}

async function loadList() {
  if (auth.role !== "admin") return;
  loading.value = true;
  error.value = null;
  try {
    const resp = await http.get("/api/feedback/admin/list", { params: { limit: 200 } });
    list.value = Array.isArray(resp.data) ? sortFeedbackForAdmin(resp.data) : [];
    const firstVisible = filteredList.value[0] ?? list.value[0];
    if (firstVisible) pick(firstVisible);
  } catch (e: any) {
    error.value = e?.response?.data?.message ?? e?.message ?? "加载反馈失败";
  } finally {
    loading.value = false;
  }
}

async function processFeedback() {
  if (!selected.value) return;
  processing.value = true;
  error.value = null;
  const feedbackId = selected.value.feedbackId;
  try {
    await http.post("/api/feedback/admin/process", {
      feedbackId,
      status: processForm.status,
      replyContent: processForm.replyContent,
    });
    await loadList();
    const refreshed = list.value.find((item) => item.feedbackId === feedbackId);
    if (refreshed) pick(refreshed);
  } catch (e: any) {
    error.value = e?.response?.data?.message ?? e?.message ?? "保存处理结果失败";
  } finally {
    processing.value = false;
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

.stat-card--warning {
  background: var(--warning-soft);
}

.stat-card--success {
  background: var(--success-soft);
}

.stat-card--danger {
  background: var(--danger-soft);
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
