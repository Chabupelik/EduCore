<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue';
import { Pencil, Plus, Search, Trash2 } from 'lucide-vue-next';
import { academicsApi } from '../api/academics';
import { ApiError } from '../api/client';
import AppModal from '../components/common/AppModal.vue';
import LoadingPanel from '../components/common/LoadingPanel.vue';
import TableSkeletonRows from '../components/common/TableSkeletonRows.vue';
import AppLayout from '../components/layout/AppLayout.vue';
import { useAuthStore } from '../stores/auth';
import { useUiStore } from '../stores/ui';
import type { Discipline, Teacher } from '../types/academics';

const auth = useAuthStore();
const ui = useUiStore();

const activeTab = ref<'teachers' | 'disciplines'>('teachers');
const teachers = ref<Teacher[]>([]);
const disciplines = ref<Discipline[]>([]);
const search = ref('');
const loading = ref(true);
const saving = ref(false);

const teacherModalOpen = ref(false);
const editingTeacherId = ref<number | null>(null);
const teacherForm = reactive({
  last_name: '',
  first_name: '',
  middle_name: '',
  position: '',
});

const discModalOpen = ref(false);
const editingDiscId = ref<number | null>(null);
const discForm = reactive({ code: '', name: '' });

async function loadAll(): Promise<void> {
  loading.value = true;
  try {
    const q = search.value.trim() || undefined;
    const [tList, dList] = await Promise.all([
      academicsApi.listTeachers(activeTab.value === 'teachers' ? q : undefined),
      academicsApi.listDisciplines(activeTab.value === 'disciplines' ? q : undefined),
    ]);
    teachers.value = tList;
    disciplines.value = dList;
  } catch (err) {
    ui.notify(err instanceof ApiError ? err.message : 'Ошибка загрузки данных', 'error');
  } finally {
    loading.value = false;
  }
}

onMounted(loadAll);

function openCreateTeacher(): void {
  editingTeacherId.value = null;
  teacherForm.last_name = '';
  teacherForm.first_name = '';
  teacherForm.middle_name = '';
  teacherForm.position = '';
  teacherModalOpen.value = true;
}

function openEditTeacher(t: Teacher): void {
  editingTeacherId.value = t.id;
  teacherForm.last_name = t.last_name;
  teacherForm.first_name = t.first_name;
  teacherForm.middle_name = t.middle_name ?? '';
  teacherForm.position = t.position ?? '';
  teacherModalOpen.value = true;
}

async function saveTeacher(): Promise<void> {
  saving.value = true;
  try {
    const payload = {
      last_name: teacherForm.last_name.trim(),
      first_name: teacherForm.first_name.trim(),
      middle_name: teacherForm.middle_name.trim() || null,
      position: teacherForm.position.trim() || null,
    };
    if (editingTeacherId.value) {
      await academicsApi.updateTeacher(editingTeacherId.value, payload);
      ui.notify('Преподаватель обновлён', 'success');
    } else {
      await academicsApi.createTeacher(payload);
      ui.notify('Преподаватель добавлен', 'success');
    }
    teacherModalOpen.value = false;
    await loadAll();
  } catch (err) {
    ui.notify(err instanceof ApiError ? err.message : 'Ошибка сохранения', 'error');
  } finally {
    saving.value = false;
  }
}

async function removeTeacher(t: Teacher): Promise<void> {
  if (!window.confirm(`Удалить преподавателя «${t.full_name}»?`)) return;
  try {
    await academicsApi.deleteTeacher(t.id);
    ui.notify('Преподаватель удалён', 'success');
    await loadAll();
  } catch (err) {
    ui.notify(err instanceof ApiError ? err.message : 'Ошибка удаления', 'error');
  }
}

function openCreateDisc(): void {
  editingDiscId.value = null;
  discForm.code = '';
  discForm.name = '';
  discModalOpen.value = true;
}

function openEditDisc(d: Discipline): void {
  editingDiscId.value = d.id;
  discForm.code = d.code ?? '';
  discForm.name = d.name;
  discModalOpen.value = true;
}

async function saveDiscipline(): Promise<void> {
  saving.value = true;
  try {
    const payload = {
      code: discForm.code.trim() || null,
      name: discForm.name.trim(),
    };
    if (editingDiscId.value) {
      await academicsApi.updateDiscipline(editingDiscId.value, payload);
      ui.notify('Дисциплина обновлена', 'success');
    } else {
      await academicsApi.createDiscipline(payload);
      ui.notify('Дисциплина добавлена', 'success');
    }
    discModalOpen.value = false;
    await loadAll();
  } catch (err) {
    ui.notify(err instanceof ApiError ? err.message : 'Ошибка сохранения', 'error');
  } finally {
    saving.value = false;
  }
}

async function removeDiscipline(d: Discipline): Promise<void> {
  if (!window.confirm(`Удалить дисциплину «${d.name}»?`)) return;
  try {
    await academicsApi.deleteDiscipline(d.id);
    ui.notify('Дисциплина удалена', 'success');
    await loadAll();
  } catch (err) {
    ui.notify(err instanceof ApiError ? err.message : 'Ошибка удаления', 'error');
  }
}
</script>

<template>
  <AppLayout>
    <div class="space-y-6">
      <div>
        <h1 class="text-2xl font-bold tracking-tight">Преподаватели и дисциплины</h1>
        <p class="text-sm text-app-muted mt-1">
          Справочники педагогического состава и учебных дисциплин
        </p>
      </div>

      <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div role="tablist" class="flex gap-2">
          <button
            type="button"
            role="tab"
            :aria-selected="activeTab === 'teachers'"
            class="rounded-xl px-4 py-2 text-sm font-medium"
            :class="
              activeTab === 'teachers'
                ? 'bg-app-accent text-white'
                : 'bg-app-card border border-app-border text-app-muted'
            "
            @click="
              activeTab = 'teachers';
              search = '';
              loadAll();
            "
          >
            Преподаватели ({{ teachers.length }})
          </button>
          <button
            type="button"
            role="tab"
            :aria-selected="activeTab === 'disciplines'"
            class="rounded-xl px-4 py-2 text-sm font-medium"
            :class="
              activeTab === 'disciplines'
                ? 'bg-app-accent text-white'
                : 'bg-app-card border border-app-border text-app-muted'
            "
            @click="
              activeTab = 'disciplines';
              search = '';
              loadAll();
            "
          >
            Дисциплины ({{ disciplines.length }})
          </button>
        </div>

        <button
          v-if="auth.canEdit"
          type="button"
          class="inline-flex items-center gap-2 rounded-xl bg-app-accent px-4 py-2.5 text-sm font-semibold text-white hover:bg-app-accentLight"
          @click="activeTab === 'teachers' ? openCreateTeacher() : openCreateDisc()"
        >
          <Plus class="h-4 w-4" />
          <span>
            {{ activeTab === 'teachers' ? 'Добавить преподавателя' : 'Добавить дисциплину' }}
          </span>
        </button>
      </div>

      <search>
        <form
          class="flex gap-3 rounded-2xl border border-app-border bg-app-card p-3.5"
          @submit.prevent="loadAll"
        >
          <div class="relative flex-1">
            <Search class="h-4 w-4 text-app-muted absolute left-3.5 top-1/2 -translate-y-1/2" />
            <input
              v-model="search"
              type="search"
              aria-label="Поиск"
              :placeholder="
                activeTab === 'teachers'
                  ? 'Поиск по ФИО или должности...'
                  : 'Поиск по коду или названию...'
              "
              class="w-full rounded-xl border border-app-border bg-app-canvas pl-10 pr-3.5 py-2 text-sm"
            />
          </div>
          <button
            type="submit"
            class="rounded-xl border border-app-border bg-app-cardSubtle px-4 py-2 text-sm font-medium"
          >
            Найти
          </button>
        </form>
      </search>

      <LoadingPanel
        v-if="loading"
        :loading="true"
        compact
        :label="activeTab === 'teachers' ? 'Загрузка списка преподавателей...' : 'Загрузка списка дисциплин...'"
      />

      <!-- Teachers Table -->
      <div
        v-if="activeTab === 'teachers'"
        tabindex="0"
        role="region"
        aria-label="Список преподавателей"
        class="table-wrapper rounded-2xl border border-app-border bg-app-card"
      >
        <table class="text-sm text-left">
          <thead class="bg-app-cardSubtle border-b border-app-border text-app-muted">
            <tr>
              <th class="px-4 py-3 font-semibold">ФИО преподавателя</th>
              <th class="px-4 py-3 font-semibold">Должность</th>
              <th v-if="auth.canEdit" class="px-4 py-3 font-semibold text-right">
                Действия
              </th>
            </tr>
          </thead>
          <TableSkeletonRows
            v-if="loading && teachers.length === 0"
            :columns="auth.canEdit ? 3 : 2"
            :has-actions="auth.canEdit"
            :rows="6"
          />
          <tbody
            v-else
            class="divide-y divide-app-border content-reveal transition-opacity"
            :class="{ 'opacity-60': loading }"
          >
            <tr v-if="!loading && teachers.length === 0">
              <td :colspan="auth.canEdit ? 3 : 2" class="px-4 py-8 text-center text-app-muted">
                Преподавателей не найдено
              </td>
            </tr>
            <tr v-for="t in teachers" :key="t.id" class="hover:bg-app-cardSubtle/60">
              <td class="px-4 py-3 font-medium">{{ t.full_name }}</td>
              <td class="px-4 py-3 text-app-muted">{{ t.position || '—' }}</td>
              <td v-if="auth.canEdit" class="px-4 py-3 text-right whitespace-nowrap">
                <button
                  type="button"
                  aria-label="Редактировать преподавателя"
                  class="inline-flex p-1.5 rounded-lg text-app-muted hover:text-app-text hover:bg-app-cardSubtle"
                  @click="openEditTeacher(t)"
                >
                  <Pencil class="h-4 w-4" />
                </button>
                <button
                  type="button"
                  aria-label="Удалить преподавателя"
                  class="inline-flex p-1.5 rounded-lg text-rose-600 hover:bg-rose-500/10 ml-1"
                  @click="removeTeacher(t)"
                >
                  <Trash2 class="h-4 w-4" />
                </button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>

      <!-- Disciplines Table -->
      <div
        v-else
        tabindex="0"
        role="region"
        aria-label="Список дисциплин"
        class="table-wrapper rounded-2xl border border-app-border bg-app-card"
      >
        <table class="text-sm text-left">
          <thead class="bg-app-cardSubtle border-b border-app-border text-app-muted">
            <tr>
              <th class="px-4 py-3 font-semibold">Код / Индекс</th>
              <th class="px-4 py-3 font-semibold">Наименование дисциплины</th>
              <th v-if="auth.canEdit" class="px-4 py-3 font-semibold text-right">
                Действия
              </th>
            </tr>
          </thead>
          <TableSkeletonRows
            v-if="loading && disciplines.length === 0"
            :columns="auth.canEdit ? 3 : 2"
            :has-actions="auth.canEdit"
            :rows="6"
          />
          <tbody
            v-else
            class="divide-y divide-app-border content-reveal transition-opacity"
            :class="{ 'opacity-60': loading }"
          >
            <tr v-if="!loading && disciplines.length === 0">
              <td :colspan="auth.canEdit ? 3 : 2" class="px-4 py-8 text-center text-app-muted">
                Дисциплин не найдено
              </td>
            </tr>
            <tr v-for="d in disciplines" :key="d.id" class="hover:bg-app-cardSubtle/60">
              <td class="px-4 py-3 font-mono text-app-muted">{{ d.code || '—' }}</td>
              <td class="px-4 py-3 font-medium">{{ d.name }}</td>
              <td v-if="auth.canEdit" class="px-4 py-3 text-right whitespace-nowrap">
                <button
                  type="button"
                  aria-label="Редактировать дисциплину"
                  class="inline-flex p-1.5 rounded-lg text-app-muted hover:text-app-text hover:bg-app-cardSubtle"
                  @click="openEditDisc(d)"
                >
                  <Pencil class="h-4 w-4" />
                </button>
                <button
                  type="button"
                  aria-label="Удалить дисциплину"
                  class="inline-flex p-1.5 rounded-lg text-rose-600 hover:bg-rose-500/10 ml-1"
                  @click="removeDiscipline(d)"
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
      :open="teacherModalOpen"
      :title="editingTeacherId ? 'Редактировать преподавателя' : 'Новый преподаватель'"
      @close="teacherModalOpen = false"
    >
      <form class="space-y-4" @submit.prevent="saveTeacher">
        <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <div>
            <label for="t-ln" class="block text-sm font-medium mb-1">Фамилия</label>
            <input
              id="t-ln"
              v-model="teacherForm.last_name"
              required
              class="w-full rounded-xl border border-app-border bg-app-canvas px-3.5 py-2.5 text-sm"
            />
          </div>
          <div>
            <label for="t-fn" class="block text-sm font-medium mb-1">Имя</label>
            <input
              id="t-fn"
              v-model="teacherForm.first_name"
              required
              class="w-full rounded-xl border border-app-border bg-app-canvas px-3.5 py-2.5 text-sm"
            />
          </div>
        </div>
        <div>
          <label for="t-mn" class="block text-sm font-medium mb-1">Отчество</label>
          <input
            id="t-mn"
            v-model="teacherForm.middle_name"
            class="w-full rounded-xl border border-app-border bg-app-canvas px-3.5 py-2.5 text-sm"
          />
        </div>
        <div>
          <label for="t-pos" class="block text-sm font-medium mb-1">Должность</label>
          <input
            id="t-pos"
            v-model="teacherForm.position"
            placeholder="Преподаватель / Доцент"
            class="w-full rounded-xl border border-app-border bg-app-canvas px-3.5 py-2.5 text-sm"
          />
        </div>
        <div class="flex justify-end gap-2 pt-2">
          <button
            type="button"
            class="rounded-xl border border-app-border px-4 py-2 text-sm font-medium"
            @click="teacherModalOpen = false"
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

    <AppModal
      :open="discModalOpen"
      :title="editingDiscId ? 'Редактировать дисциплину' : 'Новая дисциплина'"
      @close="discModalOpen = false"
    >
      <form class="space-y-4" @submit.prevent="saveDiscipline">
        <div>
          <label for="d-code" class="block text-sm font-medium mb-1">Код / Индекс</label>
          <input
            id="d-code"
            v-model="discForm.code"
            placeholder="ОП.01 или МДК.01.01"
            class="w-full rounded-xl border border-app-border bg-app-canvas px-3.5 py-2.5 text-sm"
          />
        </div>
        <div>
          <label for="d-name" class="block text-sm font-medium mb-1">Наименование</label>
          <input
            id="d-name"
            v-model="discForm.name"
            required
            class="w-full rounded-xl border border-app-border bg-app-canvas px-3.5 py-2.5 text-sm"
          />
        </div>
        <div class="flex justify-end gap-2 pt-2">
          <button
            type="button"
            class="rounded-xl border border-app-border px-4 py-2 text-sm font-medium"
            @click="discModalOpen = false"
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
