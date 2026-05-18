<template>
  <PageScaffold title="系统健康检查" subtitle="快速确认前端、Spring Boot 和 FastAPI 服务是否可用。">
    <el-card class="ui-card" shadow="never">
      <template #header>
        <div class="ui-card__header">
          <span>服务状态</span>
          <el-button :loading="loading" @click="check">重新检查</el-button>
        </div>
      </template>

      <div class="health-grid">
        <div v-for="item in items" :key="item.name" class="health-card">
          <span>{{ item.name }}</span>
          <el-tag :type="item.ok ? 'success' : 'danger'">{{ item.ok ? "正常" : "异常" }}</el-tag>
          <small>{{ item.detail }}</small>
        </div>
      </div>
    </el-card>
  </PageScaffold>
</template>

<script setup lang="ts">
import { onMounted, ref } from "vue";
import { http } from "../api/http";
import PageScaffold from "../components/PageScaffold.vue";

const loading = ref(false);
const items = ref([
  { name: "前端", ok: true, detail: "Vite dev server" },
  { name: "Spring Boot", ok: false, detail: "等待检查" },
  { name: "FastAPI", ok: false, detail: "等待检查" },
]);

async function check() {
  loading.value = true;
  try {
    const [spring, ai] = await Promise.allSettled([http.get("/api/health"), http.get("/api/ai/health")]);
    items.value = [
      { name: "前端", ok: true, detail: "当前页面已加载" },
      { name: "Spring Boot", ok: spring.status === "fulfilled", detail: spring.status === "fulfilled" ? "后端在线" : "后端不可用" },
      { name: "FastAPI", ok: ai.status === "fulfilled", detail: ai.status === "fulfilled" ? "AI 服务在线" : "AI 服务不可用" },
    ];
  } finally {
    loading.value = false;
  }
}

onMounted(check);
</script>

<style scoped>
.health-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: var(--space-3);
}

.health-card {
  display: grid;
  gap: 8px;
  padding: var(--space-4);
  border: 1px solid var(--border-color);
  border-radius: var(--radius-md);
  background: var(--bg-soft);
}
</style>
