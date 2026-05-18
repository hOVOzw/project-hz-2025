<template>
  <div class="qa-page">
    <aside class="qa-sidebar" :class="{ 'qa-sidebar--hidden': !showSidebar }">
      <div class="qa-sidebar__head">
        <el-button type="primary" size="large" class="qa-new-chat" @click="newChat">
          <el-icon><Plus /></el-icon> 新对话
        </el-button>
      </div>
      <div class="qa-sidebar__search">
        <el-input v-model="sessionSearch" placeholder="搜索对话..." size="small" clearable prefix-icon="Search" />
      </div>
      <div class="qa-sidebar__list">
        <div v-if="filteredSessions.length === 0" class="qa-sidebar__empty">暂无对话记录</div>
        <div
          v-for="s in filteredSessions"
          :key="s.sessionId"
          class="qa-session"
          :class="{ active: s.sessionId === currentSessionId }"
          @click="switchSession(s.sessionId)"
        >
          <div class="qa-session__body">
            <span class="qa-session__title">{{ s.firstQuestion || "新对话" }}</span>
            <span class="qa-session__time">{{ formatTime(s.lastTime) }}</span>
          </div>
          <button class="qa-session__del" title="删除" @click.stop="deleteSession(s.sessionId)">
            <el-icon :size="14"><Delete /></el-icon>
          </button>
        </div>
      </div>

      <div class="qa-sidebar__tips">
        <div class="qa-sidebar__tips-title">推荐问题</div>
        <button v-for="tip in suggestedQuestions" :key="tip" class="qa-sidebar__tip" :disabled="loading" @click="newChat(); form.question = tip; ask()">{{ tip }}</button>
      </div>

      <button class="qa-sidebar__toggle" @click="showSidebar = !showSidebar">
        <el-icon :size="18"><Fold /></el-icon>
      </button>
    </aside>

    <button v-if="!showSidebar" class="qa-sidebar__float-btn" @click="showSidebar = true">
      <el-icon :size="20"><Expand /></el-icon>
    </button>

    <section class="qa-main">
      <div v-if="auth.role !== 'user'" class="qa-alert">
        <el-alert title="请使用普通用户账号登录后再进行智能问答" type="warning" :closable="false" show-icon />
      </div>

      <div ref="msgBox" class="chat-panel">
        <div v-if="messages.length === 0" class="welcome">
          <div class="welcome-icon">💬</div>
          <h2>智能文旅问答</h2>
          <p>围绕知识库内容自由提问，系统结合文档检索与知识图谱给出回答</p>
          <div class="suggestions">
            <button v-for="item in sampleQuestions" :key="item" class="suggestion" :disabled="loading" @click="askWith(item)">{{ item }}</button>
          </div>
        </div>

        <div v-else class="messages">
          <article v-for="(msg, idx) in messages" :key="idx" :class="['msg', msg.role]">
            <div class="msg__avatar">
              <span v-if="msg.role === 'assistant'">AI</span>
              <span v-else>我</span>
            </div>
            <div class="msg__bubble">
              <div class="msg__role">{{ msg.role === 'assistant' ? 'AI 导览' : '我' }}</div>
              <div v-if="msg.loading" class="msg__typing">
                <span class="msg__typing-dot"></span><span class="msg__typing-dot"></span><span class="msg__typing-dot"></span>
                <span class="msg__typing-text">{{ msg.statusText || '正在思考...' }}</span>
              </div>
              <div v-else class="msg__content" :class="{ 'msg__content--streaming': msg.streaming }"
                v-html="msg.streaming ? escapeHtml(msg.content) : renderMarkdown(msg.content)" />
              <div v-if="!msg.loading && msg.role === 'assistant' && (msg.sources.length || msg.knowledgePath.length)" class="msg__evidence">
                <button class="msg__evidence-toggle" @click="toggleEvidence(idx)">
                  <el-icon :size="14"><Document /></el-icon> 参考来源与知识路径
                  <el-icon :size="14" class="msg__evidence-arrow" :class="{ open: evidenceOpen.has(idx) }"><ArrowDown /></el-icon>
                </button>
                <div v-if="evidenceOpen.has(idx)" class="msg__evidence-body">
                  <div v-if="msg.sources.length" class="msg__sources">
                    <div v-for="(s, si) in msg.sources.slice(0, 3)" :key="si" class="msg__source">
                      <strong>{{ sourceTitle(s) }}</strong><span>{{ sourcePreview(s) }}</span>
                    </div>
                  </div>
                  <div v-if="msg.knowledgePath.length" class="msg__paths">
                    <button v-for="entity in msg.knowledgePath" :key="entity" class="msg__path-chip" @click="goExplore(entity)">{{ entity }}</button>
                  </div>
                </div>
              </div>
            </div>
            <button v-if="!msg.loading" class="msg__copy" title="复制" @click="copyText(msg.content)">
              <el-icon :size="14"><CopyDocument /></el-icon>
            </button>
          </article>
        </div>
      </div>

      <footer class="composer">
        <div class="composer-inner">
          <div class="composer-row">
            <textarea v-model="form.question" class="composer-input" placeholder="输入你的问题，按 Enter 发送..." :disabled="loading || auth.role !== 'user'" rows="1"
              @keydown.enter.exact.prevent="ask" @input="autoResize" ref="composerInput"></textarea>
            <button class="composer-btn" :disabled="!form.question.trim() || loading || auth.role !== 'user'" @click="ask">
              <span v-if="loading" class="composer-btn__spinner"></span>
              <svg v-else width="20" height="20" viewBox="0 0 20 20"><path d="M2 10l16-8-8 16-2-8-6-0z" fill="currentColor"/></svg>
            </button>
          </div>
        </div>
      </footer>
    </section>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch } from "vue";
import { useRoute, useRouter } from "vue-router";
import { ElMessage, ElMessageBox } from "element-plus";
import { ArrowDown, ChatDotRound, CopyDocument, Delete, Document, Expand, Fold, Plus } from "@element-plus/icons-vue";
import { marked } from "marked";
import { http } from "../api/http";
import { useAuthStore } from "../stores/auth";
import { normalizeKnowledgePath, sourcePreview, sourceTitle } from "../utils/qaEvidence.js";

type SourceItem = Record<string, any>;
type Message = {
  role: "user" | "assistant"; content: string; sources: SourceItem[];
  knowledgePath: string[]; loading?: boolean; streaming?: boolean; statusText?: string;
};
type SessionItem = { sessionId: string; firstQuestion: string; turnCount: number; startTime: string; lastTime: string };

function generateId(): string { return Date.now().toString(36) + Math.random().toString(36).slice(2, 8); }

const STATUS_LABELS: Record<string, string> = {
  condensing: '正在理解问题...',
  loading: '正在加载索引...',
  graph: '正在查询知识图谱...',
  retrieving: '正在检索相关文档...',
  reranking: '正在重排序结果...',
  generating: '正在生成回答...',
};

const auth = useAuthStore();
const route = useRoute();
const router = useRouter();
const form = reactive({ question: "" });
const loading = ref(false);
const messages = ref<Message[]>([]);
const msgBox = ref<HTMLElement | null>(null);
const composerInput = ref<HTMLTextAreaElement | null>(null);
const showSidebar = ref(true);
const currentSessionId = ref(generateId());
const evidenceOpen = ref(new Set<number>());
const sessionSearch = ref("");
const allSessions = ref<SessionItem[]>([]);

const sampleQuestions = ["杭州有哪些著名景点？", "苏东坡和杭州有什么关系？", "灵隐寺建于哪个朝代？"];
const suggestedQuestions = ["杭州有什么好玩的景区？", "西湖有哪些著名景点？", "苏东坡在杭州做过什么？", "灵隐寺有什么历史故事？", "推荐一条杭州一日游路线"];

marked.setOptions({ breaks: true, gfm: true });

function renderMarkdown(text: string): string { try { return marked.parse(text) as string; } catch { return text; } }
function escapeHtml(text: string): string { return text.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/\n/g, "<br>"); }

function formatTime(iso: string): string {
  try { const d = new Date(iso); return `${d.getMonth() + 1}/${d.getDate()} ${d.getHours().toString().padStart(2, "0")}:${d.getMinutes().toString().padStart(2, "0")}`; }
  catch { return ""; }
}

async function fetchSessions() {
  if (auth.role !== "user") return;
  try {
    const resp = await http.get<SessionItem[]>("/api/qa/sessions", { params: { limit: 50 } });
    allSessions.value = Array.isArray(resp.data) ? resp.data : [];
  } catch { /* silent */ }
}

async function fetchSessionMessages(id: string) {
  try {
    const resp = await http.get<any[]>(`/api/qa/session/${id}`);
    const records = Array.isArray(resp.data) ? resp.data : [];
    messages.value = [];
    for (const r of records) {
      messages.value.push({ role: "user", content: r.question || "", sources: [], knowledgePath: [] });
      messages.value.push({
        role: "assistant", content: r.answer || "",
        sources: Array.isArray(r.sources) ? r.sources : [],
        knowledgePath: normalizeKnowledgePath(r.knowledgePath ?? r.knowledge_path),
      });
    }
    await scrollBottom();
  } catch { messages.value = []; }
}

const filteredSessions = computed(() => {
  const q = sessionSearch.value.trim().toLowerCase();
  if (!q) return allSessions.value;
  return allSessions.value.filter(s => (s.firstQuestion || "").toLowerCase().includes(q));
});

async function newChat() { currentSessionId.value = generateId(); messages.value = []; evidenceOpen.value.clear(); }

async function switchSession(id: string) { currentSessionId.value = id; evidenceOpen.value.clear(); await fetchSessionMessages(id); }

async function deleteSession(id: string) {
  try {
    await ElMessageBox.confirm("确定删除这条对话记录？", "确认删除", { type: "warning" });
    await http.delete(`/api/qa/session/${id}`);
    allSessions.value = allSessions.value.filter(s => s.sessionId !== id);
    if (id === currentSessionId.value) { currentSessionId.value = generateId(); messages.value = []; }
    evidenceOpen.value.clear();
  } catch { /* cancelled or error */ }
}

function toggleEvidence(idx: number) { const s = new Set(evidenceOpen.value); if (s.has(idx)) s.delete(idx); else s.add(idx); evidenceOpen.value = s; }

function askWith(q: string) { form.question = q; ask(); }
function autoResize() { const el = composerInput.value; if (!el) return; el.style.height = "auto"; el.style.height = Math.min(el.scrollHeight, 120) + "px"; }

onMounted(async () => {
  await fetchSessions();
  const savedSid = localStorage.getItem('qa_last_session');
  if (savedSid) {
    currentSessionId.value = savedSid;
    await fetchSessionMessages(savedSid);
  }
});

function saveCurrentSession() {
  localStorage.setItem('qa_last_session', currentSessionId.value);
}

async function ask() {
  const question = form.question.trim();
  if (!question || loading.value) return;
  loading.value = true;
  form.question = "";

  messages.value.push({ role: "user", content: question, sources: [], knowledgePath: [] });
  const assistIndex = messages.value.length;
  messages.value.push({ role: "assistant", content: "", sources: [], knowledgePath: [], loading: true });
  const assistMsg = () => messages.value[assistIndex];
  await scrollBottom();

  try {
    const history = messages.value.filter(m => !m.loading && m.content.trim()).slice(-10).map(m => ({ role: m.role, content: m.content }));
    const token = localStorage.getItem("token");
    const response = await fetch("/api/qa/ask/stream", {
      method: "POST",
      headers: { "Content-Type": "application/json", ...(token ? { Authorization: `Bearer ${token}` } : {}) },
      body: JSON.stringify({ question, mode: "direct", sessionId: currentSessionId.value, history }),
    });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const reader = response.body?.getReader();
    if (!reader) throw new Error("No response body");
    const decoder = new TextDecoder(); let buffer = ""; let started = false;

    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split("\n"); buffer = lines.pop() || "";
      for (const line of lines) {
        if (!line.startsWith("data:")) continue;
        const payload = line.slice(5).trim(); if (!payload) continue;
        try {
          const data = JSON.parse(payload);
          if (data.status) {
            assistMsg().statusText = STATUS_LABELS[data.status] || data.status;
          } else if (data.token) {
            if (!started) { started = true; assistMsg().content = ""; assistMsg().loading = false; assistMsg().streaming = true; }
            assistMsg().content += data.token; await scrollBottom();
          } else if (data.done) {
            if (!started) { assistMsg().content = data.answer || ""; assistMsg().loading = false; }
            assistMsg().streaming = false;
            assistMsg().sources = Array.isArray(data.sources) ? data.sources : [];
            assistMsg().knowledgePath = normalizeKnowledgePath(data.knowledgePath ?? data.knowledge_path ?? []);
            fetchSessions(); saveCurrentSession();
          } else if (data.error) { assistMsg().content = assistMsg().content || `错误：${data.error}`; assistMsg().loading = false; }
        } catch { /* skip */ }
      }
    }
    if (!assistMsg().content) assistMsg().content = "未生成回答，请稍后重试。";
  } catch (e: any) {
    if (!messages.value[assistIndex]?.content) messages.value[assistIndex].content = "抱歉，问答请求失败，请检查后端服务或稍后重试。";
    ElMessage.error(e?.message || "请求失败");
  } finally {
    messages.value[assistIndex].loading = false;
    loading.value = false;
    await scrollBottom();
  }
}

async function copyText(text: string) { try { await navigator.clipboard.writeText(text); ElMessage.success("已复制"); } catch { ElMessage.error("复制失败"); } }
function goExplore(entity: string) { const q = entity.trim(); if (q) router.push({ path: "/explore", query: { query: q } }); }
async function scrollBottom() { await nextTick(); if (msgBox.value) msgBox.value.scrollTop = msgBox.value.scrollHeight; }
</script>

<style>
.qa-page { display: flex; height: calc(100vh - 72px); background: var(--bg-page); }
</style>

<style scoped>
/* Sidebar */
.qa-sidebar { width: 270px; flex-shrink: 0; display: flex; flex-direction: column; background: var(--bg-card); border-right: 1px solid var(--border-color); position: relative; transition: width 0.2s; }
.qa-sidebar--hidden { width: 0; overflow: hidden; border: none; }
.qa-sidebar__head { padding: var(--space-4); }
.qa-new-chat { width: 100%; }
.qa-sidebar__search { padding: 0 var(--space-4) var(--space-3); }
.qa-sidebar__list { flex: 1; overflow-y: auto; padding: 0 var(--space-2); }
.qa-sidebar__empty { text-align: center; color: var(--text-tertiary); font-size: 13px; padding: var(--space-4); }
.qa-session { display: flex; align-items: center; gap: 6px; padding: 10px 12px; border-radius: 8px; cursor: pointer; margin-bottom: 2px; transition: background 0.15s; }
.qa-session:hover { background: var(--bg-soft); }
.qa-session.active { background: var(--brand-weak); }
.qa-session__body { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 2px; }
.qa-session__title { font-size: 13px; font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.qa-session.active .qa-session__title { color: var(--brand); }
.qa-session__time { font-size: 11px; color: var(--text-tertiary); }
.qa-session__del { opacity: 0; width: 24px; height: 24px; border: none; background: none; cursor: pointer; display: grid; place-items: center; border-radius: 4px; color: var(--text-tertiary); transition: opacity 0.15s, background 0.15s; }
.qa-session:hover .qa-session__del { opacity: 1; }
.qa-session__del:hover { background: var(--brand-weak); color: var(--brand); }
.qa-sidebar__tips { flex-shrink: 0; border-top: 1px solid var(--border-color); padding: var(--space-3) var(--space-4); }
.qa-sidebar__tips-title { font-size: 11px; font-weight: 700; color: var(--text-tertiary); letter-spacing: 0.05em; margin-bottom: var(--space-2); }
.qa-sidebar__tip { display: block; width: 100%; text-align: left; padding: 8px 10px; border: none; border-radius: 8px; background: var(--bg-soft); color: var(--text-secondary); font-size: 12px; cursor: pointer; line-height: 1.4; transition: background 0.15s, color 0.15s; }
.qa-sidebar__tip + .qa-sidebar__tip { margin-top: 4px; }
.qa-sidebar__tip:hover:not(:disabled) { background: var(--brand-weak); color: var(--brand); }
.qa-sidebar__toggle { position: absolute; top: 12px; right: -36px; width: 32px; height: 32px; border: 1px solid var(--border-color); border-radius: 8px; background: var(--bg-card); cursor: pointer; display: grid; place-items: center; color: var(--text-tertiary); box-shadow: var(--shadow-card); }
.qa-sidebar__float-btn { position: fixed; top: 84px; left: 12px; z-index: 10; width: 36px; height: 36px; border: 1px solid var(--border-color); border-radius: 8px; background: var(--bg-card); cursor: pointer; display: grid; place-items: center; color: var(--text-tertiary); box-shadow: var(--shadow-card); }
/* Main */
.qa-main { flex: 1; min-width: 0; display: flex; flex-direction: column; overflow: hidden; background: var(--bg-page); }
.qa-alert { padding: var(--space-3) var(--space-4) 0; flex-shrink: 0; }
.chat-panel { flex: 1; overflow-y: auto; padding: var(--space-4) var(--space-6); }
.welcome { display: flex; flex-direction: column; align-items: center; justify-content: center; min-height: 420px; text-align: center; }
.welcome-icon { font-size: 48px; margin-bottom: var(--space-3); }
.welcome h2 { margin: 0 0 var(--space-2); font-size: 28px; font-weight: 700; }
.welcome p { margin: 0 0 var(--space-5); color: var(--text-secondary); font-size: 15px; }
.suggestions { display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; width: 100%; max-width: 660px; }
.suggestion { padding: 14px 16px; border: 1px solid var(--border-color); border-radius: 10px; background: var(--bg-card); color: var(--text-primary); font-size: 14px; cursor: pointer; transition: border-color 0.15s, color 0.15s, box-shadow 0.15s; }
.suggestion:hover:not(:disabled) { border-color: var(--brand); color: var(--brand); box-shadow: 0 2px 8px rgba(238,76,44,0.08); }
/* Messages */
.messages { display: flex; flex-direction: column; gap: 24px; padding-bottom: var(--space-4); }
.msg { display: flex; gap: 12px; align-items: flex-start; }
.msg.user { flex-direction: row-reverse; }
.msg__avatar { width: 36px; height: 36px; border-radius: 12px; flex-shrink: 0; display: grid; place-items: center; font-size: 13px; font-weight: 700; color: #fff; background: linear-gradient(135deg, var(--brand), #d94327); }
.msg.user .msg__avatar { background: linear-gradient(135deg, #6366f1, #5558e6); }
.msg__bubble { max-width: min(720px, 82%); padding: 16px 20px; border-radius: 16px; background: var(--bg-card); border: 1px solid var(--border-color); position: relative; }
.msg.user .msg__bubble { background: #f0f2f5; border-color: transparent; }
.msg__role { margin-bottom: 6px; font-size: 12px; font-weight: 700; color: var(--text-secondary); }
.msg__typing { display: flex; align-items: center; gap: 6px; padding: 4px 0; }
.msg__typing-dot { width: 7px; height: 7px; border-radius: 50%; background: var(--brand); animation: qa-typing 1.2s infinite ease-in-out; }
.msg__typing-dot:nth-child(2) { animation-delay: 0.15s; }
.msg__typing-dot:nth-child(3) { animation-delay: 0.3s; }
.msg__typing-text { font-size: 13px; color: var(--text-tertiary); margin-left: 6px; }
@keyframes qa-typing { 0%,80%,100% { transform:scale(0.6); opacity:0.4; } 40% { transform:scale(1); opacity:1; } }
.msg__content { line-height: 1.8; word-break: break-word; font-size: 15px; }
.msg__content--streaming { line-height: 1.8; word-break: break-word; font-size: 15px; }
.msg__content :deep(p) { margin: 0 0 10px; }
.msg__content :deep(p:last-child) { margin-bottom: 0; }
.msg__content :deep(ul), .msg__content :deep(ol) { margin: 4px 0 10px; padding-left: 20px; }
.msg__content :deep(li) { margin-bottom: 4px; }
.msg__content :deep(strong) { font-weight: 700; }
.msg__content :deep(code) { padding: 2px 6px; border-radius: 4px; background: #f1f3f5; font-size: 13px; }
.msg__content :deep(pre) { margin: 8px 0; padding: 12px 14px; border-radius: 8px; background: #1e293b; color: #e2e8f0; overflow-x: auto; }
.msg__content :deep(pre code) { padding: 0; background: none; color: inherit; }
.msg__content :deep(table) { width: 100%; border-collapse: collapse; margin: 8px 0; font-size: 13px; }
.msg__content :deep(th), .msg__content :deep(td) { padding: 8px 10px; border: 1px solid var(--border-color); text-align: left; }
.msg__content :deep(th) { background: var(--bg-soft); font-weight: 700; }
.msg__evidence { margin-top: 14px; padding-top: 12px; border-top: 1px solid var(--border-color); }
.msg__evidence-toggle { display: flex; align-items: center; gap: 6px; border: none; background: none; cursor: pointer; font-size: 12px; font-weight: 600; color: var(--text-secondary); padding: 4px 0; width: 100%; }
.msg__evidence-toggle:hover { color: var(--brand); }
.msg__evidence-arrow { transition: transform 0.2s; }
.msg__evidence-arrow.open { transform: rotate(180deg); }
.msg__evidence-body { margin-top: 8px; display: flex; flex-direction: column; gap: 8px; }
.msg__sources { display: flex; flex-direction: column; gap: 6px; }
.msg__source { padding: 10px 12px; border-radius: 8px; background: #f7f8fa; font-size: 13px; line-height: 1.5; }
.msg__source span { display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; color: var(--text-secondary); }
.msg__paths { display: flex; flex-wrap: wrap; gap: 6px; }
.msg__path-chip { padding: 5px 10px; border: 1px solid #bfdbfe; border-radius: 999px; background: #eff6ff; color: #1d4ed8; font-size: 12px; cursor: pointer; }
.msg__path-chip:hover { background: #dbeafe; }
.msg__copy { width: 28px; height: 28px; border: none; border-radius: 6px; background: transparent; color: var(--text-tertiary); cursor: pointer; display: grid; place-items: center; opacity: 0; transition: opacity 0.15s; flex-shrink: 0; margin-top: 4px; }
.msg:hover .msg__copy { opacity: 1; }
.msg__copy:hover { background: var(--bg-soft); color: var(--text-primary); }
/* Composer */
.composer { flex-shrink: 0; border-top: 1px solid var(--border-color); background: rgba(255,255,255,0.96); backdrop-filter: blur(12px); }
.composer-inner { max-width: 820px; margin: 0 auto; padding: 14px var(--space-6) 18px; }
.composer-row { display: flex; align-items: flex-end; gap: 10px; background: var(--bg-card); border: 1px solid var(--border-color); border-radius: 16px; padding: 8px 8px 8px 18px; transition: border-color 0.2s, box-shadow 0.2s; }
.composer-row:focus-within { border-color: var(--brand); box-shadow: 0 0 0 3px var(--brand-weak); }
.composer-input { flex: 1; border: none; outline: none; background: transparent; font-size: 15px; font-family: inherit; color: var(--text-primary); resize: none; min-height: 24px; max-height: 120px; line-height: 1.5; padding: 6px 0; }
.composer-input::placeholder { color: var(--text-tertiary); }
.composer-input:disabled { opacity: 0.5; }
.composer-btn { width: 40px; height: 40px; border: none; border-radius: 12px; background: var(--brand); color: #fff; cursor: pointer; display: grid; place-items: center; flex-shrink: 0; transition: background 0.15s, transform 0.15s, opacity 0.15s; }
.composer-btn:hover:not(:disabled) { background: var(--brand-hover); transform: scale(1.05); }
.composer-btn:active:not(:disabled) { transform: scale(0.95); }
.composer-btn:disabled { opacity: 0.4; cursor: not-allowed; }
.composer-btn__spinner { width: 16px; height: 16px; border: 2px solid rgba(255,255,255,0.3); border-top-color: #fff; border-radius: 50%; animation: composer-spin 0.6s linear infinite; }
@keyframes composer-spin { to { transform: rotate(360deg); } }

@media (max-width: 768px) {
  .qa-sidebar { width: 260px; }
  .chat-panel { padding: var(--space-3) var(--space-3); }
  .suggestions { grid-template-columns: 1fr; }
  .msg__bubble { max-width: 90%; }
  .composer-inner { padding: 10px var(--space-3) 14px; }
}
</style>
