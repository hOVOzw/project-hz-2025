<template>
  <PageScaffold
    title="知识库管理"
    subtitle="上传文档、重建向量索引，并对已入库文档构建 Neo4j 知识图谱。"
    fluid
  >
    <template #notice>
      <el-alert
        v-if="auth.role !== 'admin'"
        title="请先使用管理员账号登录。"
        type="warning"
        :closable="false"
        class="mt-2 ui-feedback ui-feedback--warning"
      />
    </template>

    <div class="ui-stack">
      <el-card class="ui-card" shadow="never">
        <template #header>
          <div class="ui-card__header">
            <span>文档入库</span>
            <span class="ui-card__meta">PDF / Markdown / TXT / CSV / DOCX / XLSX</span>
          </div>
        </template>

        <el-upload
          class="upload-drop"
          drag
          multiple
          :auto-upload="false"
          :file-list="uploadFiles"
          accept=".pdf,.md,.markdown,.txt,.csv,.tsv,.json,.jsonl,.html,.htm,.docx,.xlsx"
          @change="onFileChange"
          @remove="onFileRemove"
        >
          <div class="upload-drop__main">拖入文件或点击选择</div>
          <div class="upload-drop__hint">上传后会自动进入 FastAPI 解析、分块和向量入库流程。</div>
        </el-upload>

        <div class="upload-actions">
          <el-input v-model="form.titlePrefix" clearable placeholder="批量标题前缀，可选" />
          <el-button
            type="primary"
            :loading="uploading"
            :disabled="auth.role !== 'admin' || !selectedFiles.length"
            @click="upload"
          >
            提交入库
          </el-button>
          <el-button :disabled="uploading" @click="resetUploadForm">清空</el-button>
        </div>

        <el-alert
          v-if="error"
          :title="error"
          type="error"
          show-icon
          :closable="false"
          class="mt-3 ui-feedback ui-feedback--error"
        />
      </el-card>

      <el-card class="ui-card" shadow="never">
        <template #header>
          <div class="ui-card__header">
            <span>文档列表</span>
            <div class="ui-card__actions">
              <el-segmented v-model="statusFilter" :options="DOCUMENT_STATUS_FILTERS" />
              <el-button :loading="listLoading || statsLoading" @click="refreshAll">刷新</el-button>
            </div>
          </div>
        </template>

        <div class="status-grid">
          <div v-for="item in statusCards" :key="item.label" class="status-card" :class="item.tone">
            <span>{{ item.label }}</span>
            <strong>{{ item.value }}</strong>
          </div>
        </div>

        <div v-if="selectedIds.size" class="batch-bar">
          <span>已选 <strong>{{ selectedIds.size }}</strong> 项</span>
          <el-button size="small" type="danger" :loading="batchDeleting" @click="batchDelete">批量删除</el-button>
          <el-button size="small" type="warning" :loading="batchRebuilding" @click="batchRebuild">批量重建索引</el-button>
          <el-button size="small" type="primary" :loading="batchGraphBuilding" @click="batchBuildGraph">批量构建图谱</el-button>
          <el-button size="small" @click="selectedIds.clear()">取消选择</el-button>
        </div>

        <el-table
          :data="pagedDocs"
          row-key="docId"
          stripe
          :loading="listLoading"
          class="doc-table"
          @row-click="selectDoc"
          @selection-change="onSelectionChange"
          ref="docTableRef"
        >
          <el-table-column type="selection" width="40" />
          <el-table-column prop="docId" label="文档 ID" width="96" />
          <el-table-column prop="title" label="标题" min-width="220" show-overflow-tooltip />
          <el-table-column label="状态" width="130">
            <template #default="{ row }">
              <el-tag :type="statusMeta(row.status).type">{{ statusMeta(row.status).label }}</el-tag>
            </template>
          </el-table-column>
          <el-table-column label="下一步" min-width="180">
            <template #default="{ row }">
              <el-tooltip :content="workflowAction(row.status).description" placement="top">
                <el-tag :type="statusMeta(row.status).type" effect="plain">{{ workflowAction(row.status).label }}</el-tag>
              </el-tooltip>
            </template>
          </el-table-column>
          <el-table-column prop="uploadTime" label="上传时间" min-width="170" />
          <el-table-column prop="errorMessage" label="错误信息" min-width="200" show-overflow-tooltip />
          <el-table-column label="操作" width="280" fixed="right">
            <template #default="{ row }">
              <el-button link type="warning" :loading="rebuildingId === row.docId" :disabled="!canRebuildIndex(row.status)" @click.stop="rebuild(row)">
                重建索引
              </el-button>
              <el-button
                link
                type="primary"
                :loading="graphBuildingId === row.docId"
                :disabled="!canBuildDocumentGraph(row.status)"
                @click.stop="buildGraph(row)"
              >
                构建图谱
              </el-button>
              <el-button link type="danger" :loading="deletingId === row.docId" @click.stop="remove(row)">
                删除
              </el-button>
            </template>
          </el-table-column>
          <template #empty>
            <el-empty class="ui-empty" description="暂无文档数据">
              <el-button size="small" @click="refreshAll">重新加载</el-button>
            </el-empty>
          </template>
        </el-table>

        <el-pagination
          v-if="filteredDocs.length > pageSize"
          class="table-pagination"
          background
          layout="prev, pager, next"
          :page-size="pageSize"
          :total="filteredDocs.length"
          :current-page="page"
          @current-change="page = $event"
        />
      </el-card>
    </div>

    <template #side>
      <div class="ui-stack">
        <el-card class="ui-card side-card" shadow="never">
          <template #header>
            <div class="ui-card__header">
              <span>索引统计</span>
              <el-button link type="primary" :loading="statsLoading" @click="loadIndexStats">刷新</el-button>
            </div>
          </template>

          <div class="metric-grid">
            <div class="metric-box">
              <span>文档</span>
              <strong>{{ indexStats?.document_count ?? "-" }}</strong>
            </div>
            <div class="metric-box">
              <span>分块</span>
              <strong>{{ indexStats?.chunk_count ?? "-" }}</strong>
            </div>
            <div class="metric-box metric-box--danger">
              <span>异常</span>
              <strong>{{ indexStats?.corrupted_files?.length ?? 0 }}</strong>
            </div>
          </div>
        </el-card>

        <el-card class="ui-card side-card" shadow="never">
          <template #header>
            <div class="ui-card__header">
              <span>知识图谱统计</span>
              <el-button link type="primary" :loading="graphStatsLoading" @click="loadGraphStats">刷新</el-button>
            </div>
          </template>
          <div class="metric-grid">
            <div class="metric-box">
              <span>实体</span>
              <strong>{{ graphStats?.entityCount ?? "-" }}</strong>
            </div>
            <div class="metric-box">
              <span>关系</span>
              <strong>{{ graphStats?.relationCount ?? "-" }}</strong>
            </div>
            <div class="metric-box">
              <span>文档</span>
              <strong>{{ graphStats?.docCount ?? "-" }}</strong>
            </div>
          </div>
        </el-card>

        <el-card class="ui-card side-card" shadow="never">
          <template #header>
            <div class="ui-card__header">
              <span>当前文档</span>
            </div>
          </template>

          <el-empty v-if="!selectedDoc" class="ui-empty" description="点击文档行查看详情" />
          <div v-else class="doc-detail">
            <div class="doc-detail__row">
              <span>文档 ID</span>
              <strong>{{ selectedDoc.docId }}</strong>
            </div>
            <div class="doc-detail__row">
              <span>标题</span>
              <strong>{{ selectedDoc.title }}</strong>
            </div>
            <div class="doc-detail__row">
              <span>状态</span>
              <el-tag :type="statusMeta(selectedDoc.status).type">{{ statusMeta(selectedDoc.status).label }}</el-tag>
            </div>
            <div class="doc-detail__row">
              <span>上传时间</span>
              <strong>{{ selectedDoc.uploadTime }}</strong>
            </div>
            <div v-if="selectedDoc.errorMessage" class="doc-detail__column">
              <span>错误信息</span>
              <p>{{ selectedDoc.errorMessage }}</p>
            </div>
            <div class="side-links">
              <el-button :loading="rebuildingId === selectedDoc.docId" :disabled="!canRebuildIndex(selectedDoc.status)" @click="rebuild(selectedDoc)">重建索引</el-button>
              <el-button
                type="primary"
                plain
                :loading="graphBuildingId === selectedDoc.docId"
                :disabled="!canBuildDocumentGraph(selectedDoc.status)"
                @click="buildGraph(selectedDoc)"
              >
                构建图谱
              </el-button>
              <el-button type="danger" plain :loading="deletingId === selectedDoc.docId" @click="remove(selectedDoc)">
                删除文档
              </el-button>
            </div>
          </div>
        </el-card>

      </div>
    </template>
  </PageScaffold>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from "vue";
import { ElMessage, ElMessageBox, type UploadFile } from "element-plus";
import { API_TIMEOUT_MS, http } from "../api/http";
import { useAuthStore } from "../stores/auth";
import PageScaffold from "../components/PageScaffold.vue";
import {
  DOCUMENT_STATUS,
  DOCUMENT_STATUS_FILTERS,
  canBuildGraph as canBuildDocumentGraph,
  canRebuildIndex,
  documentStatusMeta,
  documentWorkflowAction,
  filterDocumentsByStatus,
} from "../utils/documentWorkflow.js";

const auth = useAuthStore();
const pageSize = 8;

type DocItem = {
  docId: number;
  adminId: number;
  title: string;
  filePath: string;
  uploadTime: string;
  status: number;
  errorMessage: string | null;
};

type IndexStats = {
  document_count: number;
  chunk_count: number;
  corrupted_files?: string[];
};

type BatchUploadItem = {
  fileName: string;
  success: boolean;
  document: DocItem | null;
  error: string | null;
};

type BatchUploadResponse = {
  total: number;
  success: number;
  failed: number;
  items: BatchUploadItem[];
};

const form = reactive({ titlePrefix: "" });
const uploadFiles = ref<any[]>([]);
const list = ref<DocItem[]>([]);
const selectedDoc = ref<DocItem | null>(null);
const indexStats = ref<IndexStats | null>(null);
const uploading = ref(false);
const listLoading = ref(false);
const statsLoading = ref(false);
const graphStats = ref<any>(null);
const graphStatsLoading = ref(false);
const rebuildingId = ref<number | null>(null);
const graphBuildingId = ref<number | null>(null);
const deletingId = ref<number | null>(null);
const selectedIds = ref(new Set<number>());
const batchDeleting = ref(false);
const batchRebuilding = ref(false);
const batchGraphBuilding = ref(false);

function onSelectionChange(rows: any[]) { selectedIds.value = new Set(rows.map((r: any) => r.docId)); }
async function batchDelete() {
  if (!selectedIds.value.size) return;
  try { await ElMessageBox.confirm(`确定删除选中的 ${selectedIds.value.size} 个文档？`, "批量删除", { type: "warning" }); } catch { return; }
  batchDeleting.value = true;
  try { await http.post("/api/admin/doc/delete/batch", { docIds: [...selectedIds.value] }); ElMessage.success("已删除"); selectedIds.value.clear(); await refreshAll(); }
  catch (e: any) { error.value = e?.response?.data?.message ?? e?.message ?? "删除失败"; }
  finally { batchDeleting.value = false; }
}
async function batchRebuild() {
  batchRebuilding.value = true; let ok = 0;
  for (const id of [...selectedIds.value]) { try { rebuildingId.value = id; await http.post(`/api/admin/doc/${id}/rebuild`); ok++; } catch {} }
  batchRebuilding.value = false; rebuildingId.value = null; ElMessage.success(`重建完成 ${ok}/${selectedIds.value.size}`); await refreshAll();
}
async function batchBuildGraph() {
  batchGraphBuilding.value = true; let ok = 0;
  for (const id of [...selectedIds.value]) { try { graphBuildingId.value = id; await http.post("/api/admin/graph/build", { docId: id }); ok++; } catch {} }
  batchGraphBuilding.value = false; graphBuildingId.value = null; ElMessage.success(`构建完成 ${ok}/${selectedIds.value.size}`); await refreshAll();
}
const error = ref<string | null>(null);
const page = ref(1);
const statusFilter = ref("all");

watch(statusFilter, () => {
  page.value = 1;
});

const selectedFiles = computed<File[]>(() =>
  uploadFiles.value.map((item) => item.raw as File).filter((item): item is File => item instanceof File),
);

const filteredDocs = computed(() => filterDocumentsByStatus(list.value, statusFilter.value));

const pagedDocs = computed(() => {
  const start = (page.value - 1) * pageSize;
  return filteredDocs.value.slice(start, start + pageSize);
});

const statusCards = computed(() => [
  { label: "文档总数", value: list.value.length, tone: "status-card--info" },
  {
    label: "处理中",
    value: list.value.filter((item) => item.status === DOCUMENT_STATUS.PROCESSING).length,
    tone: "status-card--warning",
  },
  {
    label: "可问答",
    value: list.value.filter((item) => [DOCUMENT_STATUS.INDEXED, DOCUMENT_STATUS.GRAPH_BUILT].includes(item.status)).length,
    tone: "status-card--success",
  },
  {
    label: "需处理",
    value: list.value.filter((item) => [DOCUMENT_STATUS.FAILED, DOCUMENT_STATUS.GRAPH_FAILED].includes(item.status)).length,
    tone: "status-card--danger",
  },
]);

function statusMeta(status: number) {
  return documentStatusMeta(status);
}

function workflowAction(status: number) {
  return documentWorkflowAction(status);
}
function onFileChange(_uploadFile: UploadFile, files: any[]) {
  uploadFiles.value = files;
}

function onFileRemove(_uploadFile: UploadFile, files: any[]) {
  uploadFiles.value = files;
}

function resetUploadForm() {
  form.titlePrefix = "";
  uploadFiles.value = [];
}

async function upload() {
  if (!selectedFiles.value.length) return;
  uploading.value = true;
  error.value = null;
  try {
    const fd = new FormData();
    selectedFiles.value.forEach((item) => fd.append("files", item));
    if (form.titlePrefix.trim()) fd.append("titlePrefix", form.titlePrefix.trim());
    const resp = await http.post<BatchUploadResponse>("/api/admin/doc/upload/batch", fd, { timeout: API_TIMEOUT_MS });
    ElMessage.success(`已提交入库：成功 ${resp.data.success} 个，失败 ${resp.data.failed} 个`);
    uploadFiles.value = [];
    await refreshAll();
  } catch (e: any) {
    error.value = e?.response?.data?.message ?? e?.message ?? "上传失败";
  } finally {
    uploading.value = false;
  }
}

async function loadList() {
  if (auth.role !== "admin") return;
  listLoading.value = true;
  error.value = null;
  try {
    const resp = await http.get<DocItem[]>("/api/admin/doc/list", { params: { limit: 100 } });
    list.value = Array.isArray(resp.data) ? resp.data : [];
    if (!selectedDoc.value || !list.value.some((item) => item.docId === selectedDoc.value?.docId)) {
      selectedDoc.value = list.value[0] ?? null;
    }
  } catch (e: any) {
    error.value = e?.response?.data?.message ?? e?.message ?? "文档列表加载失败";
  } finally {
    listLoading.value = false;
  }
}

async function loadIndexStats() {
  if (auth.role !== "admin") return;
  statsLoading.value = true;
  try {
    const resp = await http.get<IndexStats>("/api/admin/doc/index/stats");
    indexStats.value = resp.data;
  } catch (e: any) {
    ElMessage.error(e?.response?.data?.message ?? e?.message ?? "索引统计加载失败");
  } finally {
    statsLoading.value = false;
  }
}

async function loadGraphStats() {
  if (auth.role !== "admin") return;
  graphStatsLoading.value = true;
  try {
    const resp = await http.post("/ai/graph/sources");
    const sources = resp.data?.sources || [];
    if (sources.length) {
      graphStats.value = {
        entityCount: sources[0].entityCount || 0,
        relationCount: sources[0].relationCount || 0,
        docCount: sources.length,
      };
    } else {
      graphStats.value = { entityCount: 0, relationCount: 0, docCount: 0 };
    }
  } catch { graphStats.value = null; }
  finally { graphStatsLoading.value = false; }
}

async function refreshAll() {
  await Promise.all([loadList(), loadIndexStats(), loadGraphStats()]);
}

async function rebuild(row: DocItem) {
  rebuildingId.value = row.docId;
  error.value = null;
  try {
    await http.post(`/api/admin/doc/${row.docId}/rebuild`, {}, { timeout: API_TIMEOUT_MS });
    ElMessage.success("索引重建完成");
    await refreshAll();
  } catch (e: any) {
    error.value = e?.response?.data?.message ?? e?.message ?? "索引重建失败";
  } finally {
    rebuildingId.value = null;
  }
}

async function buildGraph(row: DocItem) {
  graphBuildingId.value = row.docId;
  error.value = null;
  try {
    const resp = await http.post("/api/admin/graph/build", { docId: row.docId }, { timeout: API_TIMEOUT_MS });
    const entities = Number(resp.data?.entities ?? 0);
    const relations = Number(resp.data?.relations ?? 0);
    ElMessage.success(`图谱构建完成：实体 ${entities} 个，关系 ${relations} 条`);
    await refreshAll();
  } catch (e: any) {
    error.value = e?.response?.data?.message ?? e?.message ?? "图谱构建失败";
  } finally {
    graphBuildingId.value = null;
  }
}

async function remove(row: DocItem) {
  try {
    await ElMessageBox.confirm(`确认删除文档《${row.title}》？`, "删除文档", {
      type: "warning",
      confirmButtonText: "删除",
      cancelButtonText: "取消",
    });
  } catch {
    return;
  }

  deletingId.value = row.docId;
  error.value = null;
  try {
    await http.delete(`/api/admin/doc/${row.docId}`, { timeout: API_TIMEOUT_MS });
    ElMessage.success("文档已删除");
    if (selectedDoc.value?.docId === row.docId) selectedDoc.value = null;
    await refreshAll();
  } catch (e: any) {
    error.value = e?.response?.data?.message ?? e?.message ?? "删除失败";
  } finally {
    deletingId.value = null;
  }
}

function selectDoc(row: DocItem) {
  selectedDoc.value = row;
}

onMounted(refreshAll);
</script>

<style scoped>
.batch-bar { display: flex; align-items: center; gap: 10px; padding: 10px 14px; background: #f0f7ff; border: 1px solid #bfdbfe; border-radius: 8px; margin-bottom: var(--space-3); font-size: 13px; }
.upload-drop,
.side-card {
  box-shadow: none;
}

.upload-drop__main {
  color: var(--text-primary);
  font-size: 16px;
  font-weight: 800;
}

.upload-drop__hint {
  margin-top: 8px;
  color: var(--text-secondary);
}

.upload-actions {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto auto;
  gap: var(--space-3);
  margin-top: var(--space-3);
}

.status-grid,
.metric-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: var(--space-3);
  margin-bottom: var(--space-3);
}

.metric-grid {
  grid-template-columns: repeat(3, minmax(0, 1fr));
  margin-bottom: 0;
}

.status-card,
.metric-box {
  display: grid;
  gap: 6px;
  padding: var(--space-3);
  border: 1px solid var(--border-color);
  border-radius: var(--radius-md);
  background: var(--bg-soft);
}

.status-card span,
.metric-box span {
  color: var(--text-secondary);
  font-size: 13px;
}

.status-card strong,
.metric-box strong {
  color: var(--text-primary);
  font-size: 24px;
}

.doc-table {
  margin-top: var(--space-3);
}

.doc-detail {
  display: grid;
  gap: var(--space-3);
}

.doc-detail__row {
  display: flex;
  justify-content: space-between;
  gap: var(--space-3);
}

.doc-detail__row span,
.doc-detail__column span {
  color: var(--text-secondary);
}

.doc-detail__column p {
  margin: 6px 0 0;
  color: var(--danger);
  line-height: 1.6;
}

.side-links {
  display: flex;
  flex-wrap: wrap;
  gap: var(--space-2);
}

.table-pagination {
  margin-top: var(--space-3);
  justify-content: center;
}

@media (max-width: 760px) {
  .upload-actions,
  .status-grid,
  .metric-grid {
    grid-template-columns: 1fr;
  }
}
</style>
