<template>
  <PageScaffold title="问题反馈" subtitle="提交问题、建议或知识库内容修正意见。" single-column>
    <div v-if="auth.role !== 'user'" class="qa-alert">
      <el-alert title="请先以普通用户身份登录。" type="warning" :closable="false" show-icon />
    </div>
    <template v-else>
      <!-- Stats -->
      <div class="fb-stats">
        <div class="fb-stat">
          <span class="fb-stat__icon">📝</span>
          <div class="fb-stat__body"><strong>{{ stats.total }}</strong><span>已提交</span></div>
        </div>
        <div class="fb-stat">
          <span class="fb-stat__icon">⏳</span>
          <div class="fb-stat__body"><strong>{{ stats.processing }}</strong><span>处理中</span></div>
        </div>
        <div class="fb-stat">
          <span class="fb-stat__icon">✅</span>
          <div class="fb-stat__body"><strong>{{ stats.resolved }}</strong><span>已解决</span></div>
        </div>
      </div>

      <!-- Submit form -->
      <el-card class="fb-card" shadow="never">
        <template #header><div class="fb-card__head"><span>提交反馈</span></div></template>
        <el-form :model="form" @submit.prevent>
          <el-form-item label="反馈类型">
            <div class="fb-type-row">
              <button v-for="t in feedbackTypes" :key="t.value" type="button"
                class="fb-type-btn" :class="{ active: form.feedbackType === t.value }"
                @click="form.feedbackType = t.value">
                <span class="fb-type-btn__icon">{{ t.icon }}</span>
                <span>{{ t.label }}</span>
              </button>
            </div>
          </el-form-item>
          <el-form-item label="反馈内容">
            <el-input v-model="form.content" type="textarea" :rows="4" maxlength="2000" show-word-limit
              placeholder="请详细描述你遇到的问题或建议..." />
          </el-form-item>
          <el-form-item label="联系方式">
            <el-input v-model="form.contact" placeholder="选填，方便我们回复你（邮箱/手机号）" maxlength="100" />
          </el-form-item>
          <el-button type="primary" :loading="submitting" @click="submit">提交反馈</el-button>
        </el-form>
      </el-card>

      <!-- Feedback list -->
      <el-card class="fb-card" shadow="never">
        <template #header>
          <div class="fb-card__head">
            <span>我的反馈</span>
            <el-button :loading="loading" size="small" @click="loadList">刷新</el-button>
          </div>
        </template>
        <el-empty v-if="!list.length" class="ui-empty" description="暂无反馈记录" />

        <div v-else class="fb-list">
          <div v-for="item in list" :key="item.feedbackId" class="fb-item" :class="`fb-item--${statusTone(item.status)}`">
            <div class="fb-item__header">
              <div class="fb-item__meta">
                <el-tag size="small" :type="statusTag(item.status)">{{ statusLabel(item.status) }}</el-tag>
                <span class="fb-item__type">{{ typeLabel(item.feedbackType) }}</span>
                <time>{{ fmt(item.createTime) }}</time>
                <span v-if="item.contact" class="fb-item__contact">📧 {{ item.contact }}</span>
              </div>
              <span class="fb-item__id">#{{ item.feedbackId }}</span>
            </div>
            <div class="fb-item__content">{{ item.content }}</div>

            <!-- Admin reply -->
            <div v-if="item.replyContent" class="fb-item__reply">
              <div class="fb-item__reply-label">管理员回复：</div>
              <div class="fb-item__reply-text">{{ item.replyContent }}</div>
            </div>

            <!-- Satisfaction -->
            <div v-if="item.status === 2" class="fb-item__rate">
              <span v-if="item.satisfaction === 1" class="fb-rate-done">👍 已反馈满意</span>
              <span v-else-if="item.satisfaction === 0" class="fb-rate-done">👎 已反馈不满意</span>
              <template v-else>
                <span>处理结果满意吗？</span>
                <button class="fb-rate-btn" @click="doRate(item.feedbackId, 1)">👍 满意</button>
                <button class="fb-rate-btn" @click="doRate(item.feedbackId, 0)">👎 不满意</button>
              </template>
            </div>
          </div>
        </div>
      </el-card>
    </template>
  </PageScaffold>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from "vue";
import { ElMessage } from "element-plus";
import { http } from "../api/http";
import { useAuthStore } from "../stores/auth";
import PageScaffold from "../components/PageScaffold.vue";

const auth = useAuthStore();
const form = reactive({ content: "", feedbackType: "bug", contact: "" });
const list = ref<any[]>([]);
const loading = ref(false);
const submitting = ref(false);
const stats = reactive({ total: 0, processing: 0, resolved: 0 });

const feedbackTypes = [
  { value: "bug", icon: "🐛", label: "问题报告" },
  { value: "suggestion", icon: "💡", label: "改进建议" },
  { value: "correction", icon: "📝", label: "内容修正" },
];

function statusLabel(s: number) { return ({ 0: "待处理", 1: "处理中", 2: "已解决" } as any)[s] || "未知"; }
function statusTag(s: number) { return ({ 0: "warning", 1: "", 2: "success" } as any)[s] || "info"; }
function statusTone(s: number) { return ({ 0: "pending", 1: "processing", 2: "resolved" } as any)[s] || ""; }
function typeLabel(t: string) {
  return ({ bug: "问题报告", suggestion: "改进建议", correction: "内容修正" } as any)[t] || t || "问题报告";
}

function fmt(iso: string) {
  if (!iso) return "-";
  const d = new Date(iso);
  const p = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())} ${p(d.getHours())}:${p(d.getMinutes())}`;
}

async function submit() {
  if (!form.content.trim()) return;
  submitting.value = true;
  try {
    await http.post("/api/feedback/submit", {
      content: form.content.trim(),
      feedbackType: form.feedbackType,
      contact: form.contact.trim() || null,
    });
    ElMessage.success("反馈已提交");
    form.content = "";
    form.contact = "";
    await Promise.all([loadList(), loadStats()]);
  } finally { submitting.value = false; }
}

async function loadList() {
  loading.value = true;
  try {
    const resp = await http.get<any[]>("/api/feedback/my", { params: { limit: 50 } });
    list.value = Array.isArray(resp.data) ? resp.data : [];
  } finally { loading.value = false; }
}

async function loadStats() {
  try {
    const resp = await http.get("/api/feedback/stats");
    Object.assign(stats, resp.data);
  } catch { /* ignore */ }
}

async function doRate(feedbackId: number, satisfaction: number) {
  try {
    await http.post("/api/feedback/rate", { feedbackId, satisfaction });
    const item = list.value.find(f => f.feedbackId === feedbackId);
    if (item) item.satisfaction = satisfaction;
    ElMessage.success("感谢反馈");
  } catch { ElMessage.error("评价失败"); }
}

onMounted(() => { loadList(); loadStats(); });
</script>

<style scoped>
.qa-alert { margin-bottom: 16px; }

.fb-stats { display: grid; grid-template-columns: repeat(3, 1fr); gap: var(--space-4); margin-bottom: var(--space-5); }
.fb-stat {
  display: flex; align-items: center; gap: var(--space-4);
  background: var(--bg-card); border: 1px solid var(--border-color);
  border-radius: 14px; padding: var(--space-4) var(--space-5);
}
.fb-stat__icon { font-size: 28px; line-height: 1; }
.fb-stat__body { display: flex; flex-direction: column; gap: 2px; }
.fb-stat__body strong { font-size: 28px; font-weight: 800; color: var(--text-primary); line-height: 1.1; }
.fb-stat__body span { font-size: 13px; color: var(--text-tertiary); }

.fb-card { border: 1px solid var(--border-color); border-radius: var(--radius-md); margin-bottom: var(--space-4); }
.fb-card__head { display: flex; align-items: center; justify-content: space-between; }

.fb-type-row { display: flex; gap: 8px; flex-wrap: wrap; }
.fb-type-btn {
  display: flex; align-items: center; gap: 6px;
  padding: 10px 16px; border: 1px solid var(--border-color);
  border-radius: 10px; background: var(--bg-card); cursor: pointer;
  font-size: 14px; color: var(--text-secondary); transition: all 0.15s;
}
.fb-type-btn:hover { border-color: var(--brand-weak); background: var(--brand-weak); }
.fb-type-btn.active { border-color: var(--brand); background: var(--brand-weak); color: var(--brand); font-weight: 600; }
.fb-type-btn__icon { font-size: 18px; }

/* Feedback list */
.fb-list { display: flex; flex-direction: column; gap: var(--space-3); }
.fb-item {
  background: var(--bg-card); border: 1px solid var(--border-color);
  border-radius: 12px; padding: var(--space-4);
  border-left: 4px solid var(--border-color);
}
.fb-item--pending { border-left-color: var(--warning); }
.fb-item--processing { border-left-color: var(--info); }
.fb-item--resolved { border-left-color: var(--success); }

.fb-item__header { display: flex; align-items: center; justify-content: space-between; margin-bottom: 10px; flex-wrap: wrap; gap: 4px; }
.fb-item__meta { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; font-size: 13px; color: var(--text-tertiary); }
.fb-item__type { font-size: 12px; background: var(--bg-soft); padding: 2px 8px; border-radius: 8px; }
.fb-item__contact { font-size: 12px; color: var(--text-tertiary); }
.fb-item__id { font-size: 12px; color: var(--text-tertiary); }
.fb-item__content { font-size: 14px; line-height: 1.6; color: var(--text-primary); }

.fb-item__reply { margin-top: 12px; padding: 12px; background: var(--bg-soft); border-radius: 8px; }
.fb-item__reply-label { font-size: 12px; font-weight: 700; color: var(--brand); margin-bottom: 4px; }
.fb-item__reply-text { font-size: 13px; color: var(--text-secondary); line-height: 1.5; }

.fb-item__rate { margin-top: 10px; display: flex; align-items: center; gap: 8px; font-size: 13px; color: var(--text-secondary); }
.fb-rate-btn {
  padding: 4px 12px; border: 1px solid var(--border-color);
  border-radius: 8px; background: var(--bg-card); cursor: pointer;
  font-size: 13px; transition: all 0.15s;
}
.fb-rate-btn:hover { background: var(--brand-weak); border-color: var(--brand-weak); }
.fb-rate-done { color: var(--text-tertiary); font-size: 13px; }

@media (max-width: 640px) {
  .fb-stats { grid-template-columns: 1fr; }
}
</style>
