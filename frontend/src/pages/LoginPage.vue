<template>
  <div class="auth-page">
    <el-card class="auth-card" shadow="never">
      <template #header>
        <div class="auth-head">
          <h1>用户登录</h1>
          <p>登录后可以进行智能问答、图谱探索、查看问答历史和提交反馈。</p>
        </div>
      </template>

      <el-form :model="form" label-position="top" @submit.prevent>
        <el-form-item label="邮箱">
          <el-input v-model="form.email" clearable placeholder="请输入邮箱" autocomplete="off" />
        </el-form-item>
        <el-form-item label="密码">
          <el-input v-model="form.password" type="password" show-password placeholder="请输入密码" />
        </el-form-item>
        <el-alert
          v-if="error"
          :title="error"
          type="error"
          show-icon
          :closable="false"
          class="auth-error"
        />
        <div class="auth-actions">
          <el-button type="primary" :loading="loading" @click="login">登录</el-button>
          <el-button @click="router.push('/register')">注册账号</el-button>
          <el-button text @click="router.push('/admin/login')">管理员登录</el-button>
        </div>
      </el-form>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { reactive, ref } from "vue";
import { useRouter } from "vue-router";
import { http } from "../api/http";
import { useAuthStore } from "../stores/auth";

const router = useRouter();
const auth = useAuthStore();
const loading = ref(false);
const error = ref<string | null>(null);
const form = reactive({
  email: "",
  password: "",
});

async function login() {
  loading.value = true;
  error.value = null;
  try {
    const resp = await http.post("/api/auth/login", form);
    auth.setSession(resp.data.token, "user");
    router.push("/guide");
  } catch (e: any) {
    error.value = e?.response?.data?.message ?? e?.message ?? "登录失败";
  } finally {
    loading.value = false;
  }
}
</script>

<style scoped>
.auth-page {
  display: grid;
  min-height: calc(100vh - 120px);
  place-items: center;
}

.auth-card {
  width: min(460px, 100%);
  border-radius: var(--radius-lg);
}

.auth-head h1 {
  margin: 0 0 8px;
}

.auth-head p {
  margin: 0;
  color: var(--text-secondary);
  line-height: 1.6;
}

.auth-error {
  margin-bottom: var(--space-3);
}

.auth-actions {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-2);
}
</style>
