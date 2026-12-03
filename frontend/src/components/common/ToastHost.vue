<script setup lang="ts">
import { CheckCircle2, AlertCircle, Info, X } from 'lucide-vue-next';
import { useUiStore } from '../../stores/ui';

const ui = useUiStore();
</script>

<template>
  <div
    class="no-print fixed bottom-4 right-4 z-50 flex flex-col gap-2 max-w-sm w-full pointer-events-none px-4 sm:px-0"
    aria-live="polite"
  >
    <div
      v-for="toast in ui.toasts"
      :key="toast.id"
      role="status"
      class="pointer-events-auto flex items-start gap-3 rounded-xl border px-4 py-3 shadow-lg backdrop-blur-sm text-sm"
      :class="{
        'border-emerald-500/30 bg-emerald-50 text-emerald-900 dark:bg-emerald-950/90 dark:text-emerald-100':
          toast.kind === 'success',
        'border-rose-500/30 bg-rose-50 text-rose-900 dark:bg-rose-950/90 dark:text-rose-100':
          toast.kind === 'error',
        'border-app-border bg-app-card text-app-text': toast.kind === 'info',
      }"
    >
      <CheckCircle2
        v-if="toast.kind === 'success'"
        class="h-5 w-5 shrink-0 text-emerald-600 dark:text-emerald-400 mt-0.5"
      />
      <AlertCircle
        v-else-if="toast.kind === 'error'"
        class="h-5 w-5 shrink-0 text-rose-600 dark:text-rose-400 mt-0.5"
      />
      <Info v-else class="h-5 w-5 shrink-0 text-app-accent mt-0.5" />
      <p class="flex-1 font-medium leading-snug">{{ toast.text }}</p>
      <button
        type="button"
        aria-label="Закрыть уведомление"
        class="shrink-0 opacity-70 hover:opacity-100"
        @click="ui.dismissToast(toast.id)"
      >
        <X class="h-4 w-4" />
      </button>
    </div>
  </div>
</template>
