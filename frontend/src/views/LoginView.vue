<script setup lang="ts">
import { ref } from 'vue';
import { useRouter } from 'vue-router';
import { ClipboardList, Eye, EyeOff, ShieldCheck } from 'lucide-vue-next';
import { ApiError } from '../api/client';
import { useAuthStore } from '../stores/auth';
import { useUiStore } from '../stores/ui';

const auth = useAuthStore();
const ui = useUiStore();
const router = useRouter();

const username = ref('');
const password = ref('');
const lastName = ref('');
const firstName = ref('');
const middleName = ref('');
const showPassword = ref(false);
const submitting = ref(false);
const errorMessage = ref('');

async function handleSubmit(): Promise<void> {
  errorMessage.value = '';
  submitting.value = true;
  try {
    if (auth.needsSetup) {
      await auth.setupAdmin({
        username: username.value.trim(),
        password: password.value,
        last_name: lastName.value.trim(),
        first_name: firstName.value.trim(),
        middle_name: middleName.value.trim() || null,
      });
      ui.notify('Администратор создан. Добро пожаловать!', 'success');
    } else {
      await auth.login({
        username: username.value.trim(),
        password: password.value,
      });
      ui.notify('Вход выполнен', 'success');
    }
    await router.replace('/');
  } catch (err) {
    errorMessage.value =
      err instanceof ApiError ? err.message : 'Ошибка подключения к серверу';
  } finally {
    submitting.value = false;
  }
}
</script>

<template>
  <main class="min-h-screen flex items-center justify-center p-4 bg-app-canvas">
    <div
      class="w-full max-w-md rounded-2xl border border-app-border bg-app-card p-6 sm:p-8 shadow-lg"
    >
      <div class="flex items-center gap-3 mb-6">
        <div
          class="flex h-12 w-12 items-center justify-center rounded-xl bg-app-accent text-white shadow-sm"
        >
          <ShieldCheck v-if="auth.needsSetup" class="h-6 w-6" />
          <ClipboardList v-else class="h-6 w-6" />
        </div>
        <div>
          <h1 class="text-xl font-bold text-app-text">
            {{
              auth.needsSetup
                ? 'Первичная настройка EduCore'
                : 'Вход в АИС «Учебная часть»'
            }}
          </h1>
          <p class="text-sm text-app-muted">
            {{
              auth.needsSetup
                ? 'Создайте первого администратора системы'
                : 'Введите учётные данные сотрудника'
            }}
          </p>
        </div>
      </div>

      <form class="space-y-4" @submit.prevent="handleSubmit">
        <template v-if="auth.needsSetup">
          <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label for="setup-last-name" class="block text-sm font-medium mb-1">
                Фамилия <span aria-hidden="true" class="text-app-danger">*</span>
              </label>
              <input
                id="setup-last-name"
                v-model="lastName"
                name="last_name"
                type="text"
                autocomplete="family-name"
                required
                class="w-full rounded-xl border border-app-border bg-app-canvas px-3.5 py-2.5 text-base sm:text-sm"
              />
            </div>
            <div>
              <label for="setup-first-name" class="block text-sm font-medium mb-1">
                Имя <span aria-hidden="true" class="text-app-danger">*</span>
              </label>
              <input
                id="setup-first-name"
                v-model="firstName"
                name="first_name"
                type="text"
                autocomplete="given-name"
                required
                class="w-full rounded-xl border border-app-border bg-app-canvas px-3.5 py-2.5 text-base sm:text-sm"
              />
            </div>
          </div>
          <div>
            <label for="setup-middle-name" class="block text-sm font-medium mb-1">
              Отчество
            </label>
            <input
              id="setup-middle-name"
              v-model="middleName"
              name="middle_name"
              type="text"
              autocomplete="additional-name"
              class="w-full rounded-xl border border-app-border bg-app-canvas px-3.5 py-2.5 text-base sm:text-sm"
            />
          </div>
        </template>

        <div>
          <label for="login-username" class="block text-sm font-medium mb-1">
            Логин <span aria-hidden="true" class="text-app-danger">*</span>
          </label>
          <input
            id="login-username"
            v-model="username"
            name="username"
            type="text"
            autocomplete="username"
            autocorrect="off"
            autocapitalize="none"
            spellcheck="false"
            enterkeyhint="next"
            required
            class="w-full rounded-xl border border-app-border bg-app-canvas px-3.5 py-2.5 text-base sm:text-sm"
          />
        </div>

        <div>
          <div class="flex items-center justify-between mb-1">
            <label for="login-password" class="block text-sm font-medium">
              Пароль <span aria-hidden="true" class="text-app-danger">*</span>
            </label>
            <button
              type="button"
              :aria-pressed="showPassword"
              class="inline-flex items-center gap-1 text-xs font-medium text-app-muted hover:text-app-text"
              @click="showPassword = !showPassword"
            >
              <EyeOff v-if="showPassword" class="h-3.5 w-3.5" />
              <Eye v-else class="h-3.5 w-3.5" />
              <span>{{ showPassword ? 'Скрыть' : 'Показать' }}</span>
            </button>
          </div>
          <input
            id="login-password"
            v-model="password"
            name="password"
            :type="showPassword ? 'text' : 'password'"
            :autocomplete="auth.needsSetup ? 'new-password' : 'current-password'"
            :minlength="auth.needsSetup ? 6 : 1"
            enterkeyhint="done"
            required
            class="w-full rounded-xl border border-app-border bg-app-canvas px-3.5 py-2.5 text-base sm:text-sm"
          />
        </div>

        <p
          v-if="errorMessage"
          role="alert"
          aria-live="polite"
          class="rounded-xl border border-rose-500/30 bg-rose-500/10 px-3.5 py-2.5 text-sm text-rose-600 dark:text-rose-400"
        >
          {{ errorMessage }}
        </p>

        <button
          type="submit"
          :disabled="submitting"
          class="w-full rounded-xl bg-app-accent px-4 py-3 text-sm font-semibold text-white hover:bg-app-accentLight disabled:opacity-60 transition-colors"
        >
          {{
            submitting
              ? 'Подождите...'
              : auth.needsSetup
                ? 'Создать администратора и войти'
                : 'Войти в систему'
          }}
        </button>
      </form>
    </div>
  </main>
</template>
