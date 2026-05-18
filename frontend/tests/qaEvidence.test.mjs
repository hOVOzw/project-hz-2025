import assert from "node:assert/strict";
import {
  normalizeKnowledgePath,
  sourcePreview,
  sourceTitle,
} from "../src/utils/qaEvidence.js";

assert.deepEqual(normalizeKnowledgePath(["西湖 -> 苏东坡 -> 北宋"]), ["西湖", "苏东坡", "北宋"]);
assert.deepEqual(normalizeKnowledgePath(["西湖", "苏东坡"]), ["西湖", "苏东坡"]);
assert.deepEqual(normalizeKnowledgePath("灵隐寺 > 杭州"), ["灵隐寺", "杭州"]);
assert.deepEqual(normalizeKnowledgePath([]), []);

assert.equal(sourceTitle({ doc_id: 12 }), "文档 12");
assert.equal(sourceTitle({ title: "西湖志" }), "西湖志");
assert.equal(sourceTitle({ file_name: "westlake.pdf" }), "westlake.pdf");
assert.equal(sourceTitle({}), "知识库文档");

assert.equal(sourcePreview({ text_preview: "  西湖位于杭州。  " }), "西湖位于杭州。");
assert.equal(sourcePreview({ context_preview: "苏东坡曾治理西湖。" }), "苏东坡曾治理西湖。");
assert.equal(sourcePreview({}), "暂无片段预览");

