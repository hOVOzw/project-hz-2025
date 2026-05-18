<template>
  <div class="theme-routes--wide">
  <PageScaffold
    title="主题路线"
    subtitle="精选杭州一日游路线，按片区与主题自动编排"
    single-column
  >
    <!-- Search -->
    <div class="routes-searchbar" v-if="routes.length">
      <el-input v-model="search" placeholder="搜索路线、片区或景点..." clearable class="routes-searchbar__input" size="large" :prefix-icon="Search" />
      <span class="routes-searchbar__count">{{ filteredRoutes.length }} / {{ routes.length }} 条路线</span>
    </div>

    <div v-if="filteredRoutes.length" class="carousel-wrap">
      <button
        class="carousel-arrow carousel-arrow--left"
        :class="{ 'is-edge': scrolledStart }"
        @click="scrollBy(-1)"
        aria-label="上一张"
      >
        <span class="carousel-arrow__icon">‹</span>
      </button>
      <button
        class="carousel-arrow carousel-arrow--right"
        :class="{ 'is-edge': scrolledEnd }"
        @click="scrollBy(1)"
        aria-label="下一张"
      >
        <span class="carousel-arrow__icon">›</span>
      </button>

      <div class="carousel" ref="carouselRef" @scroll="onScroll">
        <!-- Left spacer so first card can snap to center -->
        <div class="carousel-spacer"></div>
        <div
          v-for="(route, idx) in filteredRoutes"
          :key="route.id"
          class="carousel-card"
          :class="{ 'carousel-card--spot': activeIndex === idx }"
          :ref="el => setCardRef(el, idx)"
          @click="openPanel(idx)"
        >
          <!-- Cover photo -->
          <div class="carousel-card__cover">
            <img
              v-if="route.coverPhoto"
              :src="route.coverPhoto"
              :alt="route.title"
              class="carousel-card__cover-img"
              loading="lazy"
            />
            <div v-else class="carousel-card__cover-fb">{{ route.title[0] }}</div>
          </div>
          <div class="carousel-card__head">
            <span class="carousel-card__area">{{ route.areaName }}</span>
            <h3>{{ route.title }}</h3>
            <p>{{ route.subtitle }}</p>
          </div>
          <div class="carousel-card__pois">
            <div
              v-for="poi in route.pois.slice(0, 4)"
              :key="poi.id"
              class="carousel-card__poi"
            >
              <span class="carousel-card__poi-num">{{ poi.sortOrder }}</span>
              <div class="carousel-card__poi-body">
                <span class="carousel-card__poi-name">{{ poi.name }}</span>
                <span class="carousel-card__poi-rating" v-if="poi.rating">{{ poi.rating }}★</span>
              </div>
            </div>
            <div v-if="route.pois.length > 4" class="carousel-card__more">
              +{{ route.pois.length - 4 }} 个景点...
            </div>
          </div>
          <div class="carousel-card__meta">
            <span>{{ route.poiCount }} 个景点</span>
            <span>约 {{ route.estimatedHours }} 小时</span>
          </div>
        </div>
        <!-- Right spacer so last card can snap to center -->
        <div class="carousel-spacer"></div>
      </div>

      <!-- Result indicator -->
      <div class="carousel-result-info" v-if="search && filteredRoutes.length > 1">
        第 {{ activeIndex + 1 }} / {{ filteredRoutes.length }} 个结果
      </div>

      <!-- Dot indicators -->
      <div class="carousel-dots">
        <button
          v-for="(_r, idx) in filteredRoutes"
          :key="idx"
          class="carousel-dot"
          :class="{ 'is-active': activeIndex === idx }"
          @click="scrollToCard(idx)"
          :aria-label="`第 ${idx + 1} 条路线`"
        ></button>
      </div>
    </div>

    <div v-else-if="!loading && routes.length === 0" class="ui-empty">
      <p>暂无推荐路线，请先采集 POI 数据并生成路线</p>
    </div>
    <div v-else-if="!loading && filteredRoutes.length === 0" class="ui-empty">
      <p>搜索 "{{ search }}" 没有匹配的路线</p>
    </div>

    <div v-if="loading" class="ui-loading-block" style="height:240px"></div>

    <!-- Bottom panel -->
    <Teleport to="body">
      <Transition name="panel">
        <div v-if="panelVisible" class="panel-overlay" @click.self="closePanel">
          <div class="panel-sheet" @touchstart.passive @click.stop>
            <div class="panel-sheet__handle" @click="closePanel">
              <div class="panel-sheet__bar"></div>
            </div>
            <template v-if="activeRoute">
              <div class="panel-sheet__head">
                <h3>{{ activeRoute.title }}</h3>
                <p>{{ activeRoute.subtitle }}</p>
              </div>
              <div class="panel-sheet__list">
                <div
                  v-for="poi in activeRoute.pois"
                  :key="poi.id"
                  class="panel-sheet__item"
                >
                  <div class="panel-sheet__item-thumb">
                    <img v-if="poi.photoUrl" :src="poi.photoUrl" :alt="poi.name" loading="lazy" />
                    <span v-else class="panel-sheet__item-thumb-fb">📍</span>
                  </div>
                  <span class="panel-sheet__item-num">{{ poi.sortOrder }}</span>
                  <div class="panel-sheet__item-body">
                    <span class="panel-sheet__item-name">{{ poi.name }}</span>
                    <span class="panel-sheet__item-addr">{{ poi.address }}</span>
                  </div>
                  <span class="panel-sheet__item-rating" v-if="poi.rating">{{ poi.rating }}★</span>
                  <span class="panel-sheet__item-time" v-if="poi.estimatedTime">{{ poi.estimatedTime }}</span>
                </div>
              </div>
            </template>
          </div>
        </div>
      </Transition>
    </Teleport>
  </PageScaffold>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, shallowRef, watch } from "vue";
import { ElMessage } from "element-plus";
import { Search } from "@element-plus/icons-vue";
import { http } from "../api/http";
import PageScaffold from "../components/PageScaffold.vue";

interface PoiSummary {
  id: string;
  name: string;
  address: string;
  rating: string;
  tagText: string;
  photoUrl: string;
  sortOrder: number;
  estimatedTime: string;
}

interface RouteItem {
  id: number;
  title: string;
  subtitle: string;
  coverPhoto: string;
  poiCount: number;
  estimatedHours: number;
  areaName: string;
  pois: PoiSummary[];
}

const routes = ref<RouteItem[]>([]);
const loading = ref(false);
const panelVisible = ref(false);
const activeIndex = ref(0);
const search = ref("");

const filteredRoutes = computed(() => {
  const q = search.value.trim().toLowerCase();
  if (!q) return routes.value;
  return routes.value.filter(r =>
    r.title.toLowerCase().includes(q) ||
    r.subtitle.toLowerCase().includes(q) ||
    r.areaName.toLowerCase().includes(q) ||
    r.pois.some(p => p.name.toLowerCase().includes(q) || (p.address && p.address.toLowerCase().includes(q)))
  );
});

// Reset position when search results change
watch(filteredRoutes, () => {
  activeIndex.value = 0;
  nextTick(() => {
    if (carouselRef.value) carouselRef.value.scrollLeft = 0;
  });
});
const scrolledStart = ref(true);
const scrolledEnd = ref(false);
const carouselRef = ref<HTMLElement | null>(null);
const cardRefs = shallowRef<(HTMLElement | null)[]>([]);

const activeRoute = computed(() => routes.value[activeIndex.value] ?? null);

function setCardRef(el: any, idx: number) {
  const list = cardRefs.value;
  list[idx] = el as HTMLElement | null;
}

function findClosestCard() {
  const wrap = carouselRef.value;
  if (!wrap) return;

  const center = wrap.scrollLeft + wrap.clientWidth / 2;
  let bestIdx = 0;
  let bestDist = Infinity;

  cardRefs.value.forEach((el, i) => {
    if (!el) return;
    const cardCenter = el.offsetLeft + el.offsetWidth / 2;
    const dist = Math.abs(cardCenter - center);
    if (dist < bestDist) {
      bestDist = dist;
      bestIdx = i;
    }
  });
  activeIndex.value = bestIdx;
}

let scrollTimer: ReturnType<typeof setTimeout> | null = null;
function onScroll() {
  if (scrollTimer) return;
  scrollTimer = setTimeout(() => {
    scrollTimer = null;
    const wrap = carouselRef.value;
    if (!wrap) return;
    scrolledStart.value = wrap.scrollLeft < 20;
    scrolledEnd.value = wrap.scrollLeft + wrap.clientWidth >= wrap.scrollWidth - 20;
    findClosestCard();
  }, 80);
}

function scrollBy(direction: number) {
  const wrap = carouselRef.value;
  if (!wrap) return;
  const cardWidth = 380 + 20; // card flex-basis + margins
  wrap.scrollBy({ left: direction * cardWidth, behavior: "smooth" });
}

function scrollToCard(idx: number) {
  const el = cardRefs.value[idx];
  if (!el || !carouselRef.value) return;
  const wrap = carouselRef.value;
  const target = el.offsetLeft - (wrap.clientWidth - el.offsetWidth) / 2;
  wrap.scrollTo({ left: target, behavior: "smooth" });
}

function openPanel(idx: number) {
  activeIndex.value = idx;
  panelVisible.value = true;
}

function closePanel() {
  panelVisible.value = false;
}

let resizeObserver: ResizeObserver | null = null;

onMounted(async () => {
  loading.value = true;
  try {
    const resp = await http.get<RouteItem[]>("/api/routes");
    routes.value = Array.isArray(resp.data) ? resp.data : [];
    await nextTick();
    // Set card refs array size
    cardRefs.value = new Array(routes.value.length).fill(null);
  } catch {
    ElMessage.error("加载路线失败");
  } finally {
    loading.value = false;
  }

  const wrap = carouselRef.value;
  if (wrap) {
    resizeObserver = new ResizeObserver(() => findClosestCard());
    resizeObserver.observe(wrap);
    // Initial center check
    setTimeout(findClosestCard, 200);
  }
});

onBeforeUnmount(() => {
  resizeObserver?.disconnect();
  if (scrollTimer) clearTimeout(scrollTimer);
});
</script>

<style>
/* Override page max-width for theme routes (carousel needs room) */
.theme-routes--wide .page-wrap {
  max-width: 1400px;
}
</style>

<style scoped>
/* === Search === */
.routes-searchbar { display: flex; align-items: center; gap: var(--space-4); margin-bottom: var(--space-3); }
.routes-searchbar__input { max-width: 420px; }
.routes-searchbar__count { font-size: 13px; color: var(--text-tertiary); white-space: nowrap; }

/* === Carousel container === */
.carousel-wrap {
  position: relative;
  margin: var(--space-3) calc(-1 * var(--space-4)) 0;
}

/* === Arrow buttons === */
.carousel-arrow {
  position: absolute;
  top: 50%;
  transform: translateY(-50%);
  z-index: 5;
  width: 42px;
  height: 42px;
  border-radius: 50%;
  border: 1px solid var(--border-color);
  background: var(--bg-card);
  color: var(--text-primary);
  cursor: pointer;
  display: grid;
  place-items: center;
  box-shadow: var(--shadow-card);
  transition:
    opacity var(--motion-fast) var(--motion-ease-out),
    transform var(--motion-fast) var(--motion-ease-out),
    box-shadow var(--motion-fast) var(--motion-ease-out);
}
.carousel-arrow:hover {
  box-shadow: var(--shadow-hover);
  transform: translateY(-50%) scale(1.08);
}
.carousel-arrow:active {
  transform: translateY(-50%) scale(0.95);
}
.carousel-arrow.is-edge {
  opacity: 0.3;
  pointer-events: none;
}
.carousel-arrow--left {
  left: 8px;
}
.carousel-arrow--right {
  right: 8px;
}
.carousel-arrow__icon {
  font-size: 26px;
  font-weight: 300;
  line-height: 1;
  color: var(--text-secondary);
  user-select: none;
}

/* === Carousel track === */
.carousel {
  display: flex;
  gap: 0;
  overflow-x: auto;
  scroll-snap-type: x mandatory;
  -webkit-overflow-scrolling: touch;
  padding: var(--space-4) 0 var(--space-3);
  scrollbar-width: none;
}
.carousel::-webkit-scrollbar { display: none; }

.carousel-spacer {
  flex: 0 0 calc(50vw - 190px);
  scroll-snap-align: none;
  pointer-events: none;
}

/* === Card === */
.carousel-card {
  flex: 0 0 380px;
  scroll-snap-align: center;
  background: var(--bg-card);
  border: 2px solid var(--border-color);
  border-radius: var(--radius-md);
  padding: var(--space-5);
  cursor: pointer;
  transition:
    transform var(--motion-slow) var(--motion-ease-out),
    box-shadow var(--motion-slow) var(--motion-ease-out),
    border-color var(--motion-slow) var(--motion-ease-out);
  display: flex;
  flex-direction: column;
  gap: var(--space-3);
  user-select: none;
  transform: scale(0.9);
  margin: 0 10px;
}
.carousel-card:hover {
  transform: scale(0.95);
}
.carousel-card--spot {
  transform: scale(1);
  border-color: var(--brand);
  box-shadow: 0 0 0 4px var(--brand-weak), var(--shadow-hover);
}

/* === Result counter === */
.carousel-result-info {
  text-align: center;
  font-size: 13px;
  color: var(--brand);
  font-weight: 600;
  padding: var(--space-1) 0;
}

/* === Dot indicators === */
.carousel-dots {
  display: flex;
  justify-content: center;
  gap: 8px;
  padding-bottom: var(--space-3);
}
.carousel-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  border: none;
  background: var(--border-color);
  cursor: pointer;
  padding: 0;
  transition:
    background var(--motion-fast) var(--motion-ease-out),
    transform var(--motion-fast) var(--motion-ease-out);
}
.carousel-dot.is-active {
  background: var(--brand);
  transform: scale(1.4);
}
.carousel-dot:hover {
  background: var(--border-strong);
}

/* === Card cover photo === */
.carousel-card__cover {
  height: 160px;
  margin: calc(-1 * var(--space-5)) calc(-1 * var(--space-5)) 0;
  overflow: hidden;
  border-radius: var(--radius-md) var(--radius-md) 0 0;
  background: linear-gradient(135deg, #e8eaed, #d2d6dc);
}
.carousel-card__cover-img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}
.carousel-card__cover-fb {
  width: 100%;
  height: 100%;
  display: grid;
  place-items: center;
  font-size: 48px;
  font-weight: 800;
  color: var(--brand-soft);
  background: linear-gradient(135deg, var(--brand-weak), #fff3e0);
}

/* === Card header === */
.carousel-card__head {
  display: flex;
  flex-direction: column;
  gap: var(--space-1);
}
.carousel-card__area {
  font-size: 12px;
  color: var(--brand);
  background: var(--brand-weak);
  display: inline-block;
  align-self: flex-start;
  padding: 2px 10px;
  border-radius: 10px;
  font-weight: 600;
}
.carousel-card__head h3 {
  margin: 0;
  font-size: 21px;
  font-weight: 700;
  color: var(--text-primary);
}
.carousel-card__head p {
  margin: 0;
  font-size: 13px;
  color: var(--text-secondary);
}

/* === POI timeline === */
.carousel-card__pois {
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.carousel-card__poi {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 7px 10px;
  background: var(--bg-soft);
  border-radius: 6px;
}
.carousel-card__poi-num {
  width: 26px;
  height: 26px;
  border-radius: 50%;
  background: var(--brand);
  color: #fff;
  display: grid;
  place-items: center;
  font-size: 13px;
  font-weight: 700;
  flex-shrink: 0;
}
.carousel-card__poi-body {
  flex: 1;
  display: flex;
  align-items: center;
  justify-content: space-between;
  min-width: 0;
}
.carousel-card__poi-name {
  font-size: 14px;
  font-weight: 600;
  color: var(--text-primary);
}
.carousel-card__poi-rating {
  font-size: 12px;
  color: var(--accent-gold);
  flex-shrink: 0;
}
.carousel-card__more {
  text-align: center;
  font-size: 12px;
  color: var(--text-tertiary);
  padding-top: 2px;
}

/* === Card footer === */
.carousel-card__meta {
  display: flex;
  gap: var(--space-4);
  font-size: 13px;
  color: var(--text-tertiary);
  padding-top: var(--space-2);
  border-top: 1px solid var(--border-color);
}

/* === Bottom panel === */
.panel-overlay {
  position: fixed;
  inset: 0;
  z-index: 1000;
  background: rgba(0, 0, 0, 0.35);
  display: flex;
  align-items: flex-end;
}
.panel-sheet {
  width: 100%;
  max-height: 50vh;
  background: var(--bg-card);
  border-radius: 16px 16px 0 0;
  overflow-y: auto;
  padding: var(--space-3) var(--space-5) var(--space-5);
}
.panel-sheet__handle {
  display: flex;
  justify-content: center;
  padding: var(--space-1) 0 var(--space-3);
  cursor: pointer;
}
.panel-sheet__bar {
  width: 40px;
  height: 4px;
  background: var(--border-color);
  border-radius: 2px;
}
.panel-sheet__head {
  margin-bottom: var(--space-4);
}
.panel-sheet__head h3 {
  margin: 0 0 var(--space-1);
  font-size: 20px;
  font-weight: 700;
  color: var(--text-primary);
}
.panel-sheet__head p {
  margin: 0;
  font-size: 14px;
  color: var(--text-secondary);
}
.panel-sheet__list {
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.panel-sheet__item {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 8px 12px;
  background: var(--bg-soft);
  border-radius: 8px;
}
.panel-sheet__item-thumb {
  width: 48px;
  height: 48px;
  border-radius: 8px;
  overflow: hidden;
  flex-shrink: 0;
  background: var(--bg-muted);
}
.panel-sheet__item-thumb img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}
.panel-sheet__item-thumb-fb {
  width: 100%;
  height: 100%;
  display: grid;
  place-items: center;
  font-size: 20px;
  background: linear-gradient(135deg, var(--brand-weak), #fff3e0);
}

.panel-sheet__item-num {
  width: 28px;
  height: 28px;
  border-radius: 50%;
  background: var(--brand);
  color: #fff;
  display: grid;
  place-items: center;
  font-size: 13px;
  font-weight: 700;
  flex-shrink: 0;
}
.panel-sheet__item-body {
  flex: 1;
  display: flex;
  flex-direction: column;
  gap: 2px;
  min-width: 0;
}
.panel-sheet__item-name {
  font-size: 14px;
  font-weight: 600;
  color: var(--text-primary);
}
.panel-sheet__item-addr {
  font-size: 12px;
  color: var(--text-tertiary);
}
.panel-sheet__item-rating {
  font-size: 13px;
  color: var(--accent-gold);
  flex-shrink: 0;
}
.panel-sheet__item-time {
  font-size: 12px;
  color: var(--text-tertiary);
  flex-shrink: 0;
}

/* Panel transition */
.panel-enter-active,
.panel-leave-active {
  transition: opacity var(--motion-base) var(--motion-ease-out);
}
.panel-enter-active .panel-sheet,
.panel-leave-active .panel-sheet {
  transition: transform var(--motion-base) var(--motion-ease-out);
}
.panel-enter-from { opacity: 0; }
.panel-enter-from .panel-sheet { transform: translateY(100%); }
.panel-leave-to { opacity: 0; }
.panel-leave-to .panel-sheet { transform: translateY(100%); }

@media (max-width: 768px) {
  .carousel-spacer {
    flex: 0 0 calc(50vw - 160px);
  }
  .carousel-card {
    flex: 0 0 320px;
    margin: 0 6px;
  }
  .carousel-card__cover {
    height: 120px;
  }
}
</style>
