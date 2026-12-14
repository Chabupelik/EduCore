import { defineStore } from 'pinia';
import { computed, ref } from 'vue';

export type ThemePreference = 'system' | 'light' | 'dark';
export type ToastKind = 'success' | 'error' | 'info';

export interface ToastMessage {
  id: number;
  kind: ToastKind;
  text: string;
}

const STORAGE_KEY = 'educore-color-scheme';

function readStoredTheme(): ThemePreference {
  try {
    const val = localStorage.getItem(STORAGE_KEY);
    if (val === 'light' || val === 'dark') return val;
  } catch {
    // Ignore
  }
  return 'system';
}

export const useUiStore = defineStore('ui', () => {
  const theme = ref<ThemePreference>(readStoredTheme());
  const toasts = ref<ToastMessage[]>([]);
  const pendingRequests = ref(0);
  const isBusy = computed(() => pendingRequests.value > 0);
  let nextToastId = 1;
  let initialized = false;

  function beginRequest(): void {
    pendingRequests.value += 1;
  }

  function endRequest(): void {
    pendingRequests.value = Math.max(0, pendingRequests.value - 1);
  }

  function applyTheme(pref: ThemePreference): void {
    const meta = document.querySelector('meta[name="color-scheme"]');
    if (meta) {
      meta.setAttribute('content', pref === 'system' ? 'light dark' : pref);
    }
    const prefersDark = window.matchMedia('(prefers-color-scheme: dark)').matches;
    const isDark = pref === 'dark' || (pref === 'system' && prefersDark);
    document.documentElement.classList.toggle('dark', isDark);
  }

  function setTheme(pref: ThemePreference): void {
    theme.value = pref;
    try {
      if (pref === 'system') {
        localStorage.removeItem(STORAGE_KEY);
      } else {
        localStorage.setItem(STORAGE_KEY, pref);
      }
    } catch {
      // Ignore storage errors
    }
    applyTheme(pref);
  }

  function initTheme(): void {
    if (initialized) return;
    initialized = true;
    applyTheme(theme.value);

    const media = window.matchMedia('(prefers-color-scheme: dark)');
    media.addEventListener('change', () => {
      if (theme.value === 'system') {
        applyTheme('system');
      }
    });

    window.addEventListener('storage', (e) => {
      if (e.key === STORAGE_KEY) {
        theme.value = readStoredTheme();
        applyTheme(theme.value);
      }
    });
  }

  function notify(text: string, kind: ToastKind = 'info'): void {
    const id = nextToastId++;
    toasts.value.push({ id, kind, text });
    window.setTimeout(() => {
      dismissToast(id);
    }, 4000);
  }

  function dismissToast(id: number): void {
    toasts.value = toasts.value.filter((t) => t.id !== id);
  }

  return {
    theme,
    toasts,
    pendingRequests,
    isBusy,
    beginRequest,
    endRequest,
    setTheme,
    initTheme,
    notify,
    dismissToast,
  };
});
