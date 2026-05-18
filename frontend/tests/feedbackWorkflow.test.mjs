import assert from "node:assert/strict";
import {
  FEEDBACK_STATUS,
  feedbackStatusMeta,
  filterFeedback,
  sortFeedbackForAdmin,
  summarizeFeedback,
} from "../src/utils/feedbackWorkflow.js";

assert.equal(feedbackStatusMeta(0).label, "待处理");
assert.equal(feedbackStatusMeta(1).label, "已回复");
assert.equal(feedbackStatusMeta(2).label, "已关闭");
assert.equal(feedbackStatusMeta(99).label, "未知状态");

const items = [
  { feedbackId: 1, status: FEEDBACK_STATUS.REPLIED, content: "界面很好", createTime: "2026-05-01 10:00:00" },
  { feedbackId: 2, status: FEEDBACK_STATUS.PENDING, content: "问答失败", createTime: "2026-05-03 10:00:00" },
  { feedbackId: 3, status: FEEDBACK_STATUS.CLOSED, content: "重复反馈", createTime: "2026-05-02 10:00:00" },
];

assert.deepEqual(sortFeedbackForAdmin(items).map((item) => item.feedbackId), [2, 3, 1]);
assert.deepEqual(filterFeedback(items, { status: "pending", keyword: "" }).map((item) => item.feedbackId), [2]);
assert.deepEqual(filterFeedback(items, { status: "all", keyword: "反馈" }).map((item) => item.feedbackId), [3]);

assert.deepEqual(summarizeFeedback(items), {
  pending: 1,
  replied: 1,
  closed: 1,
  total: 3,
});

