<template>
  <PageScaffold title="敏感词配置" subtitle="维护问答安全过滤词和替换内容。">
    <template #notice>
      <el-alert v-if="auth.role !== 'admin'" title="请先使用管理员账号登录。" type="warning" :closable="false" class="mt-2 ui-feedback" />
    </template>

    <div class="ui-stack">
      <el-card class="ui-card" shadow="never">
        <template #header>
          <div class="ui-card__header">
            <span>配置概览</span>
            <el-button size="small" :loading="listLoading" :disabled="auth.role !== 'admin'" @click="loadList">刷新</el-button>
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

      <el-card class="ui-card" shadow="never">
        <template #header>
          <div class="ui-card__header">
            <span>新增敏感词</span>
          </div>
        </template>
        <el-form :model="addForm" class="ui-form-grid" @submit.prevent>
          <el-form-item label="敏感词">
            <el-input v-model="addForm.word" placeholder="输入敏感词" />
          </el-form-item>
          <el-form-item label="替换词">
            <el-input v-model="addForm.replaceWord" placeholder="***" />
          </el-form-item>
          <el-form-item>
            <el-button type="primary" :disabled="auth.role !== 'admin'" :loading="adding" @click="addWord">新增</el-button>
          </el-form-item>
        </el-form>
        <el-alert v-if="error" :title="error" type="error" show-icon :closable="false" class="ui-feedback" />
      </el-card>

      <el-card class="ui-card ui-table" shadow="never">
        <template #header>
          <div class="ui-card__header table-header">
            <span>敏感词列表</span>
            <div class="table-tools">
              <el-input v-model="filters.keyword" clearable placeholder="搜索敏感词" style="width: 220px" />
              <el-select v-model="filters.enabled" clearable placeholder="全部状态" style="width: 150px">
                <el-option label="启用" :value="1" />
                <el-option label="停用" :value="0" />
              </el-select>
              <el-tag type="info">{{ pagedList.length }}/{{ filteredList.length }}</el-tag>
            </div>
          </div>
        </template>

        <el-table :data="pagedList" size="small" :loading="listLoading" stripe @row-click="pick">
          <el-table-column prop="wordId" label="ID" width="80" />
          <el-table-column prop="word" label="敏感词" min-width="160" />
          <el-table-column prop="replaceWord" label="替换词" min-width="130" />
          <el-table-column label="状态" width="110">
            <template #default="{ row }">
              <el-tag :type="row.isEnabled === 1 ? 'success' : 'info'">{{ row.isEnabled === 1 ? "启用" : "停用" }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column prop="updateTime" label="更新时间" min-width="170" />
          <el-table-column label="操作" width="150">
            <template #default="{ row }">
              <el-button link type="primary" @click.stop="quickToggle(row)">{{ row.isEnabled === 1 ? "停用" : "启用" }}</el-button>
              <el-button link type="danger" @click.stop="removeWord(row)">删除</el-button>
            </template>
          </el-table-column>
          <template #empty>
            <el-empty class="ui-empty" description="暂无敏感词" />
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
            <span>编辑敏感词 #{{ selected.wordId }}</span>
            <el-tag :type="selected.isEnabled === 1 ? 'success' : 'info'">{{ selected.isEnabled === 1 ? "启用" : "停用" }}</el-tag>
          </div>
        </template>
        <el-form :model="editForm" class="ui-form-grid ui-form-grid--single" @submit.prevent>
          <el-form-item label="敏感词">
            <el-input v-model="editForm.word" />
          </el-form-item>
          <el-form-item label="替换词">
            <el-input v-model="editForm.replaceWord" />
          </el-form-item>
          <el-form-item label="启用状态">
            <el-switch v-model="editForm.enabled" />
          </el-form-item>
          <el-form-item>
            <div class="ui-inline-row">
              <el-button type="primary" :loading="updating" @click="updateWord">保存</el-button>
              <el-button @click="resetEditForm">重置</el-button>
            </div>
          </el-form-item>
        </el-form>
      </el-card>
      <el-card v-else class="ui-card" shadow="never">
        <el-empty class="ui-empty" description="请选择一条敏感词记录" />
      </el-card>
    </template>
  </PageScaffold>
</template>

<script setup lang="ts">
import { computed, reactive, ref, watch } from "vue";
import { ElMessage, ElMessageBox } from "element-plus";
import { http } from "../api/http";
import { useAuthStore } from "../stores/auth";
import PageScaffold from "../components/PageScaffold.vue";

const auth = useAuthStore();
const pageSize = 8;

type SensitiveWordItem = {
  wordId: number;
  word: string;
  replaceWord: string;
  isEnabled: number;
  createTime: string;
  updateTime: string;
};

const addForm = reactive({ word: "", replaceWord: "***" });
const editForm = reactive({ wordId: 0, word: "", replaceWord: "***", enabled: true });
const filters = reactive<{ keyword: string; enabled: number | null }>({ keyword: "", enabled: null });
const list = ref<SensitiveWordItem[]>([]);
const selected = ref<SensitiveWordItem | null>(null);
const adding = ref(false);
const updating = ref(false);
const listLoading = ref(false);
const error = ref<string | null>(null);
const page = ref(1);

const filteredList = computed(() =>
  list.value.filter((item) => {
    const keyword = filters.keyword.trim();
    return (!keyword || item.word?.includes(keyword)) && (filters.enabled == null || Number(item.isEnabled) === filters.enabled);
  }),
);
const pagedList = computed(() => filteredList.value.slice((page.value - 1) * pageSize, page.value * pageSize));
const summaryCards = computed(() => [
  { label: "总词条", value: list.value.length, subtitle: "当前已配置词条", tone: "stat-card--info" },
  { label: "启用中", value: list.value.filter((item) => item.isEnabled === 1).length, subtitle: "会参与问答过滤", tone: "stat-card--success" },
  { label: "已停用", value: list.value.filter((item) => item.isEnabled === 0).length, subtitle: "暂不参与过滤", tone: "stat-card--warning" },
]);

watch(
  () => `${filters.keyword}|${filters.enabled}|${filteredList.value.length}`,
  () => {
    page.value = 1;
    if (selected.value && !filteredList.value.some((item) => item.wordId === selected.value?.wordId)) {
      selected.value = filteredList.value[0] ?? null;
    }
  },
);

function pick(item: SensitiveWordItem) {
  selected.value = item;
  editForm.wordId = item.wordId;
  editForm.word = item.word;
  editForm.replaceWord = item.replaceWord;
  editForm.enabled = item.isEnabled === 1;
}

function resetEditForm() {
  if (selected.value) pick(selected.value);
}

async function loadList() {
  if (auth.role !== "admin") return;
  listLoading.value = true;
  error.value = null;
  try {
    const resp = await http.get("/api/admin/sensitive/list", { params: { limit: 200 } });
    list.value = Array.isArray(resp.data) ? resp.data : [];
    if (!selected.value && list.value.length > 0) pick(list.value[0]);
  } catch (e: any) {
    error.value = e?.response?.data?.message ?? e?.message ?? "加载敏感词失败";
  } finally {
    listLoading.value = false;
  }
}

async function addWord() {
  if (!addForm.word.trim()) {
    error.value = "请输入敏感词";
    return;
  }
  adding.value = true;
  error.value = null;
  try {
    await http.post("/api/admin/sensitive/add", { word: addForm.word.trim(), replaceWord: addForm.replaceWord || "***" });
    addForm.word = "";
    addForm.replaceWord = "***";
    await loadList();
    ElMessage.success("新增成功");
  } catch (e: any) {
    error.value = e?.response?.data?.message ?? e?.message ?? "新增敏感词失败";
  } finally {
    adding.value = false;
  }
}

async function updateWord() {
  if (!selected.value) return;
  updating.value = true;
  error.value = null;
  try {
    await http.post("/api/admin/sensitive/update", {
      wordId: editForm.wordId,
      word: editForm.word,
      replaceWord: editForm.replaceWord,
      enabled: editForm.enabled,
    });
    await loadList();
    const refreshed = list.value.find((item) => item.wordId === editForm.wordId);
    if (refreshed) pick(refreshed);
    ElMessage.success("保存成功");
  } catch (e: any) {
    error.value = e?.response?.data?.message ?? e?.message ?? "保存敏感词失败";
  } finally {
    updating.value = false;
  }
}

async function quickToggle(row: SensitiveWordItem) {
  try {
    await http.post("/api/admin/sensitive/update", {
      wordId: row.wordId,
      word: row.word,
      replaceWord: row.replaceWord,
      enabled: row.isEnabled !== 1,
    });
    await loadList();
  } catch (e: any) {
    error.value = e?.response?.data?.message ?? e?.message ?? "切换状态失败";
  }
}

async function removeWord(row: SensitiveWordItem) {
  const confirmed = await ElMessageBox.confirm(`确认删除敏感词“${row.word}”？`, "删除确认", {
    confirmButtonText: "删除",
    cancelButtonText: "取消",
    type: "warning",
  })
    .then(() => true)
    .catch(() => false);
  if (!confirmed) return;

  try {
    await http.post("/api/admin/sensitive/delete", { wordId: row.wordId });
    if (selected.value?.wordId === row.wordId) selected.value = null;
    await loadList();
    ElMessage.success("删除成功");
  } catch (e: any) {
    error.value = e?.response?.data?.message ?? e?.message ?? "删除敏感词失败";
  }
}

loadList();
</script>

<style scoped>
.stats-grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: var(--space-3);
}

.stat-card {
  display: grid;
  gap: 6px;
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

.stat-card small {
  color: var(--text-secondary);
}

.stat-card--info {
  background: var(--info-soft);
}

.stat-card--success {
  background: var(--success-soft);
}

.stat-card--warning {
  background: var(--warning-soft);
}

.table-header,
.table-tools {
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
</style>
