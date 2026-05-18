export const FEEDBACK_STATUS = Object.freeze({
  PENDING: 0,
  REPLIED: 1,
  CLOSED: 2,
});

export const FEEDBACK_STATUS_FILTERS = Object.freeze([
  { label: "待处理", value: "pending" },
  { label: "全部", value: "all" },
  { label: "已回复", value: "replied" },
  { label: "已关闭", value: "closed" },
]);

const STATUS_META = Object.freeze({
  [FEEDBACK_STATUS.PENDING]: {
    label: "待处理",
    type: "warning",
    description: "管理员尚未处理，请耐心等待回复。",
  },
  [FEEDBACK_STATUS.REPLIED]: {
    label: "已回复",
    type: "success",
    description: "管理员已回复，可查看处理意见。",
  },
  [FEEDBACK_STATUS.CLOSED]: {
    label: "已关闭",
    type: "info",
    description: "该反馈已关闭，不再继续处理。",
  },
});

const STATUS_PRIORITY = Object.freeze({
  [FEEDBACK_STATUS.PENDING]: 0,
  [FEEDBACK_STATUS.CLOSED]: 1,
  [FEEDBACK_STATUS.REPLIED]: 2,
});

export function feedbackStatusMeta(status) {
  return STATUS_META[Number(status)] ?? {
    label: "未知状态",
    type: "info",
    description: "状态无法识别，请刷新后重试。",
  };
}

export function sortFeedbackForAdmin(items) {
  return [...items].sort((a, b) => {
    const statusDiff = statusPriority(a.status) - statusPriority(b.status);
    if (statusDiff !== 0) return statusDiff;
    return timestamp(b.createTime) - timestamp(a.createTime);
  });
}

export function filterFeedback(items, { status = "all", keyword = "" } = {}) {
  const text = String(keyword ?? "").trim();
  return items.filter((item) => {
    const matchesStatus = status === "all" || statusValue(status) === Number(item.status);
    const matchesKeyword = !text || String(item.content ?? "").includes(text) || String(item.replyContent ?? "").includes(text);
    return matchesStatus && matchesKeyword;
  });
}

export function summarizeFeedback(items) {
  return {
    pending: items.filter((item) => Number(item.status) === FEEDBACK_STATUS.PENDING).length,
    replied: items.filter((item) => Number(item.status) === FEEDBACK_STATUS.REPLIED).length,
    closed: items.filter((item) => Number(item.status) === FEEDBACK_STATUS.CLOSED).length,
    total: items.length,
  };
}

function statusValue(status) {
  if (status === "pending") return FEEDBACK_STATUS.PENDING;
  if (status === "replied") return FEEDBACK_STATUS.REPLIED;
  if (status === "closed") return FEEDBACK_STATUS.CLOSED;
  return null;
}

function statusPriority(status) {
  return STATUS_PRIORITY[Number(status)] ?? 99;
}

function timestamp(value) {
  const time = Date.parse(String(value ?? "").replace(" ", "T"));
  return Number.isFinite(time) ? time : 0;
}

