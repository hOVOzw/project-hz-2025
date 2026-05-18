<template>
  <div class="admin-graph-page">
    <div class="graph-canvas-wrap">
      <div ref="cyContainer" class="graph-canvas"></div>

      <div class="graph-toolbar">
        <button class="graph-toolbar__btn" @click="fitToScreen" title="适应视口">⊞</button>
        <button class="graph-toolbar__btn" @click="zoomIn" title="放大">＋</button>
        <button class="graph-toolbar__btn" @click="zoomOut" title="缩小">－</button>
        <button class="graph-toolbar__btn" @click="clearQuery" title="清空">↺</button>
        <span class="graph-toolbar__sep"></span>
        <span class="graph-toolbar__count" v-if="allGraphNodes.length">{{ allGraphNodes.length }} 实体</span>
      </div>
    </div>

    <aside class="graph-sidebar">
      <div class="graph-sidebar__body">
        <div class="tab-detail">
          <div class="tab-detail__query">
            <el-input v-model="queryForm.query" placeholder="搜索实体..." size="default" clearable @keyup.enter="queryGraph">
              <template #append><el-button type="primary" :loading="querying" @click="queryGraph">搜索</el-button></template>
            </el-input>
            <div class="tab-detail__density">
              <el-segmented v-model="graphDensity" :options="densityOptions" size="small" />
            </div>
          </div>
          <template v-if="selectedNode">
            <div class="tab-detail__head">
              <h3>{{ selectedNode.label }}</h3>
              <el-tag size="small">{{ selectedNode.type }}</el-tag>
            </div>
            <div class="tab-detail__source" v-if="selectedNode.sourceDocIds?.length">
              <span>来源文档：</span>
              <span v-for="(sid, i) in selectedNode.sourceDocIds" :key="i" class="source-doc-tag">文档 {{ sid }}</span>
            </div>
            <span class="tab-detail__relcount">相关关系 {{ selectedVisibleRelations.length }} 条</span>
            <el-button size="small" type="primary" @click="queryByText(selectedNode.label)">按此搜索</el-button>

            <div v-if="visibleRelationRows.length" class="tab-detail__relations">
              <div class="tab-detail__section-title">关系列表</div>
              <button v-for="r in visibleRelationRows" :key="r.id" type="button" class="rel-chip" @click="queryByText(r.to || r.from)">
                <span>{{ r.from }}</span><strong>{{ r.type }}</strong><span>{{ r.to }}</span>
              </button>
            </div>
          </template>
          <div v-else class="ui-empty">点击画布节点查看详情</div>
        </div>

        <!-- Build tab -->
      </div>
    </aside>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch } from "vue";
import { ElMessage } from "element-plus";
import cytoscape, { type Core } from "cytoscape";
import coseBilkent from "cytoscape-cose-bilkent";
import { http } from "../api/http";
import { useAuthStore } from "../stores/auth";
cytoscape.use(coseBilkent);

const CORE_NODE_LIMIT = 14, CORE_EDGE_LIMIT = 18, EXPANDED_NODE_LIMIT = 28, EXPANDED_EDGE_LIMIT = 36;
const densityOptions = [{ label: "核心", value: "core" }, { label: "展开", value: "expanded" }];


const auth = useAuthStore();
const queryForm = reactive({ query: "" });
const querying = ref(false);

const error = ref<string | null>(null);
const queryResult = ref<any>(null);
const graphDensity = ref<"core" | "expanded">("core");


const cyContainer = ref<HTMLElement | null>(null);
let cy: Core | null = null;
const existingNodeIds = new Set<string>();
const existingEdgeKeys = new Set<string>();

const TYPE_COLORS: Record<string, string> = { "景点": "#e74c3c", "人物": "#3498db", "朝代": "#9b59b6", "事件": "#e67e22", "地点": "#2ecc71", "Landmark": "#e74c3c", "Person": "#3498db", "Dynasty": "#9b59b6", "Event": "#e67e22", "Location": "#2ecc71", "Address": "#2ecc71" };

const entityRows = computed(() => asArray(queryResult.value?.entities).map(parseEntity));
const relationRows = computed(() => asArray(queryResult.value?.relations).map((item: any, index: number) => ({ ...parseRelation(item), id: `r-${index}` })));
const allGraphNodes = computed(() => {
  const map = new Map<string, any>();
  entityRows.value.forEach((e: any) => {
    const l = str(e.name); if (l) map.set(l, { id: l, label: l, type: str(e.type) || "实体", sourceDocIds: e.source_doc_ids || [] });
  });
  relationRows.value.forEach((r: any) => {
    [str(r.from), str(r.to)].forEach(l => { if (l && !map.has(l)) map.set(l, { id: l, label: l, type: "实体", sourceDocIds: [] }); });
  });
  return Array.from(map.values());
});
const allGraphEdges = computed(() => {
  const result: any[] = [];
  relationRows.value.forEach((r: any) => {
    const s = str(r.from), t = str(r.to);
    if (!s || !t || s === t) return;
    result.push({ from: s, to: t, label: str(r.type) || "相关", type: str(r.type) || "相关" });
  });
  return result;
});

const focusLabel = computed(() => selectedNode.value?.label || queryResult.value?.query || queryForm.query);
const visibleGraph = computed(() => buildVisibleGraph(allGraphNodes.value, allGraphEdges.value, focusLabel.value, graphDensity.value === "core" ? CORE_NODE_LIMIT : EXPANDED_NODE_LIMIT, graphDensity.value === "core" ? CORE_EDGE_LIMIT : EXPANDED_EDGE_LIMIT));
const visibleNodes = computed(() => visibleGraph.value.nodes);
const visibleEdges = computed(() => visibleGraph.value.edges);
const visibleRelationRows = computed(() => {
  const ids = new Set(visibleNodes.value.map((n: any) => n.id));
  return relationRows.value.filter((r: any) => ids.has(str(r.from)) && ids.has(str(r.to)));
});

let _selectedId: string | null = null;
const selectedNodeId = {
  get value() { return _selectedId; },
  set value(v: string | null) { _selectedId = v; }
};
const selectedNode = computed(() => allGraphNodes.value.find((n: any) => n.id === _selectedId) ?? null);
const selectedVisibleRelations = computed(() => !selectedNode.value ? [] : visibleEdges.value.filter((e: any) => e.from === selectedNode.value?.id || e.to === selectedNode.value?.id));

watch(() => allGraphNodes.value.map((n: any) => n.id).join("|"), () => {
  if (!allGraphNodes.value.length) { _selectedId = null; return; }
  if (!_selectedId || !allGraphNodes.value.some((n: any) => n.id === _selectedId)) _selectedId = allGraphNodes.value[0]?.id ?? null;
});

function initCy() {
  if (!cyContainer.value) return;
  cy = cytoscape({
    container: cyContainer.value,
    style: [
      { selector: "node", style: { "background-color": (el: any) => TYPE_COLORS[el.data("type")] || "#95a5a6", label: "data(label)", "text-valign": "bottom", "text-halign": "center", "font-size": "11px", color: "#333", "text-margin-y": 6, width: 40, height: 40 } },
      { selector: "edge", style: { width: 2, "line-color": "#95a5a6", "target-arrow-color": "#95a5a6", "target-arrow-shape": "triangle", "curve-style": "bezier", label: "data(label)", "font-size": "10px", color: "#555", "text-rotation": "autorotate", "text-margin-y": -8 } },
      { selector: "node:selected", style: { "border-width": 3, "border-color": "#ee4c2c", "border-opacity": 0.8 } },
    ],
    layout: { name: "cose-bilkent", animate: true, animationDuration: 600, fit: true, idealEdgeLength: 120, nodeRepulsion: 8000, gravity: 0.3, nodeDimensionsIncludeLabels: true, randomize: true },
    zoom: 1, minZoom: 0.2, maxZoom: 3,
  });
  cy.on("tap", "node", (evt: any) => { _selectedId = evt.target.data("id"); });
  cy.on("dbltap", "node", (evt: any) => { const id = evt.target.data("id"); queryByText(id); });
}

function renderData() {
  if (!cy) return;
  cy.elements().remove();
  existingNodeIds.clear(); existingEdgeKeys.clear();
  for (const n of visibleNodes.value as any[]) {
    existingNodeIds.add(n.id);
    cy.add({ group: "nodes", data: { id: n.id, label: n.label, type: n.type || "其他" } });
  }
  for (const e of visibleEdges.value as any[]) {
    const key = `${e.from}||${e.type}||${e.to}`;
    if (existingEdgeKeys.has(key)) continue;
    existingEdgeKeys.add(key);
    cy.add({ group: "edges", data: { id: key, source: e.from, target: e.to, label: e.label, type: e.type } });
  }
  cy.layout({ name: "cose-bilkent", animate: true, animationDuration: 400, fit: true, idealEdgeLength: 120, nodeRepulsion: 8000, gravity: 0.3, nodeDimensionsIncludeLabels: true, randomize: false }).run();
}

watch([visibleNodes, visibleEdges], () => nextTick(() => renderData()));

function fitToScreen() { cy?.fit(undefined, 40); }
function zoomIn() { cy?.zoom(cy.zoom() * 1.3); }
function zoomOut() { cy?.zoom(cy.zoom() * 0.7); }

onMounted(() => { nextTick(() => initCy());  });
onBeforeUnmount(() => { cy?.destroy(); cy = null; });

async function refreshSources() { sourcesLoading.value = true; try { const r = await http.post("/ai/graph/sources", {}); sources.value = parseSources(r.data?.sources); } catch { sources.value = []; } finally { sourcesLoading.value = false; } }
async function queryGraph() {
  const q = queryForm.query.trim(); if (!q) return;
  querying.value = true; error.value = null; graphDensity.value = "core";
  try { queryResult.value = (await http.post("/ai/graph/query", { query: q })).data; sidebarTab.value = "detail"; } catch (e: any) { error.value = e?.response?.data?.message ?? e?.message ?? "查询失败"; }
  finally { querying.value = false; }
}
async function queryByText(t?: string) { const q = str(t); if (!q) return; queryForm.query = q; await queryGraph(); }
function clearQuery() { queryForm.query = ""; queryResult.value = null; _selectedId = null; graphDensity.value = "core"; error.value = null; }

function asArray(v: any) { return Array.isArray(v) ? v : []; }
function parseEntity(v: any): any { const i = isRecord(v) ? v : {}; return { id: str(i.id), type: str(i.type) || "实体", name: str(i.name ?? i.label ?? i.id), source_doc_ids: i.source_doc_ids || [] }; }
function parseRelation(v: any): any { const i = isRecord(v) ? v : {}; return { from: str(i.from ?? i.source ?? i.head), type: str(i.type ?? i.relation ?? i.label) || "相关", to: str(i.to ?? i.target ?? i.tail) }; }
function parseSources(v: any): GraphSource[] { return asArray(v).filter(isRecord).map((i: any) => ({ fileName: str(i.fileName ?? i.filename ?? i.name), status: str(i.status ?? i.Status), entityCount: Number(i.entityNodeCount ?? i.nodeCount) || 0, relationCount: Number(i.relationshipCount ?? i.entityEntityRelCount) || 0 })).filter((i: any) => i.fileName); }
function str(v: any) { return typeof v === "string" ? v : v == null ? "" : String(v); }
function isRecord(v: any): v is Record<string, unknown> { return typeof v === "object" && v !== null && !Array.isArray(v); }
function buildVisibleGraph(nodes: any[], edges: any[], focus: string, nl: number, el: number) {
  const deg = new Map<string, number>(); edges.forEach((e: any) => { deg.set(e.from, (deg.get(e.from) ?? 0) + 1); deg.set(e.to, (deg.get(e.to) ?? 0) + 1); });
  const sel = new Set<string>(); const sorted = [...nodes].sort((a: any, b: any) => (focus && b.label === focus ? 200 : 0) + (deg.get(b.id) ?? 0) - (focus && a.label === focus ? 200 : 0) - (deg.get(a.id) ?? 0));
  sorted.slice(0, nl).forEach((n: any) => sel.add(n.id));
  const ve = edges.filter((e: any) => sel.has(e.from) && sel.has(e.to)).slice(0, el);
  const en = new Set<string>(); ve.forEach((e: any) => { en.add(e.from); en.add(e.to); });
  return { nodes: sorted.filter((n: any) => en.has(n.id) || n.id === _selectedId).slice(0, nl), edges: ve };
}
</script>

<style>
.admin-graph-page {
  display: grid;
  grid-template-columns: 1fr 340px;
  height: calc(100vh - 72px);
  width: 100%;
  background: var(--bg-page);
}
</style>

<style scoped>
.graph-canvas-wrap {
  position: relative;
  background: linear-gradient(135deg, #b8dff5 5%, #e3f1fb 30%, #ffffff 70%);
  overflow: hidden;
}
.graph-canvas { width: 100%; height: 100%; }

.graph-toolbar {
  position: absolute; bottom: var(--space-4); left: 50%; transform: translateX(-50%);
  display: flex; align-items: center; gap: 4px;
  background: var(--bg-card); border: 1px solid var(--border-color);
  border-radius: 10px; padding: 6px 10px; box-shadow: var(--shadow-card); z-index: 10;
}
.graph-toolbar__btn {
  width: 32px; height: 32px; border: none; background: none;
  font-size: 16px; color: var(--text-secondary); cursor: pointer; border-radius: 6px;
  display: grid; place-items: center; transition: background var(--motion-fast);
}
.graph-toolbar__btn:hover { background: var(--bg-soft); }
.graph-toolbar__sep { width: 1px; height: 20px; background: var(--border-color); margin: 0 4px; }
.graph-toolbar__count { font-size: 12px; color: var(--text-tertiary); padding: 0 4px; }

/* Sidebar */
.graph-sidebar { display: flex; flex-direction: column; background: var(--bg-card); border-left: 1px solid var(--border-color); overflow: hidden; }
.graph-sidebar__tabs { display: flex; border-bottom: 1px solid var(--border-color); flex-shrink: 0; }
.graph-sidebar__tab {
  flex: 1; padding: 12px 8px; border: none; background: none;
  font-size: 13px; font-weight: 600; color: var(--text-tertiary); cursor: pointer;
  border-bottom: 2px solid transparent; transition: color var(--motion-fast), border-color var(--motion-fast);
}
.graph-sidebar__tab.active { color: var(--brand); border-bottom-color: var(--brand); }
.graph-sidebar__body { flex: 1; overflow-y: auto; padding: var(--space-4); }

/* Sources */
.tab-sources__head { display: flex; align-items: center; justify-content: space-between; margin-bottom: var(--space-3); font-weight: 700; }
.source-list { display: flex; flex-direction: column; gap: 6px; }
.source-chip { display: flex; flex-direction: column; gap: 2px; width: 100%; padding: 10px 12px; border: 1px solid var(--border-color); border-radius: 8px; background: var(--bg-soft); text-align: left; cursor: pointer; font-size: 12px; }
.source-chip:hover { border-color: var(--brand-weak); }
.source-chip span { color: var(--text-secondary); font-size: 11px; }

/* Detail */
.tab-detail { display: flex; flex-direction: column; gap: var(--space-3); }
.tab-detail__query { display: flex; flex-direction: column; gap: 8px; }
.tab-detail__density { display: flex; justify-content: center; }
.tab-detail__head h3 { margin: 0 0 var(--space-1); font-size: 18px; font-weight: 700; }
.tab-detail__relcount { font-size: 13px; color: var(--text-secondary); }
.tab-detail__section-title { font-size: 12px; font-weight: 700; color: var(--text-tertiary); margin: var(--space-3) 0 var(--space-2); }
.tab-detail__relations { display: flex; flex-direction: column; gap: 6px; }
.rel-chip { display: flex; align-items: center; justify-content: space-between; gap: 4px; width: 100%; padding: 8px 10px; border: 1px solid var(--border-color); border-radius: 8px; background: var(--bg-soft); text-align: center; cursor: pointer; font-size: 12px; }
.rel-chip:hover { border-color: var(--brand-weak); }
.rel-chip strong { padding: 2px 8px; border-radius: 8px; background: var(--brand-weak); color: var(--brand); font-size: 11px; }

/* Build */
.file-picker { display: grid; gap: 4px; padding: var(--space-3); border: 1px dashed var(--border-color); border-radius: 10px; background: var(--bg-soft); cursor: pointer; font-size: 13px; }
.file-picker:hover { border-color: var(--brand-weak); }
.file-picker input { display: none; }
.file-picker span { color: var(--text-secondary); font-size: 12px; }

.ui-empty { text-align: center; color: var(--text-tertiary); padding: var(--space-4) 0; font-size: 14px; }
</style>

.tab-detail__source { font-size: 12px; color: var(--text-secondary); display: flex; align-items: center; gap: 4px; flex-wrap: wrap; }
.source-doc-tag { display: inline-block; padding: 2px 8px; border-radius: 4px; background: #eff6ff; color: #1d4ed8; font-size: 11px; }
