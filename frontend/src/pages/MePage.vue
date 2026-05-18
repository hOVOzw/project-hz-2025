<template>
  <PageScaffold :title="auth.token ? '个人中心' : '请先登录'" :subtitle="auth.token ? '' : '登录后查看账号信息和常用入口。'" single-column>
    <el-empty v-if="!auth.token" class="ui-empty" description="尚未登录">
      <el-button type="primary" @click="router.push('/login')">去登录</el-button>
    </el-empty>

    <template v-else>
      <!-- Profile header -->
      <div class="me-header">
        <label class="me-avatar" :class="auth.role === 'admin' ? 'me-avatar--admin' : ''" title="点击更换头像">
          <input type="file" accept="image/*" hidden @change="uploadAvatar" />
          <img v-if="avatarUrl" :src="avatarUrl" class="me-avatar__img" />
          <span v-else>{{ (accountName || '?')[0].toUpperCase() }}</span>
        </label>
        <div class="me-header__info">
          <h2>{{ accountName }}</h2>
          <div class="me-header__meta">
            <el-tag :type="auth.role === 'admin' ? 'warning' : 'info'" size="small">{{ roleLabel }}</el-tag>
            <span v-if="accountEmail">{{ accountEmail }}</span>
            <span v-if="(me?.principal as any)?.registrationTime">注册于 {{ (me?.principal as any).registrationTime }}</span>
            <span v-if="(me?.principal as any)?.lastLoginTime">最近登录 {{ (me?.principal as any).lastLoginTime }}</span>
          </div>
        </div>
        <div class="me-header__actions">
          <el-button size="small" @click="openEditProfile">编辑资料</el-button>
          <el-button size="small" @click="openChangePwd">修改密码</el-button>
          <el-button size="small" type="danger" text @click="logout">退出登录</el-button>
        </div>
      </div>

      <!-- Stats -->
      <div class="me-stats">
        <div class="me-stat">
          <span class="me-stat__icon">💬</span>
          <strong>{{ stats.questions }}</strong>
          <span>提问次数</span>
        </div>
        <div class="me-stat">
          <span class="me-stat__icon">📝</span>
          <strong>{{ stats.feedbacks }}</strong>
          <span>反馈数量</span>
        </div>
        <div class="me-stat">
          <span class="me-stat__icon">📅</span>
          <strong>{{ (me?.principal as any)?.lastLoginTime || '暂无' }}</strong>
          <span>最近登录</span>
        </div>
      </div>

      <!-- Quick actions -->
      <div class="me-section-title">快捷入口</div>
      <div class="me-shortcuts">
        <div v-for="item in shortcuts" :key="item.path" class="me-shortcut" @click="router.push(item.path)">
          <span class="me-shortcut__icon">{{ item.icon }}</span>
          <strong>{{ item.title }}</strong>
          <p>{{ item.desc }}</p>
        </div>
      </div>
    </template>

    <!-- Edit Profile Dialog -->
    <el-dialog v-model="editDialog" title="编辑资料" width="400px">
      <el-form label-width="80px">
        <el-form-item label="用户名">
          <el-input v-model="editForm.username" placeholder="输入新的用户名" maxlength="50" />
        </el-form-item>
        <el-form-item v-if="isUser" label="邮箱">
          <el-input v-model="editForm.email" placeholder="user@example.com" maxlength="100" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="editDialog = false">取消</el-button>
        <el-button type="primary" :loading="editing" @click="saveProfile">保存</el-button>
      </template>
    </el-dialog>

    <!-- Change Password Dialog -->
    <el-dialog v-model="pwdDialog" title="修改密码" width="380px">
      <el-form label-width="80px">
        <el-form-item label="旧密码">
          <el-input v-model="pwdForm.oldPassword" type="password" show-password />
        </el-form-item>
        <el-form-item label="新密码">
          <el-input v-model="pwdForm.newPassword" type="password" show-password placeholder="至少6位" />
        </el-form-item>
        <el-form-item label="确认密码">
          <el-input v-model="pwdForm.confirm" type="password" show-password placeholder="再次输入新密码" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="pwdDialog = false">取消</el-button>
        <el-button type="primary" :loading="editing" @click="savePassword">确认修改</el-button>
      </template>
    </el-dialog>
  </PageScaffold>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from "vue";
import { useRouter } from "vue-router";
import { ElMessage } from "element-plus";
import { http } from "../api/http";
import { useAuthStore } from "../stores/auth";
import PageScaffold from "../components/PageScaffold.vue";

const router = useRouter();
const auth = useAuthStore();
const loading = ref(false);
const me = ref<any>(null);
const stats = reactive({ questions: 0, feedbacks: 0 });
const avatarUrl = ref("");

const roleLabel = computed(() => (auth.role === "admin" ? "管理员" : "普通用户"));
const accountName = computed(() => {
  const p = me.value?.principal as any;
  return p?.username || p?.email || "用户";
});
const accountEmail = computed(() => (me.value?.principal as any)?.email || "");
const isUser = computed(() => auth.role === "user");

const shortcuts = computed(() =>
  auth.role === "admin"
    ? [
        { icon: "📁", title: "知识库管理", desc: "上传文档，构建索引与图谱", path: "/admin/docs" },
        { icon: "🔗", title: "图谱展示", desc: "查询实体关系", path: "/admin/graph" },
        { icon: "💬", title: "反馈中心", desc: "处理用户反馈", path: "/admin/feedback" },
        { icon: "👥", title: "用户管理", desc: "管理用户账号", path: "/admin/users" },
      ]
    : [
        { icon: "💬", title: "智能问答", desc: "AI 知识库问答", path: "/guide" },
        { icon: "🔗", title: "图谱探索", desc: "探索文化关联", path: "/explore" },
        { icon: "📋", title: "问答历史", desc: "回顾历史对话", path: "/history" },
        { icon: "📝", title: "问题反馈", desc: "提交意见与问题", path: "/feedback" },
      ],
);

function fmtDate(iso: string | undefined) {
  if (!iso) return "";
  const d = new Date(iso);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}

const editing = ref(false);
const editDialog = ref(false);
const pwdDialog = ref(false);
const editForm = reactive({ username: "", email: "" });
const pwdForm = reactive({ oldPassword: "", newPassword: "", confirm: "" });

function openEditProfile() {
  const u = (me.value?.principal as any);
  editForm.username = u?.username || "";
  editForm.email = u?.email || "";
  editDialog.value = true;
}

function openChangePwd() {
  pwdForm.oldPassword = "";
  pwdForm.newPassword = "";
  pwdForm.confirm = "";
  pwdDialog.value = true;
}

async function saveProfile() {
  if (!editForm.username.trim()) { ElMessage.warning("用户名不能为空"); return; }
  editing.value = true;
  try {
    await http.post("/api/auth/profile", { username: editForm.username.trim(), email: editForm.email.trim() || null });
    ElMessage.success("已保存");
    editDialog.value = false;
    await loadMe();
  } catch (e: any) { ElMessage.error(e?.response?.data?.message || "保存失败"); }
  finally { editing.value = false; }
}

async function savePassword() {
  if (!pwdForm.oldPassword || !pwdForm.newPassword) { ElMessage.warning("请填写密码"); return; }
  if (pwdForm.newPassword !== pwdForm.confirm) { ElMessage.warning("两次密码不一致"); return; }
  if (pwdForm.newPassword.length < 6) { ElMessage.warning("密码至少6位"); return; }
  editing.value = true;
  try {
    const path = `/api/auth/change-password`;
    await http.post(path, { oldPassword: pwdForm.oldPassword, newPassword: pwdForm.newPassword });
    ElMessage.success("密码已修改，请重新登录");
    pwdDialog.value = false;
    auth.clear();
    router.push("/login");
  } catch (e: any) { ElMessage.error(e?.response?.data?.message || "修改失败"); }
  finally { editing.value = false; }
}

function logout() {
  auth.clear();
  router.push("/home");
  ElMessage.success("已退出");
}

async function uploadAvatar(e: Event) {
  const file = (e.target as HTMLInputElement).files?.[0];
  if (!file) return;
  if (file.size > 2 * 1024 * 1024) { ElMessage.warning("图片不能超过2MB"); return; }
  const fd = new FormData(); fd.append("file", file);
  try {
    const resp = await http.post("/api/auth/avatar", fd, { headers: { "Content-Type": "multipart/form-data" } });
    avatarUrl.value = resp.data.avatarUrl;
    ElMessage.success("头像已更新");
  } catch { ElMessage.error("上传失败"); }
}

async function loadMe() {
  if (!auth.token) return;
  loading.value = true;
  try {
    const resp = await http.get("/api/auth/me");
    me.value = resp.data;
    avatarUrl.value = resp.data?.principal?.avatarUrl || "";
  } finally { loading.value = false; }
}

async function loadStats() {
  if (auth.role !== "user") return;
  try {
    const [qa, fb] = await Promise.allSettled([
      http.get("/api/qa/sessions", { params: { limit: 100 } }),
      http.get("/api/feedback/stats"),
    ]);
    if (qa.status === "fulfilled") stats.questions = Array.isArray(qa.value.data) ? qa.value.data.length : 0;
    if (fb.status === "fulfilled") stats.feedbacks = fb.value.data?.total || 0;
  } catch { /* ignore */ }
}

onMounted(() => { loadMe(); loadStats(); });
</script>

<style scoped>
/* Header */
.me-header {
  display: flex; align-items: center; gap: var(--space-4);
  background: var(--bg-card); border: 1px solid var(--border-color);
  border-radius: 16px; padding: var(--space-5); margin-bottom: var(--space-5);
}
.me-avatar {
  width: 60px; height: 60px; border-radius: 18px;
  background: linear-gradient(135deg, var(--brand), #d94327);
  color: #fff; font-size: 26px; font-weight: 800;
  display: grid; place-items: center; flex-shrink: 0; position: relative;
  cursor: pointer; overflow: hidden; transition: opacity 0.2s;
}
.me-avatar:hover { opacity: 0.85; }
.me-avatar--admin { background: linear-gradient(135deg, #f59e0b, #d97706); }
.me-avatar__img { width: 100%; height: 100%; object-fit: cover; position: absolute; inset: 0; }
.me-header__info { flex: 1; min-width: 0; }
.me-header__info h2 { margin: 0 0 6px; font-size: 22px; font-weight: 700; }
.me-header__meta { display: flex; align-items: center; gap: 10px; flex-wrap: wrap; font-size: 13px; color: var(--text-tertiary); }

/* Stats */
.me-stats { display: grid; grid-template-columns: repeat(3, 1fr); gap: var(--space-4); margin-bottom: var(--space-5); }
.me-stat {
  display: flex; flex-direction: column; align-items: center; gap: 6px;
  background: var(--bg-card); border: 1px solid var(--border-color);
  border-radius: 14px; padding: var(--space-4);
}
.me-stat__icon { font-size: 24px; line-height: 1; }
.me-stat strong { font-size: 24px; font-weight: 800; color: var(--text-primary); }
.me-stat span { font-size: 13px; color: var(--text-tertiary); }

/* Section title */
.me-section-title { font-size: 16px; font-weight: 700; margin-bottom: var(--space-4); }

/* Shortcuts */
.me-shortcuts { display: grid; grid-template-columns: repeat(4, 1fr); gap: var(--space-4); }
.me-shortcut {
  background: var(--bg-card); border: 1px solid var(--border-color);
  border-radius: 14px; padding: var(--space-4); cursor: pointer;
  transition: transform 0.2s, box-shadow 0.2s, border-color 0.2s;
  display: flex; flex-direction: column; gap: var(--space-2);
}
.me-shortcut:hover { transform: translateY(-3px); box-shadow: var(--shadow-hover); border-color: var(--brand-weak); }
.me-shortcut__icon { font-size: 28px; line-height: 1; }
.me-shortcut strong { font-size: 15px; }
.me-shortcut p { margin: 0; font-size: 12px; color: var(--text-secondary); line-height: 1.4; }

@media (max-width: 700px) {
  .me-shortcuts { grid-template-columns: repeat(2, 1fr); }
  .me-stats { grid-template-columns: 1fr; }
  .me-header { flex-wrap: wrap; }
}
</style>
