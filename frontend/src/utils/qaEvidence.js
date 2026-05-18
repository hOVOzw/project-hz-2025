const PATH_SEPARATORS = /\s*(?:->|→|>|›|\/|、|，|,)\s*/;

export function normalizeKnowledgePath(value) {
  const raw = Array.isArray(value) ? value : typeof value === "string" ? [value] : [];
  const parts = raw
    .flatMap((item) => String(item ?? "").split(PATH_SEPARATORS))
    .map((item) => item.trim())
    .filter(Boolean);
  return Array.from(new Set(parts));
}

export function sourceTitle(source) {
  if (!source || typeof source !== "object") {
    return "知识库文档";
  }
  const title = source.title || source.doc_title || source.file_name || source.fileName || source.name;
  if (title) {
    return String(title).trim();
  }
  const docId = source.doc_id ?? source.docId;
  return docId == null || docId === "" ? "知识库文档" : `文档 ${docId}`;
}

export function sourcePreview(source) {
  if (!source || typeof source !== "object") {
    return "暂无片段预览";
  }
  const preview = source.text || source.text_preview || source.context_preview || source.summary || source.content;
  const value = String(preview ?? "").trim();
  return value || "暂无片段预览";
}

