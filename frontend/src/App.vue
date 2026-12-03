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
    class="min-h-screen flex items-center justify-center bg-app-canvas text-app-muted text-sm"
  >
    Загрузка EduCore...
  </div>
  <RouterView v-else />
  <ToastHost />
</template>
