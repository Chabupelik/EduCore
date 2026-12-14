<script setup lang="ts">
import { onMounted, ref } from 'vue';
import { Search } from 'lucide-vue-next';
import { ApiError } from '../api/client';
import { usersApi } from '../api/users';
import LoadingPanel from '../components/common/LoadingPanel.vue';
import TableSkeletonRows from '../components/common/TableSkeletonRows.vue';
import AppLayout from '../components/layout/AppLayout.vue';
import { useUiStore } from '../stores/ui';
import type { ActionLogItem } from '../types/auth';

const ui = useUiStore();
const logs = ref<ActionLogItem[]>([]);
const total = ref(0);
const loading = ref(true);

const usernameFilter = ref('');
const entityFilter = ref('');

async function loadLogs(): Promise<void> {
  loading.value = true;
  try {
    const res = await usersApi.listAuditLogs({
      limit: 100,
      username: usernameFilter.value.trim() || undefined,
      entity_type: entityFilter.value || undefined,
    });
    logs.value = res.items;
    total.value = res.total;
  } catch (err) {
    ui.notify(err instanceof ApiError ? err.message : 'Ошибка загрузки журнала', 'error');
  } finally {
    loading.value = false;
  }
}

onMounted(loadLogs);
</script>

<template>
  <AppLayout>
    <div class="space-y-6">
      <div>
        <h1 class="text-2xl font-bold tracking-tight">Журнал действий</h1>
        <p class="text-sm text-app-muted mt-1">
          История операций пользователей (всего записей: {{ total }})
        </p>
      </div>

      <search>
        <form
          class="flex flex-wrap items-center gap-3 rounded-2xl border border-app-border bg-app-card p-4"
          @submit.prevent="loadLogs"
        >
          <div class="relative flex-1 min-w-[200px]">
            <Search class="h-4 w-4 text-app-muted absolute left-3.5 top-1/2 -translate-y-1/2" />
            <input
              v-model="usernameFilter"
              type="search"
              aria-label="Фильтр по логину"
              placeholder="Логин пользователя..."
              class="w-full rounded-xl border border-app-border bg-app-canvas pl-10 pr-3.5 py-2 text-sm"
            />
          </div>
          <select
            v-model="entityFilter"
            aria-label="Фильтр по сущности"
            class="rounded-xl border border-app-border bg-app-canvas px-3 py-2 text-sm"
          >
            <option value="">Все сущности</option>
            <option value="grade_record">Оценки</option>
            <option value="student">Студенты</option>
            <option value="group">Группы</option>
            <option value="curriculum_item">Учебный план</option>
            <option value="user">Пользователи</option>
            <option value="session">Сессии</option>
          </select>
          <button
            type="submit"
            class="rounded-xl border border-app-border bg-app-cardSubtle px-4 py-2 text-sm font-medium"
          >
            Применить
          </button>
        </form>
      </search>

      <LoadingPanel
        v-if="loading"
        :loading="true"
        compact
        label="Загрузка журнала действий..."
      />

      <div
        tabindex="0"
        role="region"
        aria-label="Журнал аудита"
        class="table-wrapper rounded-2xl border border-app-border bg-app-card"
      >
        <table class="text-sm text-left">
          <thead class="bg-app-cardSubtle border-b border-app-border text-app-muted">
            <tr>
              <th class="px-4 py-3 font-semibold">Время</th>
              <th class="px-4 py-3 font-semibold">Пользователь</th>
              <th class="px-4 py-3 font-semibold">Действие</th>
              <th class="px-4 py-3 font-semibold">Сущность</th>
              <th class="px-4 py-3 font-semibold">Детали</th>
            </tr>
          </thead>
          <TableSkeletonRows
            v-if="loading && logs.length === 0"
            :columns="5"
            :rows="7"
          />
          <tbody
            v-else
            class="divide-y divide-app-border content-reveal transition-opacity"
            :class="{ 'opacity-60': loading }"
          >
            <tr v-if="!loading && logs.length === 0">
              <td colspan="5" class="px-4 py-8 text-center text-app-muted">
                Записей в журнале нет
              </td>
            </tr>
            <tr v-for="item in logs" :key="item.id" class="hover:bg-app-cardSubtle/60">
              <td class="px-4 py-3 whitespace-nowrap text-xs text-app-muted">
                {{ new Date(item.created_at).toLocaleString('ru-RU') }}
              </td>
              <td class="px-4 py-3 font-mono font-medium">{{ item.username }}</td>
              <td class="px-4 py-3 font-medium">{{ item.action }}</td>
              <td class="px-4 py-3 text-app-muted">
                {{ item.entity_type }}{{ item.entity_id ? ` #${item.entity_id}` : '' }}
              </td>
              <td class="px-4 py-3 text-xs text-app-muted">{{ item.details || '—' }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </AppLayout>
</template>
