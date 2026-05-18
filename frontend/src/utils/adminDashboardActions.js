import { DOCUMENT_STATUS } from "./documentWorkflow.js";

export function buildAdminDashboardActions({ docs = [], pendingFeedback = [], springStatus = "unknown", aiStatus = "unknown" }) {
  const processingDocs = docs.filter((item) => Number(item.status) === DOCUMENT_STATUS.PROCESSING).length;
  const indexedDocs = docs.filter((item) => Number(item.status) === DOCUMENT_STATUS.INDEXED).length;
  const failedDocs = docs.filter((item) =>
    [DOCUMENT_STATUS.FAILED, DOCUMENT_STATUS.GRAPH_FAILED].includes(Number(item.status)),
  ).length;
  const serviceIssue = springStatus === "error" || aiStatus === "error";

  const actions = [];

  if (serviceIssue) {
    actions.push({
      key: "serviceIssue",
      title: "检查服务状态",
      description: "后端或 AI 服务不可用，优先查看健康检查。",
      to: "/health",
      tone: "danger",
    });
  }

  if (failedDocs > 0) {
    actions.push({
      key: "failedDocs",
      title: `处理失败文档 ${failedDocs} 个`,
      description: "查看错误信息，并按需重建索引或图谱。",
      to: "/admin/docs",
      tone: "danger",
    });
  }

  if (indexedDocs > 0) {
    actions.push({
      key: "graphReady",
      title: `构建知识图谱 ${indexedDocs} 个`,
      description: "这些文档已完成索引，可继续构建图谱。",
      to: "/admin/docs",
      tone: "primary",
    });
  }

  if (processingDocs > 0) {
    actions.push({
      key: "processingDocs",
      title: `等待索引完成 ${processingDocs} 个`,
      description: "文档正在入库，可稍后刷新状态。",
      to: "/admin/docs",
      tone: "warning",
    });
  }

  if (pendingFeedback.length > 0) {
    actions.push({
      key: "pendingFeedback",
      title: `处理用户反馈 ${pendingFeedback.length} 条`,
      description: "回复或关闭待处理反馈，形成用户闭环。",
      to: "/admin/feedback",
      tone: "warning",
    });
  }

  if (docs.length === 0) {
    actions.push({
      key: "emptyKnowledgeBase",
      title: "上传第一批知识库文档",
      description: "知识库为空，先上传文旅文档完成索引。",
      to: "/admin/docs",
      tone: "info",
    });
  }

  return actions;
}

