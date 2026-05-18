import assert from "node:assert/strict";
import {
  canBuildGraph,
  canRebuildIndex,
  documentStatusMeta,
  documentWorkflowAction,
  filterDocumentsByStatus,
} from "../src/utils/documentWorkflow.js";

assert.equal(documentStatusMeta(0).label, "索引处理中");
assert.equal(documentStatusMeta(1).label, "已完成索引");
assert.equal(documentStatusMeta(2).label, "图谱已构建");
assert.equal(documentStatusMeta(3).label, "索引失败");
assert.equal(documentStatusMeta(4).label, "图谱失败");
assert.equal(documentStatusMeta(99).label, "未知状态");

assert.equal(documentWorkflowAction(0).label, "等待索引完成");
assert.equal(documentWorkflowAction(1).label, "构建知识图谱");
assert.equal(documentWorkflowAction(2).label, "可用于问答与图谱探索");
assert.equal(documentWorkflowAction(3).label, "重建索引");
assert.equal(documentWorkflowAction(4).label, "重建知识图谱");

assert.equal(canBuildGraph(0), false);
assert.equal(canBuildGraph(1), true);
assert.equal(canBuildGraph(2), true);
assert.equal(canBuildGraph(3), false);
assert.equal(canBuildGraph(4), true);

assert.equal(canRebuildIndex(0), false);
assert.equal(canRebuildIndex(1), true);
assert.equal(canRebuildIndex(3), true);

const docs = [{ status: 0 }, { status: 1 }, { status: 2 }, { status: 3 }, { status: 4 }];
assert.deepEqual(filterDocumentsByStatus(docs, "all"), docs);
assert.deepEqual(filterDocumentsByStatus(docs, "ready"), [{ status: 1 }, { status: 2 }]);
assert.deepEqual(filterDocumentsByStatus(docs, "failed"), [{ status: 3 }, { status: 4 }]);

