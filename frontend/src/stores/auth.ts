import { defineStore } from 'pinia';
import { computed, ref } from 'vue';
import { authApi } from '../api/auth';
import {
  getStoredToken,
  setStoredToken,
  setUnauthorizedHandler,
} from '../api/client';
import type { LoginPayload, SetupAdminPayload, UserItem } from '../types/auth';

export const useAuthStore = defineStore('auth', () => {
  const user = ref<UserItem | null>(null);
  const needsSetup = ref(false);
  const initialized = ref(false);
  const loading = ref(false);

  const isAuthenticated = computed(() => user.value !== null);
  const isAdmin = computed(() => user.value?.role === 'admin');
  const canEdit = computed(
    () => user.value?.role === 'admin' || user.value?.role === 'staff',
  );

  function clearSession(): void {
    user.value = null;
    setStoredToken(null);
  }

  async function init(): Promise<void> {
    if (initialized.value) return;
    setUnauthorizedHandler(() => {
      clearSession();
    });

    loading.value = true;
    try {
      const token = getStoredToken();
      if (token) {
        try {
          user.value = await authApi.getMe();
          needsSetup.value = false;
          initialized.value = true;
          return;
        } catch {
          clearSession();
        }
      }
      const status = await authApi.getSetupStatus();
      needsSetup.value = status.needs_setup;
    } catch {
      needsSetup.value = false;
    } finally {
      loading.value = false;
      initialized.value = true;
    }
  }

  async function login(payload: LoginPayload): Promise<void> {
    const res = await authApi.login(payload);
    setStoredToken(res.token);
    user.value = res.user;
    needsSetup.value = false;
  }

  async function setupAdmin(payload: SetupAdminPayload): Promise<void> {
    const res = await authApi.setupAdmin(payload);
    setStoredToken(res.token);
    user.value = res.user;
    needsSetup.value = false;
  }

  async function logout(): Promise<void> {
    try {
      if (getStoredToken()) {
        await authApi.logout();
      }
    } catch {
      // Ignore network errors on logout
    } finally {
      clearSession();
    }
  }

  return {
    user,
    needsSetup,
    initialized,
    loading,
    isAuthenticated,
    isAdmin,
    canEdit,
    init,
    login,
    setupAdmin,
    logout,
    clearSession,
  };
});
