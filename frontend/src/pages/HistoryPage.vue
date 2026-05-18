<template>
  <PageScaffold title="问答历史" subtitle="按会话浏览过往的问答记录，点击展开查看完整对话。" single-column>
    <div v-if="auth.role !== 'user'" class="qa-alert">
      <el-alert title="请先以普通用户身份登录后再查看问答历史。" type="warning" :closable="false" show-icon />
    </div>

    <template v-else>
      <div class="history-toolbar">
        <el-input v-model="search" placeholder="搜索历史会话..." clearable :prefix-icon="Search" class="search-input" />
        <el-button :loading="loading" @click="loadSessions">刷新</el-button>
        <el-button v-if="sessions.length" type="danger" text @click="confirmClearAll">清空全部</el-button>
      </div>

      <el-empty v-if="!filtered.length && !loading" class="ui-empty" description="暂无问答历史">
        <el-button type="primary" @click="router.push('/guide')">去提问</el-button>
      </el-empty>

      <div v-else class="session-list">
        <article v-for="session in pagedSessions" :key="session.sessionId" class="session-card"
          :class="{ 'session-card--open': expanded === session.sessionId }">
          <div class="session-card__head" @click="toggleExpand(session.sessionId)">
            <div class="session-card__main">
              <div class="session-card__question">
                <el-icon :size="16"><ChatDotRound /></el-icon>
                <span v-html="highlightMatch(session.firstQuestion)" />
              </div>
              <div class="session-card__sub">
                <el-tag size="small" round effect="plain">{{ session.turnCount }} 轮对话</el-tag>
                <time>{{ relativeTime(session.startTime) }} · {{ relativeTime(session.lastTime) }}</time>
              </div>
            </div>
            <div class="session-card__actions" @click.stop>
              <el-button size="small" text :icon="Download" @click="exportSession(session)" title="导出" />
              <el-button size="small" text type="danger" :icon="Delete" @click="deleteSession(session.sessionId)" title="删除" />
              <el-icon class="session-card__chevron" :class="{ 'is-open': expanded === session.sessionId }"><ArrowDown /></el-icon>
            </div>
          </div>

          <div v-if="expanded === session.sessionId" class="session-card__body">
            <div v-for="(item, idx) in session.records" :key="item.recordId" class="turn">
              <div class="turn__header">
                <span class="turn__num">#{{ idx + 1 }}</span>
                <time>{{ formatTime(item.createTime) }}</time>
              </div>
              <div class="turn__qa">
                <div class="turn__q" v-html="highlightMatch(item.question)" />
                <div class="turn__a"><div class="turn__a-content" v-html="renderMarkdown(highlightMatch(item.answer))" /></div>
              </div>
              <div v-if="hasSources(item)" class="turn__sources">
                <div class="turn__label"><el-icon><Document /></el-icon>参考来源</div>
                <div v-for="(s, si) in item.sources.slice(0, 2)" :key="si" class="turn__source">
                  <strong>{{ s.doc_id || s.docId || s.file_name || '知识库文档' }}</strong>
                  <span>{{ s.text || s.text_preview || s.context_preview || '' }}</span>
                </div>
              </div>
              <div v-if="hasKnowledgePath(item)" class="turn__path">
                <div class="turn__label"><el-icon><Connection /></el-icon>知识路径</div>
                <span>{{ formatPath(item.knowledgePath) }}</span>
              </div>
            </div>
            <div class="session-actions">
              <el-button type="primary" :icon="ChatDotRound" @click="continueSession(session.sessionId)">继续对话</el-button>
              <el-button :icon="CopyDocument" @click="copySession(session)">复制对话</el-button>
            </div>
          </div>
        </article>

        <div v-if="filtered.length > pageSize" class="load-more">
          <el-button :loading="loading" @click="showAll = !showAll">
            {{ showAll ? '收起' : `加载更多 (${filtered.length - pageSize} 条)` }}
          </el-button>
        </div>
      </div>
    </template>
  </PageScaffold>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from "vue";
import { useRouter } from "vue-router";
import { ElMessage, ElMessageBox } from "element-plus";
import { ArrowDown, ChatDotRound, Connection, CopyDocument, Delete, Document, Download, Search } from "@element-plus/icons-vue";
import { marked } from "marked";
import { http } from "../api/http";
import { useAuthStore } from "../stores/auth";
import PageScaffold from "../components/PageScaffold.vue";

type SourceItem = Record<string, any>;
type HistoryItem = { recordId: number; sessionId: string; question: string; answer: string; sources: SourceItem[]; knowledgePath: unknown; createTime: string; };
type SessionGroup = { sessionId: string; firstQuestion: string; turnCount: number; startTime: string; lastTime: string; records: HistoryItem[]; };

const auth = useAuthStore();
const router = useRouter();
const loading = ref(false);
const sessions = ref<SessionGroup[]>([]);
const search = ref("");
const expanded = ref<string | null>(null);
const showAll = ref(false);
const pageSize = 10;

marked.setOptions({ breaks: true, gfm: true });

const filtered = computed(() => {
  const q = search.value.trim().toLowerCase();
  if (!q) return sessions.value;
  return sessions.value.filter(s =>
    s.firstQuestion.toLowerCase().includes(q) ||
    s.records.some(r => r.question.toLowerCase().includes(q) || r.answer.toLowerCase().includes(q))
  );
});

const pagedSessions = computed(() => {
  if (showAll.value) return filtered.value;
  return filtered.value.slice(0, pageSize);
});

function highlightMatch(text: string): string {
  const q = search.value.trim();
  if (!q) return text;
  const escaped = q.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  return text.replace(new RegExp(`(${escaped})`, 'gi'), '<mark>$1</mark>');
}

function renderMarkdown(text: string): string { try { return marked.parse(text) as string; } catch { return text; } }

function relativeTime(iso: string): string {
  if (!iso) return "";
  const diff = Date.now() - new Date(iso).getTime();
  const sec = Math.floor(diff / 1000);
  if (sec < 60) return "刚刚";
  const min = Math.floor(sec / 60);
  if (min < 60) return `${min}分钟前`;
  const h = Math.floor(min / 60);
  if (h < 24) return `${h}小时前`;
  const d = Math.floor(h / 24);
  if (d === 1) return "昨天"; if (d < 7) return `${d}天前`;
  const date = new Date(iso);
  return `${date.getMonth() + 1}-${date.getDate()}`;
}

function formatTime(iso: string): string {
  if (!iso) return "";
  const d = new Date(iso);
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getMonth() + 1}-${d.getDate()} ${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

function hasSources(item: HistoryItem): boolean { return Array.isArray(item.sources) && item.sources.length > 0; }
function hasKnowledgePath(item: HistoryItem): boolean {
  if (Array.isArray(item.knowledgePath)) return item.knowledgePath.length > 0;
  return !!item.knowledgePath;
}
function formatPath(value: unknown): string {
  if (Array.isArray(value)) return value.map(v => String(v).trim()).filter(Boolean).join(" → ");
  return typeof value === "string" ? value : "";
}

function toggleExpand(id: string) { expanded.value = expanded.value === id ? null : id; }

async function loadSessions() {
  if (auth.role !== "user") return;
  loading.value = true;
  try {
    const resp = await http.get<SessionGroup[]>("/api/qa/sessions", { params: { limit: 50 } });
    sessions.value = Array.isArray(resp.data) ? resp.data : [];
  } catch { ElMessage.error("加载历史失败"); }
  finally { loading.value = false; }
}

async function deleteSession(sessionId: string) {
  try {
    await ElMessageBox.confirm("确定删除这条对话记录？", "确认删除", { type: "warning" });
    await http.delete(`/api/qa/session/${sessionId}`);
    sessions.value = sessions.value.filter(s => s.sessionId !== sessionId);
    if (expanded.value === sessionId) expanded.value = null;
    ElMessage.success("已删除");
  } catch { /* cancelled or error */ }
}

async function confirmClearAll() {
  try {
    await ElMessageBox.confirm("将删除所有问答历史记录，不可恢复。确定继续？", "清空全部", { type: "error", confirmButtonText: "清空" });
    await http.delete("/api/qa/sessions");
    sessions.value = [];
    expanded.value = null;
    ElMessage.success("已清空全部记录");
  } catch { /* cancelled or error */ }
}

function exportSession(session: SessionGroup) {
  const lines: string[] = [];
  lines.push(`# ${session.firstQuestion}`);
  lines.push(`> ${session.turnCount} 轮对话 | ${session.startTime}`);
  lines.push("");
  session.records.forEach((r, i) => {
    lines.push(`## Q${i + 1}: ${r.question}`);
    lines.push("");
    lines.push(r.answer.replace(/<[^>]+>/g, ""));
    lines.push("");
    lines.push("---");
    lines.push("");
  });
  const blob = new Blob([lines.join("\n")], { type: "text/markdown;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `qa-${session.sessionId.slice(0, 8)}.md`;
  a.click();
  URL.revokeObjectURL(url);
  ElMessage.success("已导出");
}

function continueSession(sessionId: string) { router.push({ path: "/guide", query: { session: sessionId } }); }

async function copySession(session: SessionGroup) {
  const text = session.records.map((r, i) => `Q${i + 1}: ${r.question}\nA${i + 1}: ${r.answer}`).join("\n\n");
  try { await navigator.clipboard.writeText(text); ElMessage.success("已复制到剪贴板"); }
  catch { ElMessage.error("复制失败"); }
}

onMounted(loadSessions);
</script>

<style scoped>
.qa-alert { margin-bottom: 16px; }

.history-toolbar { display: flex; gap: 12px; margin-bottom: 20px; align-items: center; }
.search-input { max-width: 400px; }

.session-list { display: grid; gap: 14px; }
.session-card { border: 1px solid var(--border-color); border-radius: var(--radius-md); background: #fff; transition: border-color 0.18s, box-shadow 0.18s; }
.session-card:hover { border-color: var(--brand-weak); }
.session-card--open { border-color: var(--brand); box-shadow: 0 0 0 1px rgba(238,76,44,0.12); }

.session-card__head { display: flex; align-items: center; justify-content: space-between; gap: 12px; padding: 16px 20px; cursor: pointer; user-select: none; }
.session-card__main { min-width: 0; flex: 1; }
.session-card__question { display: flex; align-items: flex-start; gap: 10px; color: var(--text-primary); font-size: 15px; font-weight: 600; line-height: 1.5; margin-bottom: 8px; }
.session-card__question .el-icon { margin-top: 2px; flex-shrink: 0; color: var(--brand); }
.session-card__question :deep(mark) { background: #fff3cd; padding: 0 2px; border-radius: 2px; }
.session-card__sub { display: flex; align-items: center; gap: 10px; font-size: 13px; color: var(--text-tertiary); }

.session-card__actions { display: flex; align-items: center; gap: 4px; flex-shrink: 0; }
.session-card__chevron { flex-shrink: 0; transition: transform 0.22s ease; color: var(--text-tertiary); }
.session-card__chevron.is-open { transform: rotate(180deg); }

.session-card__body { padding: 0 20px 20px; display: grid; gap: 20px; border-top: 1px solid var(--border-color); padding-top: 16px; }

.turn { padding: 14px 16px; border-radius: var(--radius-md); background: #f8f9fb; border: 1px solid var(--border-color); }
.turn__header { display: flex; align-items: center; justify-content: space-between; margin-bottom: 10px; }
.turn__num { font-size: 12px; font-weight: 800; color: var(--brand); background: rgba(238,76,44,0.08); padding: 2px 8px; border-radius: 999px; }
.turn__header time { font-size: 12px; color: var(--text-tertiary); }
.turn__q { font-weight: 600; color: var(--text-primary); margin-bottom: 8px; line-height: 1.5; }
.turn__q :deep(mark) { background: #fff3cd; padding: 0 2px; border-radius: 2px; }
.turn__a-content { line-height: 1.75; word-break: break-word; font-size: 14px; color: var(--text-secondary); }
.turn__a-content :deep(p) { margin: 0 0 8px; }
.turn__a-content :deep(p:last-child) { margin-bottom: 0; }
.turn__a-content :deep(ul), .turn__a-content :deep(ol) { margin: 4px 0 8px; padding-left: 20px; }
.turn__a-content :deep(li) { margin-bottom: 4px; }
.turn__a-content :deep(strong) { font-weight: 700; }
.turn__a-content :deep(code) { padding: 2px 6px; border-radius: 4px; background: #e8eaed; font-size: 13px; }

.turn__sources, .turn__path { margin-top: 10px; padding-top: 10px; border-top: 1px solid var(--border-color); }
.turn__label { display: flex; align-items: center; gap: 6px; font-size: 12px; font-weight: 700; color: var(--text-tertiary); margin-bottom: 6px; }
.turn__source { padding: 6px 0; font-size: 13px; line-height: 1.4; }
.turn__source strong { display: block; margin-bottom: 2px; }
.turn__source span { color: var(--text-tertiary); display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
.turn__path span { color: #1d4ed8; font-size: 13px; line-height: 1.6; }

.session-actions { display: flex; gap: 8px; flex-wrap: wrap; padding-top: 4px; }

.load-more { text-align: center; padding: var(--space-3) 0; }

@media (max-width: 640px) {
  .session-card__head { padding: 14px 16px; }
  .session-card__body { padding: 0 16px 16px; }
  .session-card__question { font-size: 14px; }
  .search-input { max-width: 100%; }
  .turn { padding: 12px 14px; }
}
</style>
