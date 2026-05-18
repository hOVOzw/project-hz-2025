export const DOCUMENT_STATUS = Object.freeze({
  PROCESSING: 0,
  INDEXED: 1,
  GRAPH_BUILT: 2,
  FAILED: 3,
  GRAPH_FAILED: 4,
});

const STATUS_META = Object.freeze({
  [DOCUMENT_STATUS.PROCESSING]: {
    label: "索引处理中",
    type: "warning",
    tone: "status-card--warning",
  },
  [DOCUMENT_STATUS.INDEXED]: {
    label: "已完成索引",
    type: "success",
    tone: "status-card--success",
  },
  [DOCUMENT_STATUS.GRAPH_BUILT]: {
    label: "图谱已构建",
    type: "success",
    tone: "status-card--success",
  },
  [DOCUMENT_STATUS.FAILED]: {
    label: "索引失败",
    type: "danger",
    tone: "status-card--danger",
  },
  [DOCUMENT_STATUS.GRAPH_FAILED]: {
    label: "图谱失败",
    type: "danger",
    tone: "status-card--danger",
  },
});

const WORKFLOW_ACTIONS = Object.freeze({
  [DOCUMENT_STATUS.PROCESSING]: {
    label: "等待索引完成",
    description: "文档正在解析、分块和向量化，刷新后查看状态。",
    kind: "wait",
  },
  [DOCUMENT_STATUS.INDEXED]: {
    label: "构建知识图谱",
    description: "文档已可用于问答，建议继续构建图谱以支持实体探索。",
    kind: "buildGraph",
  },
  [DOCUMENT_STATUS.GRAPH_BUILT]: {
    label: "可用于问答与图谱探索",
    description: "知识库和图谱都已准备好，可以进入用户端验证。",
    kind: "ready",
  },
  [DOCUMENT_STATUS.FAILED]: {
    label: "重建索引",
    description: "解析或索引失败，请查看错误信息后重试。",
    kind: "rebuildIndex",
  },
  [DOCUMENT_STATUS.GRAPH_FAILED]: {
    label: "重建知识图谱",
    description: "FAISS 索引仍可用于问答，图谱管理可单独重试。",
    kind: "rebuildGraph",
  },
});

export const DOCUMENT_STATUS_FILTERS = Object.freeze([
  { label: "全部", value: "all" },
  { label: "处理中", value: "processing" },
  { label: "已索引", value: "indexed" },
  { label: "图谱完成", value: "graph" },
  { label: "失败", value: "failed" },
  { label: "可使用", value: "ready" },
]);

export function documentStatusMeta(status) {
  return STATUS_META[Number(status)] ?? {
    label: "未知状态",
    type: "info",
    tone: "status-card--info",
  };
}

export function documentWorkflowAction(status) {
  return WORKFLOW_ACTIONS[Number(status)] ?? {
    label: "检查文档状态",
    description: "当前状态无法识别，请刷新后重试。",
    kind: "unknown",
  };
}

export function canBuildGraph(status) {
  return [DOCUMENT_STATUS.INDEXED, DOCUMENT_STATUS.GRAPH_BUILT, DOCUMENT_STATUS.GRAPH_FAILED].includes(Number(status));
}

export function canRebuildIndex(status) {
  return [DOCUMENT_STATUS.INDEXED, DOCUMENT_STATUS.FAILED].includes(Number(status));
}

export function filterDocumentsByStatus(documents, filter) {
  if (filter === "processing") {
    return documents.filter((item) => Number(item.status) === DOCUMENT_STATUS.PROCESSING);
  }
  if (filter === "indexed") {
    return documents.filter((item) => Number(item.status) === DOCUMENT_STATUS.INDEXED);
  }
  if (filter === "graph") {
    return documents.filter((item) => Number(item.status) === DOCUMENT_STATUS.GRAPH_BUILT);
  }
  if (filter === "failed") {
    return documents.filter((item) => [DOCUMENT_STATUS.FAILED, DOCUMENT_STATUS.GRAPH_FAILED].includes(Number(item.status)));
  }
  if (filter === "ready") {
    return documents.filter((item) => [DOCUMENT_STATUS.INDEXED, DOCUMENT_STATUS.GRAPH_BUILT].includes(Number(item.status)));
  }
  return documents;
}

