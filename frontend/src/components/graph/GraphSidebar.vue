<template>
  <aside class="graph-sidebar">
    <div class="graph-sidebar__tabs">
      <button
        v-for="t in tabs"
        :key="t.key"
        class="graph-sidebar__tab"
        :class="{ active: activeTab === t.key }"
        @click="activeTab = t.key"
      >{{ t.label }}</button>
    </div>

    <div class="graph-sidebar__body">
      <!-- Detail Tab -->
      <div v-if="activeTab === 'detail'" class="tab-detail">
        <template v-if="selectedNode">
          <div class="tab-detail__head">
            <h3>{{ selectedNode.data.label || selectedNode.data.id }}</h3>
            <span
              class="tab-detail__type"
              :style="{ background: typeColor(selectedNode.data.type), color: '#fff' }"
            >{{ mapTypeLabel(selectedNode.data.type) }}</span>
          </div>

          <div v-if="Object.keys(selectedNode.data.properties || {}).length" class="tab-detail__props">
            <div
              v-for="(val, key) in selectedNode.data.properties"
              :key="key"
              class="tab-detail__prop"
            >
              <span class="tab-detail__prop-key">{{ key }}</span>
              <span class="tab-detail__prop-val">{{ val }}</span>
            </div>
          </div>

          <div v-if="relatedEntities.length" class="tab-detail__section">
            <div class="tab-detail__section-title">关联实体</div>
            <div class="tab-detail__chips">
              <span
                v-for="r in relatedEntities"
                :key="r.id"
                class="tab-detail__chip"
                @click="props.onFocusNode(r.id)"
              >{{ r.label || r.name }}</span>
            </div>
          </div>

          <div v-if="relPaths.length" class="tab-detail__section">
            <div class="tab-detail__section-title">图谱路径</div>
            <div class="tab-detail__path-list">
              <div v-for="(p, i) in relPaths" :key="i" class="tab-detail__path">
                {{ p.from }} <span class="tab-detail__path-type">{{ p.type }}</span> {{ p.to }}
              </div>
            </div>
          </div>

          <div class="tab-detail__actions">
            <el-button type="primary" size="small" :loading="props.loading" @click="props.onExpandNode(selectedNode)">展开邻居</el-button>
            <el-button size="small" @click="props.onAskAbout(selectedNode)">去问答</el-button>
          </div>
        </template>
        <div v-else class="graph-sidebar__empty">
          <p>点击画布中的节点查看详情</p>
        </div>
      </div>

      <!-- Search Tab -->
      <div v-if="activeTab === 'search'" class="tab-search">
        <div class="tab-search__row">
          <el-input
            v-model="searchQuery"
            placeholder="搜索景点、人物、朝代..."
            size="large"
            clearable
            @keyup.enter="doSearch"
          />
          <el-button type="primary" size="large" :loading="props.loading" @click="doSearch">搜索</el-button>
        </div>

        <div class="tab-search__hero">
          <div class="tab-search__hero-icon">🏯</div>
          <p>探索杭州文化知识图谱</p>
          <p class="tab-search__hero-sub">搜索景点、人物、朝代，发现隐藏的文化脉络</p>
        </div>

        <div class="tab-search__section">
          <div class="tab-search__section-title">热门探索</div>
          <div class="tab-search__tags">
            <span
              v-for="tag in hotTags"
              :key="tag"
              class="tab-search__tag"
              @click="props.onSearch(tag)"
            >{{ tag }}</span>
          </div>
        </div>

      </div>

    </div>
  </aside>
</template>

<script setup lang="ts">
import { ref } from "vue";

const props = defineProps<{
  selectedNode: any;
  relatedEntities: { id: string; label?: string; name?: string }[];
  relPaths: { from: string; type: string; to: string }[];
  loading: boolean;
  onSearch: (query: string) => void;
  onExpandNode: (node: any) => void;
  onAskAbout: (node: any) => void;
  onFocusNode: (id: string) => void;
}>();

const activeTab = ref("search");
const searchQuery = ref("");
const tabs = [
  { key: "detail", label: "详情" },
  { key: "search", label: "搜索" },
];

const hotTags = ["西湖", "灵隐寺", "苏东坡", "南宋", "杭州", "雷峰塔", "龙井", "白堤"];

const typeFilters = [
  { value: "景点", label: "景点", color: "#e74c3c" },
  { value: "人物", label: "人物", color: "#3498db" },
  { value: "朝代", label: "朝代", color: "#9b59b6" },
  { value: "事件", label: "事件", color: "#e67e22" },
  { value: "地点", label: "地点", color: "#2ecc71" },
  { value: "Landmark", label: "景点", color: "#e74c3c" },
  { value: "Person", label: "人物", color: "#3498db" },
  { value: "Dynasty", label: "朝代", color: "#9b59b6" },
  { value: "Event", label: "事件", color: "#e67e22" },
  { value: "Location", label: "地点", color: "#2ecc71" },
  { value: "Address", label: "地点", color: "#2ecc71" },
  { value: "Query", label: "搜索词", color: "#ee4c2c" },
];

function typeColor(type: string): string {
  const found = typeFilters.find(t => t.value === type);
  return found ? found.color : "#95a5a6";
}

function mapTypeLabel(type: string): string {
  const found = typeFilters.find(t => t.value === type);
  return found ? found.label : (type || "未知");
}

function doSearch() {
  const q = searchQuery.value.trim();
  if (q) props.onSearch(q);
}

</script>

<style scoped>
.graph-sidebar {
  display: flex;
  flex-direction: column;
  height: 100%;
  background: var(--bg-card);
  border-left: 1px solid var(--border-color);
  overflow: hidden;
}

.graph-sidebar__tabs {
  display: flex;
  border-bottom: 1px solid var(--border-color);
  flex-shrink: 0;
}
.graph-sidebar__tab {
  flex: 1;
  padding: 12px 8px;
  border: none;
  background: none;
  font-size: 13px;
  font-weight: 600;
  color: var(--text-tertiary);
  cursor: pointer;
  border-bottom: 2px solid transparent;
  transition: color var(--motion-fast), border-color var(--motion-fast);
}
.graph-sidebar__tab.active {
  color: var(--brand);
  border-bottom-color: var(--brand);
}
.graph-sidebar__tab:hover {
  color: var(--text-secondary);
}

.graph-sidebar__body {
  flex: 1;
  overflow-y: auto;
  padding: var(--space-4);
}

.graph-sidebar__empty {
  text-align: center;
  color: var(--text-tertiary);
  padding: var(--space-6) 0;
  font-size: 14px;
}

/* Detail tab */
.tab-detail { display: flex; flex-direction: column; gap: var(--space-4); }
.tab-detail__head h3 {
  margin: 0 0 var(--space-1);
  font-size: 20px;
  font-weight: 700;
  color: var(--text-primary);
}
.tab-detail__type {
  display: inline-block;
  padding: 2px 10px;
  border-radius: 10px;
  font-size: 12px;
  font-weight: 600;
}
.tab-detail__props { display: flex; flex-direction: column; gap: 4px; }
.tab-detail__prop { display: flex; gap: var(--space-2); font-size: 13px; }
.tab-detail__prop-key { color: var(--text-tertiary); min-width: 60px; flex-shrink: 0; }
.tab-detail__prop-val { color: var(--text-primary); word-break: break-all; }
.tab-detail__section { }
.tab-detail__section-title { font-size: 12px; color: var(--text-tertiary); margin-bottom: 6px; font-weight: 600; }
.tab-detail__chips { display: flex; flex-wrap: wrap; gap: 6px; }
.tab-detail__chip {
  font-size: 12px;
  padding: 2px 10px;
  background: var(--bg-soft);
  border-radius: 10px;
  cursor: pointer;
  transition: background var(--motion-fast);
}
.tab-detail__chip:hover { background: var(--brand-weak); color: var(--brand); }
.tab-detail__path-list { display: flex; flex-direction: column; gap: 4px; }
.tab-detail__path { font-size: 12px; color: var(--text-secondary); }
.tab-detail__path-type { color: var(--brand); font-weight: 600; }
.tab-detail__actions { display: flex; gap: var(--space-2); padding-top: var(--space-2); }

/* Search tab */
.tab-search { display: flex; flex-direction: column; gap: var(--space-4); }
.tab-search__row { display: flex; gap: 8px; }
.tab-search__row .el-input { flex: 1; }
.tab-search__hero {
  text-align: center;
  padding: var(--space-3) 0;
}
.tab-search__hero-icon {
  font-size: 48px;
  margin-bottom: var(--space-2);
  line-height: 1;
}
.tab-search__hero p {
  margin: 0;
  font-size: 15px;
  font-weight: 700;
  color: var(--text-primary);
}
.tab-search__hero-sub {
  margin-top: 4px !important;
  font-size: 12px !important;
  font-weight: 400 !important;
  color: var(--text-tertiary) !important;
}
.tab-search__section { }
.tab-search__section-title { font-size: 12px; color: var(--text-tertiary); margin-bottom: 8px; font-weight: 600; }
.tab-search__tags { display: flex; flex-wrap: wrap; gap: 6px; }
.tab-search__tag {
  font-size: 13px;
  padding: 4px 14px;
  background: var(--bg-soft);
  border-radius: 14px;
  cursor: pointer;
  transition: background var(--motion-fast), color var(--motion-fast);
  user-select: none;
}
.tab-search__tag:hover { background: var(--brand-weak); color: var(--brand); }
</style>
