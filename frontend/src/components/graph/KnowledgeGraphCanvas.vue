<template>
  <div class="kg-canvas">
    <div v-if="!nodes.length" class="kg-canvas__empty">
      <slot name="empty" />
    </div>
    <div ref="cyContainer" class="kg-canvas__cy" :class="{ hidden: !nodes.length }"></div>

    <div v-if="nodes.length" class="kg-toolbar">
      <button class="kg-toolbar__btn" @click="fitToScreen" title="适应视口">⊞</button>
      <button class="kg-toolbar__btn" @click="zoomIn" title="放大">＋</button>
      <button class="kg-toolbar__btn" @click="zoomOut" title="缩小">－</button>
      <span class="kg-toolbar__sep"></span>
      <span class="kg-toolbar__count">{{ nodes.length }} 节点</span>
    </div>

  </div>
</template>

<script setup lang="ts">
import { nextTick, onBeforeUnmount, onMounted, ref, watch } from "vue";
import cytoscape, { type Core, type NodeSingular } from "cytoscape";
import coseBilkent from "cytoscape-cose-bilkent";
cytoscape.use(coseBilkent);

export interface KnowledgeGraphNode {
  id: string; label: string; type?: string;
  properties?: Record<string, any>;
}
export interface KnowledgeGraphEdge {
  from: string; to: string; type?: string; label?: string;
}

const props = defineProps<{
  nodes: KnowledgeGraphNode[];
  edges: KnowledgeGraphEdge[];
  focusLabel?: string;
  selectedNodeId?: string;
}>();

const emit = defineEmits<{
  (e: "select-node", id: string): void;
  (e: "activate-node", id: string): void;
}>();

const cyContainer = ref<HTMLElement | null>(null);
let cy: Core | null = null;

const TYPE_COLORS: Record<string, string> = {
  "景点": "#e74c3c", "人物": "#3498db", "朝代": "#9b59b6",
  "事件": "#e67e22", "地点": "#2ecc71",
  "Landmark": "#e74c3c", "Person": "#3498db", "Dynasty": "#9b59b6",
  "Event": "#e67e22", "Location": "#2ecc71", "Address": "#2ecc71",
  "ScenicSpot": "#e74c3c", "Culture": "#9b59b6",
  "Query": "#ee4c2c",
};
function nodeColor(type?: string) { return TYPE_COLORS[type || ""] || "#95a5a6"; }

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
      animate: true, animationDuration: 600, fit: true,
      idealEdgeLength: 120, nodeRepulsion: 8000, gravity: 0.3,
      nodeDimensionsIncludeLabels: true, randomize: true,
    },
    zoom: 1, minZoom: 0.2, maxZoom: 3,
  });

  cy.on("tap", "node", (evt: any) => {
    const id = evt.target.data("id");
    emit("select-node", id);
  });
  cy.on("dbltap", "node", (evt: any) => {
    const id = evt.target.data("id");
    emit("activate-node", id);
  });

  renderData();
}

function renderData() {
  if (!cy) return;
  cy.elements().remove();

  for (const n of props.nodes) {
    cy.add({
      group: "nodes",
      data: { id: n.id, label: n.label, type: n.type || "其他", properties: n.properties || {} },
    });
  }
  for (const e of props.edges) {
    cy.add({
      group: "edges",
      data: { id: `${e.from}||${e.type}||${e.to}`, source: e.from, target: e.to, label: e.label || e.type || "", type: e.type || "" },
    });
  }
  cy.layout({
    name: "cose-bilkent", animate: true, animationDuration: 400, fit: true,
    idealEdgeLength: 120, nodeRepulsion: 8000, gravity: 0.3,
    nodeDimensionsIncludeLabels: true, randomize: false,
  }).run();
}

watch(() => [props.nodes, props.edges], () => {
  nextTick(() => renderData());
}, { deep: true });

watch(() => props.selectedNodeId, (id) => {
  if (!cy || !id) return;
  const node = cy.getElementById(id);
  if (node.length) {
    cy.animate({ center: { eles: node }, zoom: 1.5, duration: 400 });
    node.select();
  }
});

function fitToScreen() { cy?.fit(undefined, 40); }
function zoomIn() { cy?.zoom(cy.zoom() * 1.3); }
function zoomOut() { cy?.zoom(cy.zoom() * 0.7); }

onMounted(() => nextTick(() => initCy()));
onBeforeUnmount(() => { cy?.destroy(); cy = null; });
</script>

<style scoped>
.kg-canvas {
  position: relative;
  min-height: 400px;
  height: 60vh;
  background: var(--bg-page);
  border: 1px solid var(--border-color);
  border-radius: var(--radius-md);
  overflow: hidden;
}
.kg-canvas__empty { height: 100%; }
.kg-canvas__cy { width: 100%; height: 100%; }
.kg-canvas__cy.hidden { visibility: hidden; height: 0; }

.kg-toolbar {
  position: absolute;
  bottom: var(--space-3);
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
.kg-toolbar__btn {
  width: 32px; height: 32px;
  border: none; background: none;
  font-size: 16px; color: var(--text-secondary);
  cursor: pointer; border-radius: 6px;
  display: grid; place-items: center;
  transition: background var(--motion-fast);
}
.kg-toolbar__btn:hover { background: var(--bg-soft); }
.kg-toolbar__sep { width: 1px; height: 20px; background: var(--border-color); margin: 0 4px; }
.kg-toolbar__count { font-size: 12px; color: var(--text-tertiary); padding: 0 4px; }
</style>
