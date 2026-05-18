import assert from "node:assert/strict";
import { buildAdminDashboardActions } from "../src/utils/adminDashboardActions.js";

assert.deepEqual(
  buildAdminDashboardActions({
    docs: [{ status: 3 }, { status: 4 }],
    pendingFeedback: [],
    springStatus: "ok",
    aiStatus: "ok",
  }).map((item) => item.key),
  ["failedDocs"],
);

assert.deepEqual(
  buildAdminDashboardActions({
    docs: [{ status: 1 }, { status: 2 }],
    pendingFeedback: [{ feedbackId: 1 }],
    springStatus: "ok",
    aiStatus: "ok",
  }).map((item) => item.key),
  ["graphReady", "pendingFeedback"],
);

assert.deepEqual(
  buildAdminDashboardActions({
    docs: [],
    pendingFeedback: [],
    springStatus: "ok",
    aiStatus: "error",
  }).map((item) => item.key),
  ["serviceIssue", "emptyKnowledgeBase"],
);

const firstAction = buildAdminDashboardActions({
  docs: [{ status: 0 }],
  pendingFeedback: [],
  springStatus: "ok",
  aiStatus: "ok",
})[0];
assert.equal(firstAction.key, "processingDocs");
assert.equal(firstAction.to, "/admin/docs");

