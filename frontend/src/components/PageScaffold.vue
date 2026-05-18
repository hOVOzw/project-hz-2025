<template>
  <div class="page-wrap page-scaffold" :class="{ 'page-scaffold--fluid': fluid }">
    <div class="page-scaffold__head">
      <div>
        <h1 class="page-title">{{ title }}</h1>
        <p v-if="subtitle" class="page-subtitle">{{ subtitle }}</p>
      </div>
      <div v-if="$slots.actions" class="page-scaffold__actions">
        <slot name="actions" />
      </div>
    </div>

    <slot name="notice" />

    <div class="page-scaffold__body" :class="{ 'page-scaffold__body--single': singleColumn }">
      <section class="page-scaffold__main">
        <slot />
      </section>
      <aside v-if="!singleColumn" class="page-scaffold__side">
        <slot name="side" />
      </aside>
    </div>
  </div>
</template>

<script setup lang="ts">
defineProps<{
  title: string;
  subtitle?: string;
  singleColumn?: boolean;
  fluid?: boolean;
}>();
</script>

<style scoped>
.page-scaffold__head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: var(--space-3);
  margin-bottom: var(--space-5);
}

.page-scaffold__actions {
  display: flex;
  align-items: center;
  gap: var(--space-2);
}

.page-scaffold__body {
  display: grid;
  grid-template-columns: minmax(0, 2fr) minmax(0, 1fr);
  gap: var(--space-5);
}

.page-scaffold__body--single {
  grid-template-columns: 1fr;
}

.page-scaffold__main,
.page-scaffold__side {
  min-width: 0;
}

.page-scaffold--fluid.page-wrap {
  max-width: 100%;
}
</style>
