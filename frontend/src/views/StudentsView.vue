<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue';
import { useRouter } from 'vue-router';
import { BookOpenCheck, Pencil, Plus, Search, Trash2 } from 'lucide-vue-next';
import { academicsApi } from '../api/academics';
import { ApiError } from '../api/client';
import AppModal from '../components/common/AppModal.vue';
import LoadingPanel from '../components/common/LoadingPanel.vue';
import TableSkeletonRows from '../components/common/TableSkeletonRows.vue';
import AppLayout from '../components/layout/AppLayout.vue';
import { useAuthStore } from '../stores/auth';
import { useUiStore } from '../stores/ui';
import type { Group, Student, StudentStatus } from '../types/academics';
import { STUDENT_STATUS_BADGE, STUDENT_STATUS_LABELS } from '../utils/labels';

const auth = useAuthStore();
const ui = useUiStore();
const router = useRouter();

const students = ref<Student[]>([]);
const groups = ref<Group[]>([]);
const loading = ref(true);

const search = ref('');
const filterGroupId = ref<number | ''>('');
const filterStatus = ref<StudentStatus | ''>('');

const modalOpen = ref(false);
const editingId = ref<number | null>(null);
const saving = ref(false);

const form = reactive({
  record_book_number: '',
  last_name: '',
  first_name: '',
  middle_name: '',
  group_id: 0,
  status: 'active' as StudentStatus,
});

async function loadData(): Promise<void> {
  loading.value = true;
  try {
    const [stList, grpList] = await Promise.all([
      academicsApi.listStudents({
        group_id: filterGroupId.value || undefined,
        status: filterStatus.value || undefined,
        search: search.value.trim() || undefined,
      }),
      academicsApi.listGroups(),
    ]);
    students.value = stList;
    groups.value = grpList;
  } catch (err) {
    ui.notify(err instanceof ApiError ? err.message : 'Ошибка загрузки студентов', 'error');
  } finally {
    loading.value = false;
  }
}

onMounted(loadData);

function openCreate(): void {
  editingId.value = null;
  form.record_book_number = '';
  form.last_name = '';
  form.first_name = '';
  form.middle_name = '';
  form.group_id = (filterGroupId.value || groups.value[0]?.id) ?? 0;
  form.status = 'active';
  modalOpen.value = true;
}

function openEdit(st: Student): void {
  editingId.value = st.id;
  form.record_book_number = st.record_book_number;
  form.last_name = st.last_name;
  form.first_name = st.first_name;
  form.middle_name = st.middle_name ?? '';
  form.group_id = st.group_id;
  form.status = st.status;
  modalOpen.value = true;
}

async function saveStudent(): Promise<void> {
  saving.value = true;
  try {
    const payload = {
      record_book_number: form.record_book_number.trim(),
      last_name: form.last_name.trim(),
      first_name: form.first_name.trim(),
      middle_name: form.middle_name.trim() || null,
      group_id: form.group_id,
      status: form.status,
    };
    if (editingId.value) {
      await academicsApi.updateStudent(editingId.value, payload);
      ui.notify('Карточка студента обновлена', 'success');
    } else {
      await academicsApi.createStudent(payload);
      ui.notify('Студент добавлен', 'success');
    }
    modalOpen.value = false;
    await loadData();
  } catch (err) {
    ui.notify(err instanceof ApiError ? err.message : 'Ошибка сохранения', 'error');
  } finally {
    saving.value = false;
  }
}

async function removeStudent(st: Student): Promise<void> {
  if (!window.confirm(`Удалить студента ${st.full_name} (№ ${st.record_book_number})?`)) {
    return;
  }
  try {
    await academicsApi.deleteStudent(st.id);
    ui.notify('Студент удалён', 'success');
    await loadData();
  } catch (err) {
    ui.notify(err instanceof ApiError ? err.message : 'Ошибка удаления', 'error');
  }
}

function openGradebook(studentId: number): void {
  void router.push({ path: '/reports', query: { tab: 'gradebook', studentId: String(studentId) } });
}
</script>

<template>
  <AppLayout>
    <div class="space-y-6">
      <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 class="text-2xl font-bold tracking-tight">Студенты</h1>
          <p class="text-sm text-app-muted mt-1">
            Учёт контингента, номеров зачётных книжек и учебных групп
          </p>
        </div>
        <button
          v-if="auth.canEdit"
          type="button"
          class="inline-flex items-center gap-2 rounded-xl bg-app-accent px-4 py-2.5 text-sm font-semibold text-white hover:bg-app-accentLight disabled:opacity-60"
          :disabled="groups.length === 0"
          @click="openCreate"
        >
          <Plus class="h-4 w-4" />
          <span>Добавить студента</span>
        </button>
      </div>

      <!-- Search and Filters -->
      <search>
        <form
          class="flex flex-wrap items-center gap-3 rounded-2xl border border-app-border bg-app-card p-4"
          @submit.prevent="loadData"
        >
          <div class="relative flex-1 min-w-[220px]">
            <Search class="h-4 w-4 text-app-muted absolute left-3.5 top-1/2 -translate-y-1/2" />
            <input
              v-model="search"
              type="search"
              aria-label="Поиск по ФИО или номеру зачётки"
              placeholder="ФИО или № зачётной книжки..."
              class="w-full rounded-xl border border-app-border bg-app-canvas pl-10 pr-3.5 py-2 text-sm"
            />
          </div>
          <select
            v-model="filterGroupId"
            aria-label="Фильтр по группе"
            class="rounded-xl border border-app-border bg-app-canvas px-3 py-2 text-sm"
          >
            <option value="">Все группы</option>
            <option v-for="g in groups" :key="g.id" :value="g.id">
              {{ g.name }} ({{ g.specialty_code }})
            </option>
          </select>
          <select
            v-model="filterStatus"
            aria-label="Фильтр по статусу"
            class="rounded-xl border border-app-border bg-app-canvas px-3 py-2 text-sm"
          >
            <option value="">Все статусы</option>
            <option value="active">Обучается</option>
            <option value="academic_leave">Академ. отпуск</option>
            <option value="expelled">Отчислен</option>
            <option value="graduated">Выпускник</option>
          </select>
          <button
            type="submit"
            class="rounded-xl border border-app-border bg-app-cardSubtle px-4 py-2 text-sm font-medium hover:bg-app-canvas"
          >
            Найти
          </button>
        </form>
      </search>

      <LoadingPanel
        v-if="loading"
        :loading="true"
        compact
        label="Загрузка списка студентов..."
      />

      <!-- Table -->
      <div
        tabindex="0"
        role="region"
        aria-label="Список студентов"
        class="table-wrapper rounded-2xl border border-app-border bg-app-card"
      >
        <table class="text-sm text-left">
          <thead class="bg-app-cardSubtle border-b border-app-border text-app-muted">
            <tr>
              <th class="px-4 py-3 font-semibold">№ зачётки</th>
              <th class="px-4 py-3 font-semibold">ФИО студента</th>
              <th class="px-4 py-3 font-semibold">Группа</th>
              <th class="px-4 py-3 font-semibold">Специальность / Отделение</th>
              <th class="px-4 py-3 font-semibold">Статус</th>
              <th class="px-4 py-3 font-semibold text-right">Действия</th>
            </tr>
          </thead>
          <TableSkeletonRows
            v-if="loading && students.length === 0"
            :columns="6"
            :badge-column="4"
            :subtitle-column="3"
            has-actions
            :rows="7"
          />
          <tbody
            v-else
            class="divide-y divide-app-border content-reveal transition-opacity"
            :class="{ 'opacity-60': loading }"
          >
            <tr v-if="!loading && students.length === 0">
              <td colspan="6" class="px-4 py-8 text-center text-app-muted">
                Студенты не найдены
              </td>
            </tr>
            <tr
              v-for="st in students"
              :key="st.id"
              class="hover:bg-app-cardSubtle/60"
            >
              <td class="px-4 py-3 font-mono font-medium">{{ st.record_book_number }}</td>
              <td class="px-4 py-3 font-medium">{{ st.full_name }}</td>
              <td class="px-4 py-3 font-semibold">{{ st.group_name }}</td>
              <td class="px-4 py-3 text-app-muted">
                <div>{{ st.specialty_code }} {{ st.specialty_name }}</div>
                <div class="text-xs">{{ st.department_name }}</div>
              </td>
              <td class="px-4 py-3">
                <span
                  class="inline-flex rounded-full px-2.5 py-0.5 text-xs font-medium"
                  :class="STUDENT_STATUS_BADGE[st.status]"
                >
                  {{ STUDENT_STATUS_LABELS[st.status] }}
                </span>
              </td>
              <td class="px-4 py-3 text-right whitespace-nowrap">
                <button
                  type="button"
                  title="Открыть зачётную книжку"
                  class="inline-flex items-center gap-1 rounded-lg border border-app-border px-2.5 py-1 text-xs font-medium hover:bg-app-cardSubtle"
                  @click="openGradebook(st.id)"
                >
                  <BookOpenCheck class="h-3.5 w-3.5 text-app-accent" />
                  <span>Зачётка</span>
                </button>
                <template v-if="auth.canEdit">
                  <button
                    type="button"
                    aria-label="Редактировать студента"
                    class="inline-flex p-1.5 rounded-lg text-app-muted hover:text-app-text hover:bg-app-cardSubtle ml-1"
                    @click="openEdit(st)"
                  >
                    <Pencil class="h-4 w-4" />
                  </button>
                  <button
                    type="button"
                    aria-label="Удалить студента"
                    class="inline-flex p-1.5 rounded-lg text-rose-600 hover:bg-rose-500/10 ml-1"
                    @click="removeStudent(st)"
                  >
                    <Trash2 class="h-4 w-4" />
                  </button>
                </template>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <AppModal
      :open="modalOpen"
      :title="editingId ? 'Редактировать студента' : 'Новый студент'"
      @close="modalOpen = false"
    >
      <form class="space-y-4" @submit.prevent="saveStudent">
        <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <div>
            <label for="st-rb" class="block text-sm font-medium mb-1">
              № зачётной книжки <span aria-hidden="true" class="text-app-danger">*</span>
            </label>
            <input
              id="st-rb"
              v-model="form.record_book_number"
              required
              placeholder="24-001"
              class="w-full rounded-xl border border-app-border bg-app-canvas px-3.5 py-2.5 text-sm"
            />
          </div>
          <div>
            <label for="st-group" class="block text-sm font-medium mb-1">
              Группа <span aria-hidden="true" class="text-app-danger">*</span>
            </label>
            <select
              id="st-group"
              v-model="form.group_id"
              required
              class="w-full rounded-xl border border-app-border bg-app-canvas px-3.5 py-2.5 text-sm"
            >
              <option v-for="g in groups" :key="g.id" :value="g.id">
                {{ g.name }} ({{ g.specialty_code }})
              </option>
            </select>
          </div>
        </div>
        <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <div>
            <label for="st-ln" class="block text-sm font-medium mb-1">
              Фамилия <span aria-hidden="true" class="text-app-danger">*</span>
            </label>
            <input
              id="st-ln"
              v-model="form.last_name"
              required
              class="w-full rounded-xl border border-app-border bg-app-canvas px-3.5 py-2.5 text-sm"
            />
          </div>
          <div>
            <label for="st-fn" class="block text-sm font-medium mb-1">
              Имя <span aria-hidden="true" class="text-app-danger">*</span>
            </label>
            <input
              id="st-fn"
              v-model="form.first_name"
              required
              class="w-full rounded-xl border border-app-border bg-app-canvas px-3.5 py-2.5 text-sm"
            />
          </div>
        </div>
        <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <div>
            <label for="st-mn" class="block text-sm font-medium mb-1">Отчество</label>
            <input
              id="st-mn"
              v-model="form.middle_name"
              class="w-full rounded-xl border border-app-border bg-app-canvas px-3.5 py-2.5 text-sm"
            />
          </div>
          <div>
            <label for="st-status" class="block text-sm font-medium mb-1">Статус</label>
            <select
              id="st-status"
              v-model="form.status"
              class="w-full rounded-xl border border-app-border bg-app-canvas px-3.5 py-2.5 text-sm"
            >
              <option value="active">Обучается</option>
              <option value="academic_leave">Академ. отпуск</option>
              <option value="expelled">Отчислен</option>
              <option value="graduated">Выпускник</option>
            </select>
          </div>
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
