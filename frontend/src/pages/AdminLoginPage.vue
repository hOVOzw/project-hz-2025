<template>
  <div class="auth-page auth-page--admin">
    <el-card class="auth-card" shadow="never">
      <template #header>
        <div class="auth-head">
          <h1>管理员登录</h1>
          <p>进入后台管理知识库、图谱管理、反馈处理、敏感词和操作日志。</p>
        </div>
      </template>

      <el-form :model="form" label-position="top" @submit.prevent>
        <el-form-item label="管理员账号">
          <el-input v-model="form.username" clearable placeholder="请输入管理员账号" />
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
          <el-button type="primary" :loading="loading" @click="login">登录后台</el-button>
          <el-button @click="router.push('/login')">用户登录</el-button>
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
  username: "admin",
  password: "",
});

async function login() {
  loading.value = true;
  error.value = null;
  try {
    const resp = await http.post("/api/auth/admin/login", form);
    auth.setSession(resp.data.token, "admin");
    router.push("/admin");
  } catch (e: any) {
    error.value = e?.response?.data?.message ?? e?.message ?? "管理员登录失败";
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
