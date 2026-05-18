<template>
  <div class="graph-page">
    <!-- Non-user alert -->
    <el-alert
      v-if="auth.role !== 'user'"
      title="请先使用普通用户账号登录后再探索图谱。"
      type="warning"
      :closable="false"
      class="graph-page__alert"
    />

    <!-- Canvas area -->
    <div class="graph-canvas-wrap" :class="{ 'graph-canvas-wrap--active': hasSearched }">
      <div ref="cyContainer" class="graph-canvas"></div>

      <!-- Loading overlay -->
      <div v-if="loading" class="graph-loading">
        <div class="graph-loading__spinner">
          <div class="graph-loading__dot"></div>
          <div class="graph-loading__dot"></div>
          <div class="graph-loading__dot"></div>
        </div>
        <span class="graph-loading__text">正在探索图谱...</span>
      </div>

      <!-- Floating toolbar -->
      <div class="graph-toolbar">
        <button class="graph-toolbar__btn" @click="fitToScreen" title="适应视口">⊞</button>
        <button class="graph-toolbar__btn" @click="zoomIn" title="放大">＋</button>
        <button class="graph-toolbar__btn" @click="zoomOut" title="缩小">－</button>
        <button class="graph-toolbar__btn" @click="resetGraph" title="重置画布">↺</button>
        <span class="graph-toolbar__sep"></span>
        <span class="graph-toolbar__count" v-if="nodeCount">{{ nodeCount }} 节点</span>
      </div>
    </div>

    <!-- Sidebar -->
    <GraphSidebar
      :selectedNode="selectedNodeData"
      :relatedEntities="relatedEntities"
      :relPaths="relPaths"
      :loading="loading"
      :onSearch="doSearch"
      :onExpandNode="expandNode"
      :onAskAbout="askAbout"
      :onFocusNode="focusNode"
    />
  </div>
</template>

<script setup lang="ts">
import { nextTick, onBeforeUnmount, onMounted, ref } from "vue";
import { useRouter } from "vue-router";
import { ElMessage } from "element-plus";
import cytoscape, { type Core, type NodeSingular } from "cytoscape";
import coseBilkent from "cytoscape-cose-bilkent";
cytoscape.use(coseBilkent);
import { http } from "../api/http";
import { useAuthStore } from "../stores/auth";
import GraphSidebar from "../components/graph/GraphSidebar.vue";

const router = useRouter();
const auth = useAuthStore();

interface EntityItem {
  id: string; type: string; name?: string; label?: string;
  properties?: Record<string, any>;
}
interface RelationItem { from: string; type: string; to: string; }
interface GraphResponse {
  entities: EntityItem[]; relations: RelationItem[];
  knowledge_path: string[]; status: string;
}

const cyContainer = ref<HTMLElement | null>(null);
let cy: Core | null = null;
const loading = ref(false);
const hasSearched = ref(false);
const nodeCount = ref(0);
const selectedNodeData = ref<any>(null);
const relatedEntities = ref<{ id: string; label?: string; name?: string }[]>([]);
const relPaths = ref<{ from: string; type: string; to: string }[]>([]);

const existingNodeIds = new Set<string>();
const existingEdgeKeys = new Set<string>();

const TYPE_COLORS: Record<string, string> = {
  // Chinese
  "景点": "#e74c3c", "人物": "#3498db", "朝代": "#9b59b6",
  "事件": "#e67e22", "地点": "#2ecc71",
  // English (from Neo4j graph entities)
  "Landmark": "#e74c3c", "Person": "#3498db", "Dynasty": "#9b59b6",
  "Event": "#e67e22", "Location": "#2ecc71", "Address": "#2ecc71",
  "ScenicSpot": "#e74c3c", "Culture": "#9b59b6",
  "Query": "#ee4c2c",
};

function nodeColor(type: string) { return TYPE_COLORS[type] || "#95a5a6"; }

function initCy() {
  if (!cyContainer.value) return;
  cy = cytoscape({
    container: cyContainer.value,
    style: [
      {
        selector: "node",
        style: {
          "background-color": (el: any) => nodeColor(el.data("type")),
          label: "data(label)",
          "text-valign": "bottom", "text-halign": "center",
          "font-size": "11px", color: "#333", "text-margin-y": 6,
          width: 40, height: 40,
        },
      },
      {
        selector: "edge",
        style: {
          width: 2, "line-color": "#95a5a6",
          "target-arrow-color": "#95a5a6", "target-arrow-shape": "triangle",
          "mid-target-arrow-shape": "triangle",
          "curve-style": "bezier",
          label: "data(label)", "font-size": "10px", color: "#555",
          "text-rotation": "autorotate", "text-margin-y": -8,
        },
      },
      {
        selector: "node:selected",
        style: { "border-width": 3, "border-color": "#ee4c2c", "border-opacity": 0.8 },
      },
    ],
    layout: {
      name: "cose-bilkent",
      animate: true,
      animationDuration: 600,
      fit: true,
      idealEdgeLength: 120,
      nodeRepulsion: 8000,
      gravity: 0.3,
      nodeDimensionsIncludeLabels: true,
      randomize: true,
    },
    zoom: 1, minZoom: 0.2, maxZoom: 3,
  });

  cy.on("tap", "node", (evt: any) => selectNode(evt.target));
  cy.on("dbltap", "node", (evt: any) => expandNode(evt.target));
  cy.on("tap", (evt: any) => {
    if (evt.target === cy) {
      selectedNodeData.value = null;
      relatedEntities.value = [];
      relPaths.value = [];
    }
  });
}

function selectNode(node: NodeSingular) {
  selectedNodeData.value = {
    data: {
      id: node.data("id"),
      label: node.data("label"),
      type: node.data("type"),
      properties: node.data("properties") || {},
    },
  };

  const related: { id: string; label?: string }[] = [];
  const paths: { from: string; type: string; to: string }[] = [];
  const seen = new Set<string>();

  node.connectedEdges().forEach((edge: any) => {
    const src = edge.source();
    const tgt = edge.target();
    const srcId = src.data("id");
    const tgtId = tgt.data("id");
    const srcLabel = src.data("label");
    const tgtLabel = tgt.data("label");
    const edgeType = edge.data("label") || "";

    paths.push({ from: srcLabel || srcId, type: edgeType, to: tgtLabel || tgtId });

    if (srcId !== node.data("id") && !seen.has(srcId)) {
      seen.add(srcId); related.push({ id: srcId, label: srcLabel });
    }
    if (tgtId !== node.data("id") && !seen.has(tgtId)) {
      seen.add(tgtId); related.push({ id: tgtId, label: tgtLabel });
    }
  });

  relatedEntities.value = related.slice(0, 20);
  relPaths.value = paths.slice(0, 20);
}

function addGraphData(entities: EntityItem[], relations: RelationItem[]) {
  if (!cy) return;

  for (const e of entities) {
    if (existingNodeIds.has(e.id)) continue;
    existingNodeIds.add(e.id);
    cy.add({
      group: "nodes",
      data: {
        id: e.id, label: e.name || e.label || e.id,
        type: e.type || "其他", properties: e.properties || {},
      },
    });
  }

  for (const r of relations) {
    const key = `${r.from}||${r.type}||${r.to}`;
    if (existingEdgeKeys.has(key)) continue;

    // Auto-add missing endpoint nodes as placeholder
    for (const nid of [r.from, r.to]) {
      if (!existingNodeIds.has(nid)) {
        existingNodeIds.add(nid);
        cy.add({ group: "nodes", data: { id: nid, label: nid, type: "未知" } });
      }
    }

    existingEdgeKeys.add(key);
    cy.add({
      group: "edges",
      data: { id: key, source: r.from, target: r.to, label: r.type, type: r.type },
    });
  }

  cy.layout({
    name: "cose-bilkent", animate: true, animationDuration: 400, fit: true,
    idealEdgeLength: 120, nodeRepulsion: 8000, gravity: 0.3,
    nodeDimensionsIncludeLabels: true, randomize: false,
  }).run();
  nodeCount.value = existingNodeIds.size;

  if (nodeCount.value >= 100) {
    ElMessage.warning("画布节点已达 100，建议重置画布");
  }
}

async function doSearch(query: string) {
  if (!query.trim()) return;
  if (auth.role !== "user") {
    ElMessage.warning("请先使用普通用户账号登录");
    return;
  }
  loading.value = true;
  try {
    const resp = await http.post<GraphResponse>("/api/user/graph/query", { query: query.trim() });
    const data = resp.data;
    if (data.status !== "ok") { ElMessage.error("查询失败"); return; }

    resetGraphSilent();
    hasSearched.value = true;
    addGraphData(data.entities || [], data.relations || []);
    fitToScreen();
  } catch {
    ElMessage.error("查询图谱失败");
  } finally {
    loading.value = false;
  }
}

function nodeInfo(node: any) {
  // Handle both cytoscape NodeSingular and plain {data:{id,type}}
  const d = typeof node?.data === "function" ? node.data() : (node?.data || node);
  return { id: d?.id, type: d?.type, label: d?.label };
}

async function expandNode(node: any) {
  if (!cy) return;
  if (auth.role !== "user") {
    ElMessage.warning("请先使用普通用户账号登录");
    return;
  }
  const { id, type } = nodeInfo(node);
  if (!id) return;

  if (existingNodeIds.size >= 100) {
    ElMessage.warning("画布节点已达上限，请先重置");
    return;
  }

  loading.value = true;
  try {
    const resp = await http.post<GraphResponse>("/api/user/graph/expand", { entityId: id, entityType: type });
    const data = resp.data;
    if (data.status !== "ok") { ElMessage.error("展开失败"); return; }
    addGraphData(data.entities || [], data.relations || []);
  } catch {
    ElMessage.error("展开邻居失败");
  } finally {
    loading.value = false;
  }
}

function focusNode(id: string) {
  if (!cy) return;
  const node = cy.getElementById(id);
  if (node.length) {
    cy.animate({ center: { eles: node }, zoom: 1.5, duration: 400 });
    selectNode(node);
  }
}

function askAbout(node: any) {
  const { label } = nodeInfo(node);
  router.push({ path: "/guide", query: { query: label || "" } });
}

function fitToScreen() { cy?.fit(undefined, 40); }
function zoomIn() { cy?.zoom(cy.zoom() * 1.3); }
function zoomOut() { cy?.zoom(cy.zoom() * 0.7); }

function resetGraph() {
  resetGraphSilent();
  ElMessage.success("画布已重置");
}
function resetGraphSilent() {
  if (!cy) return;
  cy.elements().remove();
  existingNodeIds.clear();
  existingEdgeKeys.clear();
  hasSearched.value = false;
  nodeCount.value = 0;
  selectedNodeData.value = null;
  relatedEntities.value = [];
  relPaths.value = [];
}

onMounted(() => nextTick(() => initCy()));
onBeforeUnmount(() => { cy?.destroy(); cy = null; });
</script>

<style>
.graph-page {
  display: grid;
  grid-template-columns: 3fr 2fr;
  height: calc(100vh - 72px);
  width: 100%;
  position: relative;
}
</style>

<style scoped>
.graph-page__alert {
  position: absolute;
  top: var(--space-3);
  left: 50%;
  transform: translateX(-50%);
  z-index: 20;
  max-width: 500px;
  box-shadow: var(--shadow-hover);
}

.graph-canvas-wrap {
  position: relative;
  background: linear-gradient(135deg, #b8dff5 5%, #e3f1fb 30%, #ffffff 70%);
  overflow: hidden;
  transition: background 0.6s ease;
}
.graph-canvas-wrap--active {
  background-color: var(--bg-page);
  background-image: radial-gradient(circle, var(--border-color) 1px, transparent 1px);
  background-size: 24px 24px;
}
.graph-canvas {
  width: 100%;
  height: 100%;
}

.graph-toolbar {
  position: absolute;
  bottom: var(--space-4);
  left: 50%;
  transform: translateX(-50%);
  display: flex;
  align-items: center;
  gap: 4px;
  background: var(--bg-card);
  border: 1px solid var(--border-color);
  border-radius: 10px;
  padding: 6px 10px;
  box-shadow: var(--shadow-card);
  z-index: 10;
}
.graph-toolbar__btn {
  width: 32px; height: 32px;
  border: none; background: none;
  font-size: 16px; color: var(--text-secondary);
  cursor: pointer; border-radius: 6px;
  display: grid; place-items: center;
  transition: background var(--motion-fast), color var(--motion-fast);
}
.graph-toolbar__btn:hover { background: var(--bg-soft); color: var(--text-primary); }
.graph-toolbar__sep { width: 1px; height: 20px; background: var(--border-color); margin: 0 4px; }
.graph-toolbar__count { font-size: 12px; color: var(--text-tertiary); white-space: nowrap; padding: 0 4px; }

/* Loading overlay */
.graph-loading {
  position: absolute;
  inset: 0;
  background: rgba(248, 248, 248, 0.85);
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: var(--space-4);
  z-index: 15;
  backdrop-filter: blur(2px);
}
.graph-loading__spinner {
  display: flex;
  gap: 8px;
}
.graph-loading__dot {
  width: 10px; height: 10px;
  border-radius: 50%;
  background: var(--brand);
  animation: graph-bounce 1.2s infinite ease-in-out both;
}
.graph-loading__dot:nth-child(1) { animation-delay: -0.32s; }
.graph-loading__dot:nth-child(2) { animation-delay: -0.16s; }
.graph-loading__dot:nth-child(3) { animation-delay: 0s; }
.graph-loading__text {
  font-size: 14px;
  color: var(--text-secondary);
}
@keyframes graph-bounce {
  0%, 80%, 100% { transform: scale(0.6); opacity: 0.4; }
  40% { transform: scale(1); opacity: 1; }
}

@media (max-width: 900px) {
  .graph-page {
    grid-template-columns: 1fr;
    grid-template-rows: 1fr auto;
  }
}
</style>
