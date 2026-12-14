<script setup lang="ts">
import { onBeforeUnmount, ref, watch } from 'vue';

const props = withDefaults(
  defineProps<{
    loading: boolean;
    label?: string;
    subtitle?: string;
    variant?: 'banner' | 'cards' | 'report';
    compact?: boolean;
    cardsCount?: number;
  }>(),
  {
    label: 'Загрузка данных...',
    subtitle: '',
    variant: 'banner',
    compact: false,
    cardsCount: 8,
  },
);

const announcement = ref('');
let lastMessage = '';
let timer: number | null = null;

function clearTimer(): void {
  if (timer !== null) {
    window.clearTimeout(timer);
    timer = null;
  }
}

watch(
  () => [props.loading, props.label] as const,
  ([isLoading, msg]) => {
    clearTimer();
    if (!isLoading) {
      announcement.value = '';
      return;
    }
    // Defer status update slightly so live region announces repeat states cleanly
    timer = window.setTimeout(() => {
      const next = msg === lastMessage ? `${msg}\u00A0` : msg;
      lastMessage = next;
      announcement.value = next;
    }, 80);
  },
  { immediate: true },
);

onBeforeUnmount(clearTimer);
</script>

<template>
  <p class="sr-only" role="status" aria-live="polite">{{ announcement }}</p>

  <div v-if="loading" class="space-y-4">
    <!-- Compact or Banner loading bar -->
    <div
      class="flex items-center gap-3 rounded-2xl border border-app-border bg-app-card"
      :class="compact ? 'px-4 py-2.5 text-xs' : 'px-5 py-3.5 text-sm'"
    >
      <progress
        :aria-label="label"
        class="loading-spinner loading-spinner--sm"
      />
      <div class="min-w-0 flex-1">
        <p class="font-medium text-app-text">{{ label }}</p>
        <p v-if="subtitle" class="text-xs text-app-muted mt-0.5">{{ subtitle }}</p>
      </div>
    </div>

    <!-- Cards skeleton (e.g. Dashboard KPIs) -->
    <div
      v-if="variant === 'cards'"
      class="skeleton grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4"
      aria-busy="true"
      aria-hidden="true"
      inert
    >
      <div
        v-for="idx in cardsCount"
        :key="idx"
        class="rounded-2xl border border-app-border bg-app-card p-5 space-y-4"
      >
        <div class="flex items-center justify-between gap-3">
          <span class="skeleton-bar w-28" />
          <span class="skeleton-btn w-6 !h-6" />
        </div>
        <span class="skeleton-bar skeleton-bar--lg w-16" />
      </div>
    </div>

    <!-- Report / Sheet skeleton -->
    <div
      v-else-if="variant === 'report'"
      class="skeleton rounded-2xl border border-app-border bg-app-card overflow-hidden"
      aria-busy="true"
      aria-hidden="true"
      inert
    >
      <div class="px-5 py-4 border-b border-app-border bg-app-cardSubtle space-y-2">
        <span class="skeleton-bar w-64 max-w-full" />
        <span class="skeleton-bar skeleton-bar--xs w-80 max-w-full" />
      </div>
      <div class="divide-y divide-app-border">
        <div
          v-for="row in 6"
          :key="row"
          class="grid grid-cols-4 sm:grid-cols-5 gap-4 px-5 py-3.5 items-center"
        >
          <span class="skeleton-bar" :class="row % 2 === 0 ? 'w-3/4' : 'w-full'" />
          <span class="skeleton-bar w-4/5" />
          <span class="skeleton-pill w-20" />
          <span class="skeleton-bar w-2/3 hidden sm:block" />
          <span class="skeleton-bar w-16 ml-auto" />
        </div>
      </div>
    </div>
  </div>
</template>
