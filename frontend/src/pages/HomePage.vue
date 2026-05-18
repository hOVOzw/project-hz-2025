<template>
  <div class="home">
    <!-- ====== Hero ====== -->
    <section class="home-hero">
      <!-- Background slideshow -->
      <div class="home-hero__slides">
        <div
          v-for="(img, i) in heroImages"
          :key="i"
          class="home-hero__slide"
          :class="{ 'is-active': heroIndex === i }"
          :style="{ backgroundImage: `url(${img})` }"
        ></div>
      </div>
      <!-- Overlay gradients -->
      <div class="home-hero__overlay"></div>
      <div class="home-hero__vignette"></div>

      <div class="home-hero__content">
        <img src="/logo.png" alt="智览杭州" class="home-hero__logo" />
        <h1>智览杭州</h1>
        <p>文旅智能导览系统 —— 用 AI 探索杭州的文化脉络</p>
        <div class="home-hero__cta">
          <el-button type="primary" size="large" round @click="router.push('/guide')">开始探索</el-button>
          <el-button size="large" round class="home-hero__cta-alt" @click="router.push('/routes')">查看路线</el-button>
        </div>
      </div>

      <!-- Slide indicators -->
      <div class="home-hero__indicators" v-if="heroImages.length > 1">
        <button
          v-for="(_, i) in heroImages"
          :key="i"
          class="home-hero__indicator"
          :class="{ 'is-active': heroIndex === i }"
          @click="heroIndex = i"
        ></button>
      </div>
    </section>

    <!-- ====== Feature Cards ====== -->
    <section class="home-section">
      <div class="home-section__head">
        <h2 v-if="auth.role === 'admin'">管理后台</h2>
        <h2 v-else>探索服务</h2>
      </div>

      <!-- User cards -->
      <div v-if="auth.role !== 'admin'" class="home-cards">
        <div v-for="card in userCards" :key="card.title" class="home-card" :class="card.variant" @click="router.push(card.path)">
          <div class="home-card__icon">{{ card.emoji }}</div>
          <h3>{{ card.title }}</h3>
          <p>{{ card.desc }}</p>
          <el-button :type="card.btnType" round size="small">{{ card.action }}</el-button>
        </div>
      </div>

      <!-- Admin cards -->
      <div v-else class="home-cards home-cards--admin">
        <div v-for="card in adminCards" :key="card.title" class="home-card home-card--admin" @click="router.push(card.path)">
          <div class="home-card__icon">{{ card.emoji }}</div>
          <h3>{{ card.title }}</h3>
          <p>{{ card.desc }}</p>
          <el-button type="info" round size="small">{{ card.action }}</el-button>
        </div>
      </div>
    </section>

    <!-- ====== Route Carousel (user only) ====== -->
    <section v-if="auth.role !== 'admin' && homeRoutes.length" class="home-section">
      <div class="home-section__head">
        <h2>精选路线</h2>
        <el-button text size="small" @click="router.push('/routes')">查看全部 →</el-button>
      </div>
      <div class="home-routes">
        <div
          v-for="route in homeRoutes"
          :key="route.id"
          class="home-route-card"
          @click="router.push('/routes')"
        >
          <div class="home-route-card__cover">
            <img v-if="route.coverPhoto" :src="route.coverPhoto" :alt="route.title" loading="lazy" />
            <div v-else class="home-route-card__cover-fb">{{ route.title[0] }}</div>
          </div>
          <div class="home-route-card__body">
            <span class="home-route-card__area">{{ route.areaName }}</span>
            <h4>{{ route.title }}</h4>
            <p>{{ route.subtitle }}</p>
            <div class="home-route-card__meta">
              <span>{{ route.poiCount }} 个景点</span>
              <span>约 {{ route.estimatedHours }} 小时</span>
            </div>
          </div>
        </div>
      </div>
    </section>
  </div>
</template>

<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from "vue";
import { useRouter } from "vue-router";
import { useAuthStore } from "../stores/auth";
import { http } from "../api/http";

const router = useRouter();
const auth = useAuthStore();

interface RouteItem {
  id: number; title: string; subtitle: string; coverPhoto: string;
  poiCount: number; estimatedHours: number; areaName: string;
  pois: { id: string; name: string; photoUrl: string; sortOrder: number }[];
}

const homeRoutes = ref<RouteItem[]>([]);
const heroImages = ref<string[]>([]);
const heroIndex = ref(0);
let heroTimer: ReturnType<typeof setInterval> | null = null;

onMounted(async () => {
  try {
    const resp = await http.get<RouteItem[]>("/api/routes");
    const all = Array.isArray(resp.data) ? resp.data : [];
    homeRoutes.value = all.slice(0, 4);
    // Collect cover photos for hero slideshow
    const photos = all.map(r => r.coverPhoto).filter(Boolean).slice(0, 5);
    heroImages.value = photos.length ? photos : [];
    if (photos.length > 1) {
      heroTimer = setInterval(() => {
        heroIndex.value = (heroIndex.value + 1) % photos.length;
      }, 5000);
    }
  } catch { /* silent */ }
});

onBeforeUnmount(() => { if (heroTimer) clearInterval(heroTimer); });

const userCards = [
  { title: "智能问答", emoji: "💬", desc: "基于文旅知识库的自然语言问答，带来源追溯与知识路径", action: "进入问答", path: "/guide", variant: "home-card--qa", btnType: "primary" as const },
  { title: "图谱探索", emoji: "🔗", desc: "可视化浏览景点、人物、地点之间的文化关联网络", action: "探索图谱", path: "/explore", variant: "home-card--graph", btnType: "success" as const },
  { title: "主题路线", emoji: "🗺️", desc: "精选杭州一日游路线，真实 POI 数据驱动，步行时间实测", action: "查看路线", path: "/routes", variant: "home-card--routes", btnType: "warning" as const },
  { title: "问答历史", emoji: "📋", desc: "回顾过往问答记录，追溯每条回答的知识来源", action: "查看历史", path: "/history", variant: "home-card--history", btnType: "info" as const },
];

const adminCards = [
  { title: "知识库管理", emoji: "📁", desc: "上传文旅文档，自动解析构建索引与知识图谱", action: "进入后台", path: "/admin/docs" },
  { title: "图谱展示", emoji: "🛠️", desc: "管理知识图谱、查看反馈、系统审计", action: "管理后台", path: "/admin" },
];
</script>

<style>
.home {
  width: 100%;
}

/* Hero secondary CTA — transparent on dark bg */
.home-hero__cta-alt {
  background: transparent !important;
  border: 1px solid rgba(255,255,255,0.35) !important;
  color: #fff !important;
}
.home-hero__cta-alt:hover {
  background: rgba(255,255,255,0.1) !important;
  border-color: rgba(255,255,255,0.6) !important;
  color: #fff !important;
}
</style>

<style scoped>
/* ===== Hero ===== */
.home-hero {
  position: relative;
  min-height: 520px;
  display: flex; align-items: center; justify-content: center;
  text-align: center; overflow: hidden;
  background: #091420; /* fallback */
}

/* Slideshow */
.home-hero__slides { position: absolute; inset: 0; }
.home-hero__slide {
  position: absolute; inset: 0;
  background-size: cover; background-position: center;
  opacity: 0; transform: scale(1.08);
  transition: opacity 1.5s ease, transform 3s ease;
}
.home-hero__slide.is-active { opacity: 1; transform: scale(1); }

/* Overlay layers */
.home-hero__overlay {
  position: absolute; inset: 0;
  background: linear-gradient(180deg, rgba(9,20,32,0.55) 0%, rgba(9,20,32,0.35) 40%, rgba(9,20,32,0.65) 100%);
  z-index: 1;
}
.home-hero__vignette {
  position: absolute; inset: 0;
  background: radial-gradient(ellipse at center, transparent 50%, rgba(9,20,32,0.5) 100%);
  z-index: 1;
}

.home-hero__content { position: relative; z-index: 2; padding: 100px var(--space-6) 90px; }
.home-hero__logo {
  width: 80px; height: 80px; border-radius: 20px; margin-bottom: var(--space-4);
  box-shadow: 0 0 40px rgba(238,76,44,0.4), 0 0 80px rgba(238,76,44,0.15);
}
.home-hero__content h1 {
  margin: 0 0 var(--space-2); font-size: 42px; font-weight: 800; color: #fff;
  letter-spacing: 0.05em; text-shadow: 0 2px 30px rgba(0,0,0,0.5);
}
.home-hero__content p { margin: 0 0 var(--space-5); font-size: 17px; color: rgba(255,255,255,0.7); text-shadow: 0 1px 10px rgba(0,0,0,0.3); }
.home-hero__cta { display: flex; gap: 14px; justify-content: center; flex-wrap: wrap; }

/* Slide indicators */
.home-hero__indicators {
  position: absolute; bottom: 28px; left: 50%; transform: translateX(-50%);
  display: flex; gap: 8px; z-index: 2;
}
.home-hero__indicator {
  width: 8px; height: 8px; border-radius: 50%; border: 1px solid rgba(255,255,255,0.4);
  background: transparent; cursor: pointer; padding: 0;
  transition: background 0.3s, border-color 0.3s, transform 0.3s;
}
.home-hero__indicator.is-active { background: #fff; border-color: #fff; transform: scale(1.3); }
.home-hero__indicator:hover { border-color: #fff; }

/* ===== Sections ===== */
.home-section {
  max-width: 1180px;
  margin: 0 auto;
  padding: var(--space-6) var(--space-4);
}
.home-section__head {
  display: flex; align-items: center; justify-content: space-between;
  margin-bottom: var(--space-5);
}
.home-section__head h2 {
  margin: 0; font-size: 22px; font-weight: 700;
  display: flex; align-items: center; gap: var(--space-2);
}
.home-section__head h2::before {
  content: ""; display: inline-block;
  width: 4px; height: 22px; border-radius: 2px;
  background: var(--brand);
}

/* ===== Feature Cards ===== */
.home-cards {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: var(--space-4);
}
.home-cards--admin { grid-template-columns: repeat(2, 1fr); }

.home-card {
  background: var(--bg-card); border: 1px solid var(--border-color);
  border-radius: 14px; padding: var(--space-5);
  cursor: pointer;
  transition: transform 0.25s cubic-bezier(0.16,1,0.3,1), box-shadow 0.25s cubic-bezier(0.16,1,0.3,1);
  display: flex; flex-direction: column; gap: var(--space-2);
  position: relative; overflow: hidden;
}
/* Subtle top accent bar instead of left border */
.home-card::before {
  content: ""; position: absolute; top: 0; left: 0; right: 0; height: 3px;
  border-radius: 3px 3px 0 0; transition: height 0.2s;
}
.home-card:hover { transform: translateY(-4px); box-shadow: 0 12px 32px rgba(15,23,42,0.1); }
.home-card:hover::before { height: 5px; }
.home-card--admin { border: 1px dashed var(--border-color); background: var(--bg-soft); }

.home-card__icon {
  width: 48px; height: 48px; border-radius: 14px;
  display: grid; place-items: center; font-size: 24px;
  margin-bottom: var(--space-1);
}
.home-card--qa .home-card__icon     { background: linear-gradient(135deg, #fff1ed, #ffd9cf); }
.home-card--graph .home-card__icon  { background: linear-gradient(135deg, #eafaf1, #d5f5e3); }
.home-card--routes .home-card__icon { background: linear-gradient(135deg, #fef9e7, #fdebd0); }
.home-card--history .home-card__icon{ background: linear-gradient(135deg, #ebf5fb, #d4e6f1); }
.home-card--admin .home-card__icon  { background: var(--bg-muted); }

.home-card h3 { margin: 0; font-size: 17px; font-weight: 700; }
.home-card p { margin: 0; font-size: 13px; color: var(--text-secondary); line-height: 1.6; flex: 1; }
.home-card .el-button { align-self: flex-start; margin-top: var(--space-2); font-weight: 600; }

/* Top bar colors */
.home-card--qa::before     { background: var(--brand); }
.home-card--graph::before  { background: var(--success); }
.home-card--routes::before { background: var(--warning); }
.home-card--history::before{ background: var(--info); }
.home-card--admin::before  { background: var(--text-tertiary); }

/* ===== Route Cards Row ===== */
.home-routes {
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: var(--space-4);
}
.home-route-card {
  background: var(--bg-card); border: 1px solid var(--border-color);
  border-radius: 14px; overflow: hidden; cursor: pointer;
  transition: transform 0.25s cubic-bezier(0.16,1,0.3,1), box-shadow 0.25s cubic-bezier(0.16,1,0.3,1);
}
.home-route-card:hover { transform: translateY(-4px); box-shadow: 0 12px 32px rgba(15,23,42,0.1); }
.home-route-card__cover { height: 150px; overflow: hidden; background: linear-gradient(135deg, #e8eaed, #d2d6dc); position: relative; }
.home-route-card__cover img { width: 100%; height: 100%; object-fit: cover; transition: transform 0.4s ease; }
.home-route-card:hover .home-route-card__cover img { transform: scale(1.05); }
.home-route-card__cover-fb { width: 100%; height: 100%; display: grid; place-items: center; font-size: 40px; font-weight: 800; color: var(--brand-soft); background: linear-gradient(135deg, var(--brand-weak), #fff3e0); }
.home-route-card__body { padding: var(--space-4); display: flex; flex-direction: column; gap: 6px; }
.home-route-card__area { font-size: 11px; color: var(--brand); background: var(--brand-weak); display: inline-block; align-self: flex-start; padding: 2px 10px; border-radius: 10px; font-weight: 600; }
.home-route-card__body h4 { margin: 0; font-size: 15px; font-weight: 700; color: var(--text-primary); }
.home-route-card__body p { margin: 0; font-size: 12px; color: var(--text-secondary); line-height: 1.5; }
.home-route-card__meta { display: flex; gap: var(--space-3); font-size: 11px; color: var(--text-tertiary); padding-top: var(--space-1); border-top: 1px solid var(--bg-soft); }

/* Card entrance animation */
.home-card, .home-route-card {
  animation: home-fade-up 0.5s ease both;
}
.home-card:nth-child(2), .home-route-card:nth-child(2) { animation-delay: 0.05s; }
.home-card:nth-child(3), .home-route-card:nth-child(3) { animation-delay: 0.1s; }
.home-card:nth-child(4), .home-route-card:nth-child(4) { animation-delay: 0.15s; }
@keyframes home-fade-up {
  from { opacity: 0; transform: translateY(16px); }
  to { opacity: 1; transform: translateY(0); }
}

@media (max-width: 900px) {
  .home-cards { grid-template-columns: repeat(2, 1fr); }
  .home-routes { grid-template-columns: repeat(2, 1fr); }
}
@media (max-width: 560px) {
  .home-cards { grid-template-columns: 1fr; }
  .home-routes { grid-template-columns: repeat(2, 1fr); }
  .home-hero { min-height: 400px; }
  .home-hero__content { padding: 60px var(--space-4) 70px; }
  .home-hero__content h1 { font-size: 28px; }
  .home-hero__logo { width: 60px; height: 60px; }
}
</style>
