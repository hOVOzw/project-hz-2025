<template>
  <PageScaffold title="用户管理" subtitle="创建、编辑、禁用用户，管理账户信息与权限。" single-column>
    <template #notice>
      <el-alert v-if="auth.role !== 'admin'" title="请先使用管理员账号登录。" type="warning" :closable="false" show-icon />
    </template>

    <!-- Stats row -->
    <div class="users-stats">
      <div class="users-stat">
        <span class="users-stat__icon">👥</span>
        <div class="users-stat__body"><strong>{{ stats.totalUsers }}</strong><span>用户总数</span></div>
      </div>
      <div class="users-stat">
        <span class="users-stat__icon">🆕</span>
        <div class="users-stat__body"><strong>{{ stats.newToday }}</strong><span>今日新增</span></div>
      </div>
      <div class="users-stat">
        <span class="users-stat__icon">🚫</span>
        <div class="users-stat__body"><strong>{{ stats.frozenCount }}</strong><span>已禁用</span></div>
      </div>
    </div>

    <!-- Toolbar -->
    <div v-if="userTab === 'user'" class="users-toolbar">
      <el-input v-model="keyword" placeholder="搜索邮箱或用户名..." clearable :prefix-icon="Search" class="users-search" @keyup.enter="doSearch" @clear="doSearch" />
      <el-select v-model="statusFilter" placeholder="状态" clearable class="users-filter" @change="doSearch">
        <el-option label="正常" value="active" />
        <el-option label="已禁用" value="frozen" />
      </el-select>
      <el-button type="primary" @click="doSearch">搜索</el-button>
      <el-button type="primary" plain :icon="Plus" @click="openCreate">新建用户</el-button>
    </div>

    <!-- Tab switcher -->
    <div style="margin-bottom: 12px;">
      <el-segmented v-model="userTab" :options="tabOptions" size="default" />
    </div>

    <!-- User Table -->
    <div v-if="userTab === 'user'">
    <el-card shadow="never" class="users-card">
      <el-table :data="users" size="medium" stripe v-loading="loading">
        <el-table-column prop="userId" label="ID" width="70" />
        <el-table-column prop="username" label="用户名" min-width="100" />
        <el-table-column prop="email" label="邮箱" min-width="180" />
        <el-table-column label="身份" width="80">
          <template #default>
            <el-tag type="info" size="small">用户</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="注册时间" width="150">
          <template #default="{ row }">{{ fmt(row.registrationTime) }}</template>
        </el-table-column>
        <el-table-column label="最后登录" width="140">
          <template #default="{ row }">{{ row.lastLoginTime ? fmt(row.lastLoginTime) : '未登录' }}</template>
        </el-table-column>
        <el-table-column label="状态" width="90">
          <template #default="{ row }">
            <el-tag :type="row.isFrozen ? 'danger' : 'success'" size="small">{{ row.isFrozen ? '已禁用' : '正常' }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="220" fixed="right">
          <template #default="{ row }">
            <el-button size="small" @click="openEdit(row)">编辑</el-button>
            <el-button size="small" :type="row.isFrozen ? 'success' : 'warning'" @click="toggleFreeze(row)">{{ row.isFrozen ? '启用' : '禁用' }}</el-button>
            <el-button size="small" type="danger" @click="confirmDelete(row)">删除</el-button>
          </template>
        </el-table-column>
        <template #empty><el-empty description="暂无用户" /></template>
      </el-table>

      <div class="users-pager" v-if="total > 0">
        <el-pagination v-model:current-page="page" :page-size="size" :total="total" layout="prev, pager, next, total" @current-change="doSearch" />
      </div>
    </el-card>

    <!-- Create/Edit Dialog -->
    <el-dialog v-model="dialogVisible" :title="editingUser ? '编辑用户' : '新建用户'" width="440px" destroy-on-close>
      <el-form :model="form" label-width="80px" @submit.prevent="submitForm">
        <el-form-item label="用户名">
          <el-input v-model="form.username" placeholder="用户显示名称" />
        </el-form-item>
        <el-form-item label="邮箱">
          <el-input v-model="form.email" placeholder="user@example.com" />
        </el-form-item>
        <el-form-item v-if="!editingUser" label="密码">
          <el-input v-model="form.password" type="password" placeholder="至少6位" show-password />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="submitting" @click="submitForm">{{ editingUser ? '保存' : '创建' }}</el-button>
        <el-button v-if="editingUser" type="warning" @click="dialogVisible = false; openResetPwd()">重置密码</el-button>
      </template>
    </el-dialog>

    <!-- Reset Password Dialog -->
    <el-dialog v-model="pwdDialogVisible" title="重置密码" width="380px">
      <el-form label-width="80px">
        <el-form-item label="新密码">
          <el-input v-model="newPassword" type="password" placeholder="至少6位" show-password />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="pwdDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="submitting" @click="doResetPwd">确认重置</el-button>
      </template>
    </el-dialog>
    </div>
    <!-- Admin management section -->
    <div v-if="userTab === 'admin'" style="margin-top: var(--space-4);">
      <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:12px;">
        <span style="font-weight:600;">管理员列表</span>
        <el-button v-if="isSuperAdmin" type="primary" size="small" @click="showAddAdmin = true">新增管理员</el-button>
      </div>
      <el-table :data="admins" size="medium" stripe v-loading="adminLoading">
        <el-table-column prop="adminId" label="ID" width="70" />
        <el-table-column prop="username" label="用户名" min-width="120" />
        <el-table-column label="角色" width="120">
          <template #default="{ row }">
            <el-tag :type="row.role >= 99 ? 'danger' : 'primary'" size="small">{{ row.role >= 99 ? '超级管理员' : '普通管理员' }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="createTime" label="创建时间" width="160" />
        <el-table-column label="操作" width="100" fixed="right">
          <template #default="{ row }">
            <el-popconfirm v-if="isSuperAdmin && row.role < 99" title="确定删除？" @confirm="deleteAdmin(row.adminId)">
              <template #reference><el-button link type="danger" size="small">删除</el-button></template>
            </el-popconfirm>
          </template>
        </el-table-column>
        <template #empty><el-empty description="暂无管理员" /></template>
      </el-table>

      <el-dialog v-model="showAddAdmin" title="新增管理员" width="400px">
        <el-form :model="adminForm" label-position="top">
          <el-form-item label="用户名"><el-input v-model="adminForm.username" placeholder="管理员账号" /></el-form-item>
          <el-form-item label="密码"><el-input v-model="adminForm.password" type="password" show-password placeholder="至少6位" /></el-form-item>
          <el-form-item label="角色">
            <el-radio-group v-model="adminForm.role">
              <el-radio :value="1">普通管理员</el-radio>
              <el-radio :value="99">超级管理员</el-radio>
            </el-radio-group>
          </el-form-item>
        </el-form>
        <template #footer>
          <el-button @click="showAddAdmin = false">取消</el-button>
          <el-button type="primary" :loading="adminSaving" @click="createAdmin">确定</el-button>
        </template>
      </el-dialog>
    </div>
  </PageScaffold>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from "vue";
import { ElMessage, ElMessageBox } from "element-plus";
import { Plus, Search } from "@element-plus/icons-vue";
import { http } from "../api/http";
import { useAuthStore } from "../stores/auth";
import PageScaffold from "../components/PageScaffold.vue";

const auth = useAuthStore();
const users = ref<any[]>([]);
const loading = ref(false);
const submitting = ref(false);

// Admin management
const userTab = ref('user');
const tabOptions = [{label:'用户管理',value:'user'},{label:'管理员',value:'admin'}];
const isSuperAdmin = ref(false);
const admins = ref<any[]>([]);
const adminLoading = ref(false);
const showAddAdmin = ref(false);
const adminSaving = ref(false);
const adminForm = reactive({username:'',password:'',role:1});
const keyword = ref("");
const statusFilter = ref("");
const page = ref(1);
const size = 15;
const total = ref(0);
const dialogVisible = ref(false);
const pwdDialogVisible = ref(false);
const editingUser = ref<any>(null);
const newPassword = ref("");

const stats = reactive({ totalUsers: 0, newToday: 0, frozenCount: 0 });

const form = reactive({ username: "", email: "", password: "" });

const frozenCount = computed(() => users.value.filter(u => u.isFrozen).length);

function fmt(iso: string) {
  if (!iso) return "-";
  const d = new Date(iso);
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())} ${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

async function doSearch() {
  if (auth.role !== "admin") return;
  loading.value = true;
  try {
    const resp = await http.get("/api/admin/user/search", { params: { keyword: keyword.value.trim(), page: page.value, size } });
    let rows = resp.data.rows || [];
    if (statusFilter.value === "active") rows = rows.filter((u: any) => !u.isFrozen);
    if (statusFilter.value === "frozen") rows = rows.filter((u: any) => u.isFrozen);
    users.value = rows;
    total.value = resp.data.total || 0;
    stats.totalUsers = resp.data.total || 0;
    stats.frozenCount = rows.filter((u: any) => u.isFrozen).length;
  } catch { ElMessage.error("加载用户列表失败"); }
  finally { loading.value = false; }
}

async function loadStats() {
  try {
    const resp = await http.get("/api/admin/user/stats");
    stats.totalUsers = resp.data.totalUsers || 0;
    stats.newToday = resp.data.newToday || 0;
  } catch { /* ignore */ }
}

function openCreate() {
  editingUser.value = null;
  form.username = "";
  form.email = "";
  form.password = "";
  dialogVisible.value = true;
}

function openEdit(row: any) {
  editingUser.value = row;
  form.username = row.username || "";
  form.email = row.email || "";
  form.password = "";
  dialogVisible.value = true;
}

function openResetPwd() {
  newPassword.value = "";
  pwdDialogVisible.value = true;
}

async function submitForm() {
  if (!form.username.trim() || !form.email.trim()) { ElMessage.warning("用户名和邮箱必填"); return; }
  if (!editingUser.value && !form.password) { ElMessage.warning("密码必填"); return; }
  submitting.value = true;
  try {
    if (editingUser.value) {
      await http.post(`/api/admin/user/${editingUser.value.userId}/update`, { username: form.username.trim(), email: form.email.trim() });
      ElMessage.success("已保存");
    } else {
      await http.post("/api/admin/user/create", { username: form.username.trim(), email: form.email.trim(), password: form.password });
      ElMessage.success("已创建");
    }
    dialogVisible.value = false;
    doSearch();
  } catch (e: any) { ElMessage.error(e?.response?.data?.message || "操作失败"); }
  finally { submitting.value = false; }
}

async function doResetPwd() {
  if (!newPassword.value || !editingUser.value) return;
  submitting.value = true;
  try {
    await http.post(`/api/admin/user/${editingUser.value.userId}/password`, { password: newPassword.value });
    ElMessage.success("密码已重置");
    pwdDialogVisible.value = false;
  } catch { ElMessage.error("重置失败"); }
  finally { submitting.value = false; }
}

async function toggleFreeze(row: any) {
  const action = row.isFrozen ? "启用" : "禁用";
  try {
    await ElMessageBox.confirm(`确定${action}用户 ${row.email}？`, `确认${action}`, { type: "warning" });
    await http.post("/api/admin/user/freeze", { userId: row.userId, isFrozen: row.isFrozen ? 0 : 1 });
    row.isFrozen = row.isFrozen ? 0 : 1;
    ElMessage.success(`已${action}`);
  } catch { /* cancelled */ }
}

async function confirmDelete(row: any) {
  try {
    await ElMessageBox.confirm(`确定删除用户 ${row.email}？此操作不可恢复。`, "确认删除", { type: "error", confirmButtonText: "删除" });
    await http.post("/api/admin/user/delete", { userId: row.userId });
    users.value = users.value.filter(u => u.userId !== row.userId);
    ElMessage.success("已删除");
  } catch { /* cancelled */ }
}

async function loadAdmins() {
  adminLoading.value = true;
  try { const r = await http.post("/api/admin/user/admins/list"); admins.value = Array.isArray(r.data) ? r.data : []; isSuperAdmin.value = true; }
  catch { admins.value = []; isSuperAdmin.value = false; }
  finally { adminLoading.value = false; }
}
async function createAdmin() {
  if (!adminForm.username || !adminForm.password) return;
  adminSaving.value = true;
  try { await http.post("/api/admin/user/admins/create", adminForm); ElMessage.success("已创建"); showAddAdmin.value = false; adminForm.username = ''; adminForm.password = ''; await loadAdmins(); }
  catch (e: any) { ElMessage.error(e?.response?.data?.message ?? "创建失败"); }
  finally { adminSaving.value = false; }
}
async function deleteAdmin(id: number) {
  try { await http.post("/api/admin/user/admins/delete", {adminId: id}); ElMessage.success("已删除"); await loadAdmins(); }
  catch (e: any) { ElMessage.error(e?.response?.data?.message ?? "删除失败"); }
}

onMounted(() => { doSearch(); loadStats(); loadAdmins(); });
</script>

<style scoped>
.users-stats { display: grid; grid-template-columns: repeat(3, 1fr); gap: var(--space-4); margin-bottom: var(--space-5); }
.users-stat {
  display: flex; align-items: center; gap: var(--space-4);
  background: var(--bg-card); border: 1px solid var(--border-color);
  border-radius: 14px; padding: var(--space-4) var(--space-5);
}
.users-stat__icon { font-size: 28px; line-height: 1; }
.users-stat__body { display: flex; flex-direction: column; gap: 2px; }
.users-stat__body strong { font-size: 28px; font-weight: 800; color: var(--text-primary); line-height: 1.1; }
.users-stat__body span { font-size: 13px; color: var(--text-tertiary); }

.users-toolbar { display: flex; gap: 10px; margin-bottom: var(--space-4); flex-wrap: wrap; align-items: center; }
.users-search { max-width: 300px; }
.users-filter { width: 120px; }

.users-card { border: 1px solid var(--border-color); border-radius: var(--radius-md); }
.users-pager { display: flex; justify-content: center; padding-top: var(--space-4); }
.w-full { width: 100%; }
</style>
