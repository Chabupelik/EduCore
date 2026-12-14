<script setup lang="ts">
import { onMounted, watch } from 'vue';
import { RouterView, useRoute, useRouter } from 'vue-router';
import ToastHost from './components/common/ToastHost.vue';
import { useAuthStore } from './stores/auth';
import { useUiStore } from './stores/ui';

const ui = useUiStore();
const auth = useAuthStore();
const route = useRoute();
const router = useRouter();

onMounted(() => {
  ui.initTheme();
});

watch(
  () => auth.isAuthenticated,
  (loggedIn) => {
    if (!loggedIn && route.meta.requiresAuth) {
      void router.replace({ name: 'login' });
    }
  },
);
</script>

<template>
  <div
    v-if="!auth.initialized && auth.loading"
    role="status"
    aria-live="polite"
    class="min-h-screen flex items-center justify-center bg-app-canvas p-4"
  >
    <div
      class="flex items-center gap-3 rounded-2xl border border-app-border bg-app-card px-5 py-4 shadow-sm"
    >
      <progress aria-label="Загрузка EduCore" class="loading-spinner loading-spinner--sm" />
      <span class="text-sm font-medium text-app-text">Загрузка EduCore...</span>
    </div>
  </div>
  <RouterView v-else />
  <ToastHost />
</template>
