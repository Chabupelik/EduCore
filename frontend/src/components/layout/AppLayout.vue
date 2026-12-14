<script setup lang="ts">
import { computed, ref } from 'vue';
import { RouterLink, useRoute, useRouter } from 'vue-router';
import {
  Award,
  BarChart3,
  BookOpen,
  Building2,
  ClipboardList,
  GraduationCap,
  KeyRound,
  LayoutDashboard,
  LogOut,
  Menu,
  Monitor,
  Moon,
  ScrollText,
  Shield,
  Sun,
  Users,
} from 'lucide-vue-next';
import { authApi } from '../../api/auth';
import { ApiError } from '../../api/client';
import { useAuthStore } from '../../stores/auth';
import { useUiStore, type ThemePreference } from '../../stores/ui';
import { ROLE_LABELS } from '../../utils/labels';
import AppModal from '../common/AppModal.vue';

const auth = useAuthStore();
const ui = useUiStore();
const route = useRoute();
const router = useRouter();

const mobileMenuOpen = ref(false);
const passwordModalOpen = ref(false);
const currentPassword = ref('');
const newPassword = ref('');
const changingPassword = ref(false);
const passwordError = ref('');

interface NavItem {
  to: string;
  label: string;
  icon: unknown;
  adminOnly?: boolean;
}

const navItems = computed<NavItem[]>(() => [
  { to: '/', label: 'Обзор', icon: LayoutDashboard },
  { to: '/structure', label: 'Структура и учебный план', icon: Building2 },
  { to: '/students', label: 'Студенты', icon: GraduationCap },
  { to: '/teachers', label: 'Преподаватели и дисциплины', icon: BookOpen },
  { to: '/grades', label: 'Зачётки и ведомости', icon: Award },
  { to: '/reports', label: 'Выходные отчёты', icon: BarChart3 },
  { to: '/users', label: 'Пользователи', icon: Shield, adminOnly: true },
  { to: '/audit', label: 'Журнал действий', icon: ScrollText, adminOnly: true },
]);

const visibleNavItems = computed(() =>
  navItems.value.filter((item) => !item.adminOnly || auth.isAdmin),
);

const themeOptions: { value: ThemePreference; label: string; icon: unknown }[] = [
  { value: 'system', label: 'Система', icon: Monitor },
  { value: 'light', label: 'Светлая', icon: Sun },
  { value: 'dark', label: 'Тёмная', icon: Moon },
];

async function handleLogout(): Promise<void> {
  await auth.logout();
  await router.replace('/login');
}

async function handleChangePassword(): Promise<void> {
  passwordError.value = '';
  changingPassword.value = true;
  try {
    await authApi.changePassword(currentPassword.value, newPassword.value);
    currentPassword.value = '';
    newPassword.value = '';
    passwordModalOpen.value = false;
    ui.notify('Пароль успешно изменён', 'success');
  } catch (err) {
    passwordError.value =
      err instanceof ApiError ? err.message : 'Не удалось изменить пароль';
  } finally {
    changingPassword.value = false;
  }
}
</script>

<template>
  <div class="min-h-screen flex bg-app-canvas text-app-text">
    <!-- Desktop Sidebar -->
    <aside
      class="no-print hidden lg:flex lg:w-72 lg:flex-col lg:fixed lg:inset-y-0 border-r border-app-border bg-app-card"
    >
      <div class="flex items-center gap-3 px-6 py-5 border-b border-app-border">
        <div
          class="flex h-10 w-10 items-center justify-center rounded-xl bg-app-accent text-white font-bold shadow-sm"
        >
          <ClipboardList class="h-5 w-5" />
        </div>
        <div>
          <p class="font-bold text-base leading-tight">EduCore</p>
          <p class="text-xs text-app-muted">АИС «Учебная часть»</p>
        </div>
      </div>

      <nav aria-label="Основная навигация" class="flex-1 overflow-y-auto px-3 py-4 space-y-1">
        <RouterLink
          v-for="item in visibleNavItems"
          :key="item.to"
          :to="item.to"
          class="flex items-center gap-3 rounded-xl px-3.5 py-2.5 text-sm font-medium transition-colors"
          :class="
            route.path === item.to
              ? 'bg-app-accent/10 text-app-accent font-semibold'
              : 'text-app-muted hover:bg-app-cardSubtle hover:text-app-text'
          "
        >
          <component :is="item.icon" class="h-4 w-4 shrink-0" />
          <span>{{ item.label }}</span>
        </RouterLink>
      </nav>

      <div class="border-t border-app-border p-4 space-y-3">
        <!-- Theme switch -->
        <div
          role="group"
          aria-label="Тема оформления"
          class="grid grid-cols-3 gap-1 rounded-xl bg-app-cardSubtle p-1 border border-app-border"
        >
          <button
            v-for="opt in themeOptions"
            :key="opt.value"
            type="button"
            class="flex items-center justify-center gap-1 rounded-lg py-1.5 text-xs font-medium transition-colors"
            :class="
              ui.theme === opt.value
                ? 'bg-app-card text-app-text shadow-sm'
                : 'text-app-muted hover:text-app-text'
            "
            :aria-pressed="ui.theme === opt.value"
            @click="ui.setTheme(opt.value)"
          >
            <component :is="opt.icon" class="h-3.5 w-3.5" />
            <span>{{ opt.label }}</span>
          </button>
        </div>

        <!-- User block -->
        <div v-if="auth.user" class="rounded-xl bg-app-cardSubtle p-3 border border-app-border">
          <div class="flex items-center gap-2.5">
            <div
              class="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-app-accent/15 text-app-accent"
            >
              <Users class="h-4 w-4" />
            </div>
            <div class="min-w-0 flex-1">
              <p class="truncate text-sm font-semibold">{{ auth.user.full_name }}</p>
              <p class="truncate text-xs text-app-muted">
                {{ ROLE_LABELS[auth.user.role] }}
              </p>
            </div>
          </div>
          <div class="mt-3 flex gap-2">
            <button
              type="button"
              class="flex-1 inline-flex items-center justify-center gap-1.5 rounded-lg border border-app-border bg-app-card px-2.5 py-1.5 text-xs font-medium text-app-text hover:bg-app-cardSubtle"
              @click="passwordModalOpen = true"
            >
              <KeyRound class="h-3.5 w-3.5" />
              <span>Пароль</span>
            </button>
            <button
              type="button"
              class="flex-1 inline-flex items-center justify-center gap-1.5 rounded-lg border border-rose-500/30 bg-rose-500/10 px-2.5 py-1.5 text-xs font-medium text-rose-600 dark:text-rose-400 hover:bg-rose-500/20"
              @click="handleLogout"
            >
              <LogOut class="h-3.5 w-3.5" />
              <span>Выход</span>
            </button>
          </div>
        </div>
      </div>
    </aside>

    <!-- Main area -->
    <div class="flex-1 flex flex-col lg:pl-72 min-w-0">
      <!-- Global request loading indicator bar -->
      <div
        v-if="ui.isBusy"
        class="no-print fixed top-0 left-0 right-0 lg:left-72 z-40 top-progress-track pointer-events-none"
        aria-hidden="true"
      >
        <span class="top-progress-indicator" />
      </div>

      <!-- Mobile Header -->
      <header
        class="no-print lg:hidden sticky top-0 z-30 flex items-center justify-between border-b border-app-border bg-app-card/95 backdrop-blur px-4 py-3"
      >
        <div class="flex items-center gap-2.5">
          <button
            type="button"
            aria-label="Открыть меню"
            :aria-expanded="mobileMenuOpen"
            class="inline-flex h-10 w-10 items-center justify-center rounded-xl border border-app-border text-app-text"
            @click="mobileMenuOpen = true"
          >
            <Menu class="h-5 w-5" />
          </button>
          <div>
            <p class="font-bold text-sm leading-tight">EduCore</p>
            <p class="text-xs text-app-muted">Учебная часть</p>
          </div>
        </div>

        <button
          v-if="auth.user"
          type="button"
          aria-label="Выйти из системы"
          class="inline-flex h-10 items-center gap-1.5 rounded-xl border border-app-border px-3 text-xs font-medium"
          @click="handleLogout"
        >
          <LogOut class="h-4 w-4" />
          <span>Выход</span>
        </button>
      </header>

      <main class="flex-1 p-4 sm:p-6 lg:p-8 max-w-7xl w-full mx-auto content-reveal">
        <slot />
      </main>
    </div>

    <!-- Mobile Navigation Modal -->
    <AppModal
      :open="mobileMenuOpen"
      title="Навигация"
      max-width-class="max-w-sm"
      @close="mobileMenuOpen = false"
    >
      <nav aria-label="Мобильная навигация" class="space-y-1">
        <RouterLink
          v-for="item in visibleNavItems"
          :key="item.to"
          :to="item.to"
          class="flex items-center gap-3 rounded-xl px-3.5 py-2.5 text-sm font-medium transition-colors"
          :class="
            route.path === item.to
              ? 'bg-app-accent/10 text-app-accent font-semibold'
              : 'text-app-muted hover:bg-app-cardSubtle hover:text-app-text'
          "
          @click="mobileMenuOpen = false"
        >
          <component :is="item.icon" class="h-4 w-4 shrink-0" />
          <span>{{ item.label }}</span>
        </RouterLink>
      </nav>
      <div class="mt-4 pt-4 border-t border-app-border space-y-3">
        <div
          role="group"
          aria-label="Тема оформления"
          class="grid grid-cols-3 gap-1 rounded-xl bg-app-cardSubtle p-1 border border-app-border"
        >
          <button
            v-for="opt in themeOptions"
            :key="opt.value"
            type="button"
            class="flex items-center justify-center gap-1 rounded-lg py-1.5 text-xs font-medium"
            :class="
              ui.theme === opt.value
                ? 'bg-app-card text-app-text shadow-sm'
                : 'text-app-muted'
            "
            @click="ui.setTheme(opt.value)"
          >
            <component :is="opt.icon" class="h-3.5 w-3.5" />
            <span>{{ opt.label }}</span>
          </button>
        </div>
        <button
          type="button"
          class="w-full inline-flex items-center justify-center gap-2 rounded-xl border border-app-border px-3 py-2 text-sm font-medium"
          @click="
            mobileMenuOpen = false;
            passwordModalOpen = true;
          "
        >
          <KeyRound class="h-4 w-4" />
          <span>Сменить пароль</span>
        </button>
      </div>
    </AppModal>

    <!-- Change Password Modal -->
    <AppModal
      :open="passwordModalOpen"
      title="Смена пароля"
      @close="passwordModalOpen = false"
    >
      <form class="space-y-4" @submit.prevent="handleChangePassword">
        <div>
          <label for="cur-pwd" class="block text-sm font-medium mb-1.5">
            Текущий пароль
          </label>
          <input
            id="cur-pwd"
            v-model="currentPassword"
            name="current_password"
            type="password"
            autocomplete="current-password"
            required
            class="w-full rounded-xl border border-app-border bg-app-canvas px-3.5 py-2.5 text-sm"
          />
        </div>
        <div>
          <label for="new-pwd" class="block text-sm font-medium mb-1.5">
            Новый пароль (от 6 символов)
          </label>
          <input
            id="new-pwd"
            v-model="newPassword"
            name="new_password"
            type="password"
            autocomplete="new-password"
            minlength="6"
            required
            class="w-full rounded-xl border border-app-border bg-app-canvas px-3.5 py-2.5 text-sm"
          />
        </div>
        <p v-if="passwordError" role="alert" class="text-sm text-app-danger">
          {{ passwordError }}
        </p>
        <div class="flex justify-end gap-2 pt-2">
          <button
            type="button"
            class="rounded-xl border border-app-border px-4 py-2 text-sm font-medium"
            @click="passwordModalOpen = false"
          >
            Отмена
          </button>
          <button
            type="submit"
            :disabled="changingPassword"
            class="rounded-xl bg-app-accent px-4 py-2 text-sm font-semibold text-white hover:bg-app-accentLight disabled:opacity-60"
          >
            {{ changingPassword ? 'Сохранение...' : 'Сохранить пароль' }}
          </button>
        </div>
      </form>
    </AppModal>
  </div>
</template>
