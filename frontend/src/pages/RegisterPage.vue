<template>
  <div class="auth-page">
    <el-card class="auth-card" shadow="never">
      <template #header>
        <div class="auth-head">
          <h1>用户注册</h1>
          <p>创建普通用户账号，用于体验问答、图谱探索、历史记录和反馈功能。</p>
        </div>
      </template>

      <el-form :model="form" label-position="top" @submit.prevent>
        <el-form-item label="邮箱">
          <el-input v-model="form.email" clearable placeholder="请输入邮箱" />
        </el-form-item>
        <el-form-item label="用户名">
          <el-input v-model="form.username" clearable placeholder="请输入用户名" />
        </el-form-item>
        <el-form-item label="密码">
          <el-input v-model="form.password" type="password" show-password placeholder="至少 8 位" />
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
          <el-button type="primary" :loading="loading" @click="register">注册并登录</el-button>
          <el-button @click="router.push('/login')">返回登录</el-button>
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
  username: "",
  password: "",
});

async function register() {
  loading.value = true;
  error.value = null;
  try {
    const resp = await http.post("/api/auth/register", form);
    auth.setSession(resp.data.token, "user");
    router.push("/guide");
  } catch (e: any) {
    error.value = e?.response?.data?.message ?? e?.message ?? "注册失败";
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
  width: min(480px, 100%);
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
