<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue';
import { Pencil, Plus, Trash2 } from 'lucide-vue-next';
import { ApiError } from '../api/client';
import { usersApi } from '../api/users';
import AppModal from '../components/common/AppModal.vue';
import LoadingPanel from '../components/common/LoadingPanel.vue';
import TableSkeletonRows from '../components/common/TableSkeletonRows.vue';
import AppLayout from '../components/layout/AppLayout.vue';
import { useAuthStore } from '../stores/auth';
import { useUiStore } from '../stores/ui';
import type { UserItem, UserRole } from '../types/auth';
import { ROLE_LABELS } from '../utils/labels';

const auth = useAuthStore();
const ui = useUiStore();

const users = ref<UserItem[]>([]);
const loading = ref(true);
const saving = ref(false);
const modalOpen = ref(false);
const editingId = ref<number | null>(null);

const form = reactive({
  username: '',
  password: '',
  last_name: '',
  first_name: '',
  middle_name: '',
  role: 'staff' as UserRole,
  is_active: true,
});

async function loadUsers(): Promise<void> {
  loading.value = true;
  try {
    users.value = await usersApi.list();
  } catch (err) {
    ui.notify(err instanceof ApiError ? err.message : 'Ошибка загрузки пользователей', 'error');
  } finally {
    loading.value = false;
  }
}

onMounted(loadUsers);

function openCreate(): void {
  editingId.value = null;
  form.username = '';
  form.password = '';
  form.last_name = '';
  form.first_name = '';
  form.middle_name = '';
  form.role = 'staff';
  form.is_active = true;
  modalOpen.value = true;
}

function openEdit(u: UserItem): void {
  editingId.value = u.id;
  form.username = u.username;
  form.password = '';
  form.last_name = u.last_name;
  form.first_name = u.first_name;
  form.middle_name = u.middle_name ?? '';
  form.role = u.role;
  form.is_active = u.is_active;
  modalOpen.value = true;
}

async function saveUser(): Promise<void> {
  saving.value = true;
  try {
    if (editingId.value) {
      await usersApi.update(editingId.value, {
        last_name: form.last_name.trim(),
        first_name: form.first_name.trim(),
        middle_name: form.middle_name.trim() || null,
        role: form.role,
        is_active: form.is_active,
        password: form.password ? form.password : undefined,
      });
      ui.notify('Пользователь обновлён', 'success');
    } else {
      await usersApi.create({
        username: form.username.trim(),
        password: form.password,
        last_name: form.last_name.trim(),
        first_name: form.first_name.trim(),
        middle_name: form.middle_name.trim() || null,
        role: form.role,
        is_active: form.is_active,
      });
      ui.notify('Пользователь создан', 'success');
    }
    modalOpen.value = false;
    await loadUsers();
  } catch (err) {
    ui.notify(err instanceof ApiError ? err.message : 'Ошибка сохранения', 'error');
  } finally {
    saving.value = false;
  }
}

async function removeUser(u: UserItem): Promise<void> {
  if (!window.confirm(`Удалить пользователя «${u.username}»?`)) return;
  try {
    await usersApi.remove(u.id);
    ui.notify('Пользователь удалён', 'success');
    await loadUsers();
  } catch (err) {
    ui.notify(err instanceof ApiError ? err.message : 'Ошибка удаления', 'error');
  }
}
</script>

<template>
  <AppLayout>
    <div class="space-y-6">
      <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 class="text-2xl font-bold tracking-tight">Администрирование пользователей</h1>
          <p class="text-sm text-app-muted mt-1">
            Управление учётными записями администрации и методистов учебной части
          </p>
        </div>
        <button
          type="button"
          class="inline-flex items-center gap-2 rounded-xl bg-app-accent px-4 py-2.5 text-sm font-semibold text-white hover:bg-app-accentLight"
          @click="openCreate"
        >
          <Plus class="h-4 w-4" />
          <span>Добавить сотрудника</span>
        </button>
      </div>

      <LoadingPanel
        v-if="loading"
        :loading="true"
        compact
        label="Загрузка пользователей..."
      />

      <div
        tabindex="0"
        role="region"
        aria-label="Список пользователей"
        class="table-wrapper rounded-2xl border border-app-border bg-app-card"
      >
        <table class="text-sm text-left">
          <thead class="bg-app-cardSubtle border-b border-app-border text-app-muted">
            <tr>
              <th class="px-4 py-3 font-semibold">Логин</th>
              <th class="px-4 py-3 font-semibold">ФИО</th>
              <th class="px-4 py-3 font-semibold">Роль</th>
              <th class="px-4 py-3 font-semibold">Статус</th>
              <th class="px-4 py-3 font-semibold text-right">Действия</th>
            </tr>
          </thead>
          <TableSkeletonRows
            v-if="loading && users.length === 0"
            :columns="5"
            :badge-column="3"
            has-actions
            :rows="5"
          />
          <tbody
            v-else
            class="divide-y divide-app-border content-reveal transition-opacity"
            :class="{ 'opacity-60': loading }"
          >
            <tr v-if="!loading && users.length === 0">
              <td colspan="5" class="px-4 py-8 text-center text-app-muted">
                Пользователей нет
              </td>
            </tr>
            <tr v-for="u in users" :key="u.id" class="hover:bg-app-cardSubtle/60">
              <td class="px-4 py-3 font-mono font-medium">{{ u.username }}</td>
              <td class="px-4 py-3 font-medium">{{ u.full_name }}</td>
              <td class="px-4 py-3">{{ ROLE_LABELS[u.role] }}</td>
              <td class="px-4 py-3">
                <span
                  class="inline-flex rounded-full px-2.5 py-0.5 text-xs font-medium"
                  :class="
                    u.is_active
                      ? 'bg-emerald-500/15 text-emerald-700 dark:text-emerald-300'
                      : 'bg-rose-500/15 text-rose-700 dark:text-rose-300'
                  "
                >
                  {{ u.is_active ? 'Активен' : 'Отключён' }}
                </span>
              </td>
              <td class="px-4 py-3 text-right whitespace-nowrap">
                <button
                  type="button"
                  aria-label="Редактировать пользователя"
                  class="inline-flex p-1.5 rounded-lg text-app-muted hover:text-app-text hover:bg-app-cardSubtle"
                  @click="openEdit(u)"
                >
                  <Pencil class="h-4 w-4" />
                </button>
                <button
                  type="button"
                  :disabled="u.id === auth.user?.id"
                  aria-label="Удалить пользователя"
                  class="inline-flex p-1.5 rounded-lg text-rose-600 hover:bg-rose-500/10 ml-1 disabled:opacity-30"
                  @click="removeUser(u)"
                >
                  <Trash2 class="h-4 w-4" />
                </button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <AppModal
      :open="modalOpen"
      :title="editingId ? 'Редактировать пользователя' : 'Новый пользователь'"
      @close="modalOpen = false"
    >
      <form class="space-y-4" @submit.prevent="saveUser">
        <div v-if="!editingId">
          <label for="u-login" class="block text-sm font-medium mb-1">Логин</label>
          <input
            id="u-login"
            v-model="form.username"
            autocomplete="off"
            autocorrect="off"
            autocapitalize="none"
            spellcheck="false"
            minlength="3"
            pattern="[a-zA-Z0-9_.\-]+"
            required
            class="w-full rounded-xl border border-app-border bg-app-canvas px-3.5 py-2.5 text-sm"
          />
        </div>
        <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <div>
            <label for="u-ln" class="block text-sm font-medium mb-1">Фамилия</label>
            <input
              id="u-ln"
              v-model="form.last_name"
              required
              class="w-full rounded-xl border border-app-border bg-app-canvas px-3.5 py-2.5 text-sm"
            />
          </div>
          <div>
            <label for="u-fn" class="block text-sm font-medium mb-1">Имя</label>
            <input
              id="u-fn"
              v-model="form.first_name"
              required
              class="w-full rounded-xl border border-app-border bg-app-canvas px-3.5 py-2.5 text-sm"
            />
          </div>
        </div>
        <div>
          <label for="u-mn" class="block text-sm font-medium mb-1">Отчество</label>
          <input
            id="u-mn"
            v-model="form.middle_name"
            class="w-full rounded-xl border border-app-border bg-app-canvas px-3.5 py-2.5 text-sm"
          />
        </div>
        <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <div>
            <label for="u-role" class="block text-sm font-medium mb-1">Роль</label>
            <select
              id="u-role"
              v-model="form.role"
              class="w-full rounded-xl border border-app-border bg-app-canvas px-3.5 py-2.5 text-sm"
            >
              <option value="admin">Администратор</option>
              <option value="staff">Методист учебной части</option>
              <option value="viewer">Просмотр</option>
            </select>
          </div>
          <div>
            <label for="u-pwd" class="block text-sm font-medium mb-1">
              {{ editingId ? 'Новый пароль (необязательно)' : 'Пароль' }}
            </label>
            <input
              id="u-pwd"
              v-model="form.password"
              type="password"
              autocomplete="new-password"
              :required="!editingId"
              minlength="6"
              class="w-full rounded-xl border border-app-border bg-app-canvas px-3.5 py-2.5 text-sm"
            />
          </div>
        </div>
        <div class="flex items-center gap-2">
          <input
            id="u-active"
            v-model="form.is_active"
            type="checkbox"
            class="h-4 w-4 rounded accent-app-accent"
          />
          <label for="u-active" class="text-sm">Учётная запись активна</label>
        </div>
        <div class="flex justify-end gap-2 pt-2">
          <button
            type="button"
            class="rounded-xl border border-app-border px-4 py-2 text-sm font-medium"
            @click="modalOpen = false"
          >
            Отмена
          </button>
          <button
            type="submit"
            :disabled="saving"
            class="rounded-xl bg-app-accent px-4 py-2 text-sm font-semibold text-white hover:bg-app-accentLight disabled:opacity-60"
          >
            Сохранить
          </button>
        </div>
      </form>
    </AppModal>
  </AppLayout>
</template>
