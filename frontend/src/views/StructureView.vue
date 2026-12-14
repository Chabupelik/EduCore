<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue';
import { Pencil, Plus, Trash2 } from 'lucide-vue-next';
import { academicsApi } from '../api/academics';
import { ApiError } from '../api/client';
import AppModal from '../components/common/AppModal.vue';
import LoadingPanel from '../components/common/LoadingPanel.vue';
import TableSkeletonRows from '../components/common/TableSkeletonRows.vue';
import AppLayout from '../components/layout/AppLayout.vue';
import { useAuthStore } from '../stores/auth';
import { useUiStore } from '../stores/ui';
import type {
  CurriculumItem,
  Department,
  Discipline,
  ExamType,
  Group,
  Specialty,
} from '../types/academics';
import { EXAM_TYPE_LABELS } from '../utils/labels';

const auth = useAuthStore();
const ui = useUiStore();

type TabKey = 'departments' | 'specialties' | 'groups' | 'curriculum';
const activeTab = ref<TabKey>('departments');
const loading = ref(true);

const departments = ref<Department[]>([]);
const specialties = ref<Specialty[]>([]);
const groups = ref<Group[]>([]);
const disciplines = ref<Discipline[]>([]);
const curriculum = ref<CurriculumItem[]>([]);

const filterSpecDept = ref<number | ''>('');
const filterGroupSpec = ref<number | ''>('');
const filterCurrSpec = ref<number | ''>('');
const filterCurrSem = ref<number | ''>('');

// ── Modals ──────────────────────────────────────────────────────────────────
const depModalOpen = ref(false);
const editingDepId = ref<number | null>(null);
const depForm = reactive({ name: '', short_name: '' });

const specModalOpen = ref(false);
const editingSpecId = ref<number | null>(null);
const specForm = reactive({ code: '', name: '', department_id: 0 });

const groupModalOpen = ref(false);
const editingGroupId = ref<number | null>(null);
const groupForm = reactive({
  name: '',
  specialty_id: 0,
  admission_year: new Date().getFullYear(),
});

const currModalOpen = ref(false);
const editingCurrId = ref<number | null>(null);
const currForm = reactive({
  specialty_id: 0,
  discipline_id: 0,
  semester: 1,
  exam_type: 'exam' as ExamType,
  hours: 72,
});

const saving = ref(false);

const filteredSpecialties = computed(() =>
  filterSpecDept.value
    ? specialties.value.filter((s) => s.department_id === filterSpecDept.value)
    : specialties.value,
);

const filteredGroups = computed(() =>
  filterGroupSpec.value
    ? groups.value.filter((g) => g.specialty_id === filterGroupSpec.value)
    : groups.value,
);

const filteredCurriculum = computed(() =>
  curriculum.value.filter((item) => {
    if (filterCurrSpec.value && item.specialty_id !== filterCurrSpec.value) return false;
    if (filterCurrSem.value && item.semester !== filterCurrSem.value) return false;
    return true;
  }),
);

async function loadAll(): Promise<void> {
  loading.value = true;
  try {
    const [deps, specs, grps, discs, curr] = await Promise.all([
      academicsApi.listDepartments(),
      academicsApi.listSpecialties(),
      academicsApi.listGroups(),
      academicsApi.listDisciplines(),
      academicsApi.listCurriculum(),
    ]);
    departments.value = deps;
    specialties.value = specs;
    groups.value = grps;
    disciplines.value = discs;
    curriculum.value = curr;
  } catch (err) {
    ui.notify(err instanceof ApiError ? err.message : 'Ошибка загрузки данных', 'error');
  } finally {
    loading.value = false;
  }
}

onMounted(loadAll);

// ── Department CRUD ─────────────────────────────────────────────────────────
function openCreateDep(): void {
  editingDepId.value = null;
  depForm.name = '';
  depForm.short_name = '';
  depModalOpen.value = true;
}

function openEditDep(dep: Department): void {
  editingDepId.value = dep.id;
  depForm.name = dep.name;
  depForm.short_name = dep.short_name ?? '';
  depModalOpen.value = true;
}

async function saveDepartment(): Promise<void> {
  saving.value = true;
  try {
    const payload = {
      name: depForm.name.trim(),
      short_name: depForm.short_name.trim() || null,
    };
    if (editingDepId.value) {
      await academicsApi.updateDepartment(editingDepId.value, payload);
      ui.notify('Отделение обновлено', 'success');
    } else {
      await academicsApi.createDepartment(payload);
      ui.notify('Отделение добавлено', 'success');
    }
    depModalOpen.value = false;
    await loadAll();
  } catch (err) {
    ui.notify(err instanceof ApiError ? err.message : 'Ошибка сохранения', 'error');
  } finally {
    saving.value = false;
  }
}

async function removeDepartment(dep: Department): Promise<void> {
  if (!window.confirm(`Удалить отделение «${dep.name}»?`)) return;
  try {
    await academicsApi.deleteDepartment(dep.id);
    ui.notify('Отделение удалено', 'success');
    await loadAll();
  } catch (err) {
    ui.notify(err instanceof ApiError ? err.message : 'Ошибка удаления', 'error');
  }
}

// ── Specialty CRUD ──────────────────────────────────────────────────────────
function openCreateSpec(): void {
  editingSpecId.value = null;
  specForm.code = '';
  specForm.name = '';
  specForm.department_id = departments.value[0]?.id ?? 0;
  specModalOpen.value = true;
}

function openEditSpec(spec: Specialty): void {
  editingSpecId.value = spec.id;
  specForm.code = spec.code;
  specForm.name = spec.name;
  specForm.department_id = spec.department_id;
  specModalOpen.value = true;
}

async function saveSpecialty(): Promise<void> {
  saving.value = true;
  try {
    const payload = {
      code: specForm.code.trim(),
      name: specForm.name.trim(),
      department_id: specForm.department_id,
    };
    if (editingSpecId.value) {
      await academicsApi.updateSpecialty(editingSpecId.value, payload);
      ui.notify('Специальность обновлена', 'success');
    } else {
      await academicsApi.createSpecialty(payload);
      ui.notify('Специальность добавлена', 'success');
    }
    specModalOpen.value = false;
    await loadAll();
  } catch (err) {
    ui.notify(err instanceof ApiError ? err.message : 'Ошибка сохранения', 'error');
  } finally {
    saving.value = false;
  }
}

async function removeSpecialty(spec: Specialty): Promise<void> {
  if (!window.confirm(`Удалить специальность «${spec.code} ${spec.name}»?`)) return;
  try {
    await academicsApi.deleteSpecialty(spec.id);
    ui.notify('Специальность удалена', 'success');
    await loadAll();
  } catch (err) {
    ui.notify(err instanceof ApiError ? err.message : 'Ошибка удаления', 'error');
  }
}

// ── Group CRUD ──────────────────────────────────────────────────────────────
function openCreateGroup(): void {
  editingGroupId.value = null;
  groupForm.name = '';
  groupForm.specialty_id = specialties.value[0]?.id ?? 0;
  groupForm.admission_year = new Date().getFullYear();
  groupModalOpen.value = true;
}

function openEditGroup(group: Group): void {
  editingGroupId.value = group.id;
  groupForm.name = group.name;
  groupForm.specialty_id = group.specialty_id;
  groupForm.admission_year = group.admission_year;
  groupModalOpen.value = true;
}

async function saveGroup(): Promise<void> {
  saving.value = true;
  try {
    const payload = {
      name: groupForm.name.trim(),
      specialty_id: groupForm.specialty_id,
      admission_year: groupForm.admission_year,
    };
    if (editingGroupId.value) {
      await academicsApi.updateGroup(editingGroupId.value, payload);
      ui.notify('Группа обновлена', 'success');
    } else {
      await academicsApi.createGroup(payload);
      ui.notify('Группа добавлена', 'success');
    }
    groupModalOpen.value = false;
    await loadAll();
  } catch (err) {
    ui.notify(err instanceof ApiError ? err.message : 'Ошибка сохранения', 'error');
  } finally {
    saving.value = false;
  }
}

async function removeGroup(group: Group): Promise<void> {
  if (!window.confirm(`Удалить группу «${group.name}»?`)) return;
  try {
    await academicsApi.deleteGroup(group.id);
    ui.notify('Группа удалена', 'success');
    await loadAll();
  } catch (err) {
    ui.notify(err instanceof ApiError ? err.message : 'Ошибка удаления', 'error');
  }
}

// ── Curriculum CRUD ─────────────────────────────────────────────────────────
function openCreateCurr(): void {
  editingCurrId.value = null;
  currForm.specialty_id =
    (filterCurrSpec.value || specialties.value[0]?.id) ?? 0;
  currForm.discipline_id = disciplines.value[0]?.id ?? 0;
  currForm.semester = Number(filterCurrSem.value) || 1;
  currForm.exam_type = 'exam';
  currForm.hours = 72;
  currModalOpen.value = true;
}

function openEditCurr(item: CurriculumItem): void {
  editingCurrId.value = item.id;
  currForm.specialty_id = item.specialty_id;
  currForm.discipline_id = item.discipline_id;
  currForm.semester = item.semester;
  currForm.exam_type = item.exam_type;
  currForm.hours = item.hours;
  currModalOpen.value = true;
}

async function saveCurriculum(): Promise<void> {
  saving.value = true;
  try {
    const payload = {
      specialty_id: currForm.specialty_id,
      discipline_id: currForm.discipline_id,
      semester: currForm.semester,
      exam_type: currForm.exam_type,
      hours: currForm.hours,
    };
    if (editingCurrId.value) {
      await academicsApi.updateCurriculumItem(editingCurrId.value, payload);
      ui.notify('Пункт учебного плана обновлён', 'success');
    } else {
      await academicsApi.createCurriculumItem(payload);
      ui.notify('Дисциплина добавлена в учебный план', 'success');
    }
    currModalOpen.value = false;
    await loadAll();
  } catch (err) {
    ui.notify(err instanceof ApiError ? err.message : 'Ошибка сохранения', 'error');
  } finally {
    saving.value = false;
  }
}

async function removeCurriculum(item: CurriculumItem): Promise<void> {
  if (
    !window.confirm(
      `Удалить «${item.discipline_name}» (${item.semester} сем.) из учебного плана?`,
    )
  ) {
    return;
  }
  try {
    await academicsApi.deleteCurriculumItem(item.id);
    ui.notify('Запись удалена', 'success');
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
        <h1 class="text-2xl font-bold tracking-tight">Структура и учебный план</h1>
        <p class="text-sm text-app-muted mt-1">
          Отделения, специальности, учебные группы и распределение дисциплин по семестрам
        </p>
      </div>

      <!-- Tabs -->
      <div
        role="tablist"
        aria-label="Разделы структуры"
        class="flex flex-wrap gap-2 border-b border-app-border pb-3"
      >
        <button
          v-for="tab in [
            { key: 'departments', label: `Отделения (${departments.length})` },
            { key: 'specialties', label: `Специальности (${specialties.length})` },
            { key: 'groups', label: `Группы (${groups.length})` },
            { key: 'curriculum', label: `Учебный план (${curriculum.length})` },
          ]"
          :key="tab.key"
          type="button"
          role="tab"
          :aria-selected="activeTab === tab.key"
          class="rounded-xl px-4 py-2 text-sm font-medium transition-colors"
          :class="
            activeTab === tab.key
              ? 'bg-app-accent text-white'
              : 'bg-app-card border border-app-border text-app-muted hover:text-app-text'
          "
          @click="activeTab = tab.key as TabKey"
        >
          {{ tab.label }}
        </button>
      </div>

      <LoadingPanel
        v-if="loading"
        :loading="true"
        compact
        label="Загрузка структуры и учебного плана..."
      />

      <!-- Departments -->
      <section v-if="activeTab === 'departments'" class="space-y-4">
        <div class="flex justify-end">
          <button
            v-if="auth.canEdit"
            type="button"
            class="inline-flex items-center gap-2 rounded-xl bg-app-accent px-4 py-2.5 text-sm font-semibold text-white hover:bg-app-accentLight"
            @click="openCreateDep"
          >
            <Plus class="h-4 w-4" />
            <span>Добавить отделение</span>
          </button>
        </div>

        <div
          tabindex="0"
          role="region"
          aria-label="Список отделений"
          class="table-wrapper rounded-2xl border border-app-border bg-app-card"
        >
          <table class="text-sm text-left">
            <thead class="bg-app-cardSubtle border-b border-app-border text-app-muted">
              <tr>
                <th class="px-4 py-3 font-semibold">Название отделения</th>
                <th class="px-4 py-3 font-semibold">Сокращение</th>
                <th v-if="auth.canEdit" class="px-4 py-3 font-semibold text-right">
                  Действия
                </th>
              </tr>
            </thead>
            <TableSkeletonRows
              v-if="loading && departments.length === 0"
              :columns="auth.canEdit ? 3 : 2"
              :has-actions="auth.canEdit"
              :rows="5"
            />
            <tbody
              v-else
              class="divide-y divide-app-border content-reveal transition-opacity"
              :class="{ 'opacity-60': loading }"
            >
              <tr v-if="!loading && departments.length === 0">
                <td :colspan="auth.canEdit ? 3 : 2" class="px-4 py-8 text-center text-app-muted">
                  Отделений пока нет
                </td>
              </tr>
              <tr v-for="dep in departments" :key="dep.id" class="hover:bg-app-cardSubtle/60">
                <td class="px-4 py-3 font-medium">{{ dep.name }}</td>
                <td class="px-4 py-3 text-app-muted">{{ dep.short_name || '—' }}</td>
                <td v-if="auth.canEdit" class="px-4 py-3 text-right whitespace-nowrap">
                  <button
                    type="button"
                    aria-label="Редактировать отделение"
                    class="inline-flex p-1.5 rounded-lg text-app-muted hover:text-app-text hover:bg-app-cardSubtle"
                    @click="openEditDep(dep)"
                  >
                    <Pencil class="h-4 w-4" />
                  </button>
                  <button
                    type="button"
                    aria-label="Удалить отделение"
                    class="inline-flex p-1.5 rounded-lg text-rose-600 hover:bg-rose-500/10 ml-1"
                    @click="removeDepartment(dep)"
                  >
                    <Trash2 class="h-4 w-4" />
                  </button>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <!-- Specialties -->
      <section v-if="activeTab === 'specialties'" class="space-y-4">
        <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div class="flex items-center gap-2">
            <label for="spec-dept-filter" class="text-sm text-app-muted">Отделение:</label>
            <select
              id="spec-dept-filter"
              v-model="filterSpecDept"
              class="rounded-xl border border-app-border bg-app-card px-3 py-2 text-sm"
            >
              <option value="">Все отделения</option>
              <option v-for="d in departments" :key="d.id" :value="d.id">
                {{ d.name }}
              </option>
            </select>
          </div>
          <button
            v-if="auth.canEdit"
            type="button"
            class="inline-flex items-center gap-2 rounded-xl bg-app-accent px-4 py-2.5 text-sm font-semibold text-white hover:bg-app-accentLight disabled:opacity-60"
            :disabled="departments.length === 0"
            @click="openCreateSpec"
          >
            <Plus class="h-4 w-4" />
            <span>Добавить специальность</span>
          </button>
        </div>

        <div
          tabindex="0"
          role="region"
          aria-label="Список специальностей"
          class="table-wrapper rounded-2xl border border-app-border bg-app-card"
        >
          <table class="text-sm text-left">
            <thead class="bg-app-cardSubtle border-b border-app-border text-app-muted">
              <tr>
                <th class="px-4 py-3 font-semibold">Код</th>
                <th class="px-4 py-3 font-semibold">Наименование специальности</th>
                <th class="px-4 py-3 font-semibold">Отделение</th>
                <th v-if="auth.canEdit" class="px-4 py-3 font-semibold text-right">
                  Действия
                </th>
              </tr>
            </thead>
            <TableSkeletonRows
              v-if="loading && filteredSpecialties.length === 0"
              :columns="auth.canEdit ? 4 : 3"
              :has-actions="auth.canEdit"
              :rows="5"
            />
            <tbody
              v-else
              class="divide-y divide-app-border content-reveal transition-opacity"
              :class="{ 'opacity-60': loading }"
            >
              <tr v-if="!loading && filteredSpecialties.length === 0">
                <td :colspan="auth.canEdit ? 4 : 3" class="px-4 py-8 text-center text-app-muted">
                  Специальностей не найдено
                </td>
              </tr>
              <tr
                v-for="spec in filteredSpecialties"
                :key="spec.id"
                class="hover:bg-app-cardSubtle/60"
              >
                <td class="px-4 py-3 font-mono font-medium">{{ spec.code }}</td>
                <td class="px-4 py-3 font-medium">{{ spec.name }}</td>
                <td class="px-4 py-3 text-app-muted">{{ spec.department_name }}</td>
                <td v-if="auth.canEdit" class="px-4 py-3 text-right whitespace-nowrap">
                  <button
                    type="button"
                    aria-label="Редактировать специальность"
                    class="inline-flex p-1.5 rounded-lg text-app-muted hover:text-app-text hover:bg-app-cardSubtle"
                    @click="openEditSpec(spec)"
                  >
                    <Pencil class="h-4 w-4" />
                  </button>
                  <button
                    type="button"
                    aria-label="Удалить специальность"
                    class="inline-flex p-1.5 rounded-lg text-rose-600 hover:bg-rose-500/10 ml-1"
                    @click="removeSpecialty(spec)"
                  >
                    <Trash2 class="h-4 w-4" />
                  </button>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <!-- Groups -->
      <section v-if="activeTab === 'groups'" class="space-y-4">
        <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div class="flex items-center gap-2">
            <label for="group-spec-filter" class="text-sm text-app-muted">Специальность:</label>
            <select
              id="group-spec-filter"
              v-model="filterGroupSpec"
              class="rounded-xl border border-app-border bg-app-card px-3 py-2 text-sm max-w-xs"
            >
              <option value="">Все специальности</option>
              <option v-for="s in specialties" :key="s.id" :value="s.id">
                {{ s.code }} {{ s.name }}
              </option>
            </select>
          </div>
          <button
            v-if="auth.canEdit"
            type="button"
            class="inline-flex items-center gap-2 rounded-xl bg-app-accent px-4 py-2.5 text-sm font-semibold text-white hover:bg-app-accentLight disabled:opacity-60"
            :disabled="specialties.length === 0"
            @click="openCreateGroup"
          >
            <Plus class="h-4 w-4" />
            <span>Добавить группу</span>
          </button>
        </div>

        <div
          tabindex="0"
          role="region"
          aria-label="Список учебных групп"
          class="table-wrapper rounded-2xl border border-app-border bg-app-card"
        >
          <table class="text-sm text-left">
            <thead class="bg-app-cardSubtle border-b border-app-border text-app-muted">
              <tr>
                <th class="px-4 py-3 font-semibold">Группа</th>
                <th class="px-4 py-3 font-semibold">Специальность</th>
                <th class="px-4 py-3 font-semibold">Отделение</th>
                <th class="px-4 py-3 font-semibold">Год набора</th>
                <th class="px-4 py-3 font-semibold">Студентов</th>
                <th v-if="auth.canEdit" class="px-4 py-3 font-semibold text-right">
                  Действия
                </th>
              </tr>
            </thead>
            <TableSkeletonRows
              v-if="loading && filteredGroups.length === 0"
              :columns="auth.canEdit ? 6 : 5"
              :has-actions="auth.canEdit"
              :rows="6"
            />
            <tbody
              v-else
              class="divide-y divide-app-border content-reveal transition-opacity"
              :class="{ 'opacity-60': loading }"
            >
              <tr v-if="!loading && filteredGroups.length === 0">
                <td :colspan="auth.canEdit ? 6 : 5" class="px-4 py-8 text-center text-app-muted">
                  Учебных групп не найдено
                </td>
              </tr>
              <tr
                v-for="grp in filteredGroups"
                :key="grp.id"
                class="hover:bg-app-cardSubtle/60"
              >
                <td class="px-4 py-3 font-semibold">{{ grp.name }}</td>
                <td class="px-4 py-3">{{ grp.specialty_code }} {{ grp.specialty_name }}</td>
                <td class="px-4 py-3 text-app-muted">{{ grp.department_name }}</td>
                <td class="px-4 py-3">{{ grp.admission_year }}</td>
                <td class="px-4 py-3 font-medium">{{ grp.students_count }}</td>
                <td v-if="auth.canEdit" class="px-4 py-3 text-right whitespace-nowrap">
                  <button
                    type="button"
                    aria-label="Редактировать группу"
                    class="inline-flex p-1.5 rounded-lg text-app-muted hover:text-app-text hover:bg-app-cardSubtle"
                    @click="openEditGroup(grp)"
                  >
                    <Pencil class="h-4 w-4" />
                  </button>
                  <button
                    type="button"
                    aria-label="Удалить группу"
                    class="inline-flex p-1.5 rounded-lg text-rose-600 hover:bg-rose-500/10 ml-1"
                    @click="removeGroup(grp)"
                  >
                    <Trash2 class="h-4 w-4" />
                  </button>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <!-- Curriculum -->
      <section v-if="activeTab === 'curriculum'" class="space-y-4">
        <div class="flex flex-col md:flex-row md:items-center justify-between gap-3">
          <div class="flex flex-wrap items-center gap-3">
            <select
              v-model="filterCurrSpec"
              aria-label="Фильтр по специальности"
              class="rounded-xl border border-app-border bg-app-card px-3 py-2 text-sm max-w-xs"
            >
              <option value="">Все специальности</option>
              <option v-for="s in specialties" :key="s.id" :value="s.id">
                {{ s.code }} {{ s.name }}
              </option>
            </select>
            <select
              v-model="filterCurrSem"
              aria-label="Фильтр по семестру"
              class="rounded-xl border border-app-border bg-app-card px-3 py-2 text-sm"
            >
              <option value="">Все семестры</option>
              <option v-for="sem in 12" :key="sem" :value="sem">
                {{ sem }} семестр
              </option>
            </select>
          </div>
          <button
            v-if="auth.canEdit"
            type="button"
            class="inline-flex items-center gap-2 rounded-xl bg-app-accent px-4 py-2.5 text-sm font-semibold text-white hover:bg-app-accentLight disabled:opacity-60"
            :disabled="specialties.length === 0 || disciplines.length === 0"
            @click="openCreateCurr"
          >
            <Plus class="h-4 w-4" />
            <span>Добавить в учебный план</span>
          </button>
        </div>

        <div
          tabindex="0"
          role="region"
          aria-label="Учебный план"
          class="table-wrapper rounded-2xl border border-app-border bg-app-card"
        >
          <table class="text-sm text-left">
            <thead class="bg-app-cardSubtle border-b border-app-border text-app-muted">
              <tr>
                <th class="px-4 py-3 font-semibold">Специальность</th>
                <th class="px-4 py-3 font-semibold">Семестр</th>
                <th class="px-4 py-3 font-semibold">Дисциплина</th>
                <th class="px-4 py-3 font-semibold">Контроль</th>
                <th class="px-4 py-3 font-semibold">Часы</th>
                <th v-if="auth.canEdit" class="px-4 py-3 font-semibold text-right">
                  Действия
                </th>
              </tr>
            </thead>
            <TableSkeletonRows
              v-if="loading && filteredCurriculum.length === 0"
              :columns="auth.canEdit ? 6 : 5"
              :has-actions="auth.canEdit"
              :rows="6"
            />
            <tbody
              v-else
              class="divide-y divide-app-border content-reveal transition-opacity"
              :class="{ 'opacity-60': loading }"
            >
              <tr v-if="!loading && filteredCurriculum.length === 0">
                <td :colspan="auth.canEdit ? 6 : 5" class="px-4 py-8 text-center text-app-muted">
                  Записи учебного плана не найдены (сначала добавьте специальности и дисциплины)
                </td>
              </tr>
              <tr
                v-for="item in filteredCurriculum"
                :key="item.id"
                class="hover:bg-app-cardSubtle/60"
              >
                <td class="px-4 py-3">
                  <span class="font-mono text-xs text-app-muted mr-1.5">
                    {{ item.specialty_code }}
                  </span>
                  <span>{{ item.specialty_name }}</span>
                </td>
                <td class="px-4 py-3 font-medium">{{ item.semester }}</td>
                <td class="px-4 py-3 font-medium">{{ item.discipline_name }}</td>
                <td class="px-4 py-3">{{ EXAM_TYPE_LABELS[item.exam_type] }}</td>
                <td class="px-4 py-3">{{ item.hours }}</td>
                <td v-if="auth.canEdit" class="px-4 py-3 text-right whitespace-nowrap">
                  <button
                    type="button"
                    aria-label="Редактировать пункт учебного плана"
                    class="inline-flex p-1.5 rounded-lg text-app-muted hover:text-app-text hover:bg-app-cardSubtle"
                    @click="openEditCurr(item)"
                  >
                    <Pencil class="h-4 w-4" />
                  </button>
                  <button
                    type="button"
                    aria-label="Удалить пункт учебного плана"
                    class="inline-flex p-1.5 rounded-lg text-rose-600 hover:bg-rose-500/10 ml-1"
                    @click="removeCurriculum(item)"
                  >
                    <Trash2 class="h-4 w-4" />
                  </button>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>
    </div>

    <!-- Department Modal -->
    <AppModal
      :open="depModalOpen"
      :title="editingDepId ? 'Редактировать отделение' : 'Новое отделение'"
      @close="depModalOpen = false"
    >
      <form class="space-y-4" @submit.prevent="saveDepartment">
        <div>
          <label for="dep-name" class="block text-sm font-medium mb-1">
            Название отделения <span aria-hidden="true" class="text-app-danger">*</span>
          </label>
          <input
            id="dep-name"
            v-model="depForm.name"
            required
            minlength="2"
            maxlength="200"
            class="w-full rounded-xl border border-app-border bg-app-canvas px-3.5 py-2.5 text-sm"
          />
        </div>
        <div>
          <label for="dep-short" class="block text-sm font-medium mb-1">Сокращение</label>
          <input
            id="dep-short"
            v-model="depForm.short_name"
            maxlength="50"
            placeholder="Например: ИТ"
            class="w-full rounded-xl border border-app-border bg-app-canvas px-3.5 py-2.5 text-sm"
          />
        </div>
        <div class="flex justify-end gap-2 pt-2">
          <button
            type="button"
            class="rounded-xl border border-app-border px-4 py-2 text-sm font-medium"
            @click="depModalOpen = false"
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

    <!-- Specialty Modal -->
    <AppModal
      :open="specModalOpen"
      :title="editingSpecId ? 'Редактировать специальность' : 'Новая специальность'"
      @close="specModalOpen = false"
    >
      <form class="space-y-4" @submit.prevent="saveSpecialty">
        <div>
          <label for="spec-dep" class="block text-sm font-medium mb-1">
            Отделение <span aria-hidden="true" class="text-app-danger">*</span>
          </label>
          <select
            id="spec-dep"
            v-model="specForm.department_id"
            required
            class="w-full rounded-xl border border-app-border bg-app-canvas px-3.5 py-2.5 text-sm"
          >
            <option v-for="d in departments" :key="d.id" :value="d.id">
              {{ d.name }}
            </option>
          </select>
        </div>
        <div>
          <label for="spec-code" class="block text-sm font-medium mb-1">
            Шифр (код) <span aria-hidden="true" class="text-app-danger">*</span>
          </label>
          <input
            id="spec-code"
            v-model="specForm.code"
            required
            placeholder="09.02.07"
            class="w-full rounded-xl border border-app-border bg-app-canvas px-3.5 py-2.5 text-sm"
          />
        </div>
        <div>
          <label for="spec-name" class="block text-sm font-medium mb-1">
            Наименование <span aria-hidden="true" class="text-app-danger">*</span>
          </label>
          <input
            id="spec-name"
            v-model="specForm.name"
            required
            class="w-full rounded-xl border border-app-border bg-app-canvas px-3.5 py-2.5 text-sm"
          />
        </div>
        <div class="flex justify-end gap-2 pt-2">
          <button
            type="button"
            class="rounded-xl border border-app-border px-4 py-2 text-sm font-medium"
            @click="specModalOpen = false"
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

    <!-- Group Modal -->
    <AppModal
      :open="groupModalOpen"
      :title="editingGroupId ? 'Редактировать группу' : 'Новая группа'"
      @close="groupModalOpen = false"
    >
      <form class="space-y-4" @submit.prevent="saveGroup">
        <div>
          <label for="grp-spec" class="block text-sm font-medium mb-1">
            Специальность <span aria-hidden="true" class="text-app-danger">*</span>
          </label>
          <select
            id="grp-spec"
            v-model="groupForm.specialty_id"
            required
            class="w-full rounded-xl border border-app-border bg-app-canvas px-3.5 py-2.5 text-sm"
          >
            <option v-for="s in specialties" :key="s.id" :value="s.id">
              {{ s.code }} {{ s.name }}
            </option>
          </select>
        </div>
        <div>
          <label for="grp-name" class="block text-sm font-medium mb-1">
            Номер / название группы <span aria-hidden="true" class="text-app-danger">*</span>
          </label>
          <input
            id="grp-name"
            v-model="groupForm.name"
            required
            placeholder="ИС-21"
            class="w-full rounded-xl border border-app-border bg-app-canvas px-3.5 py-2.5 text-sm"
          />
        </div>
        <div>
          <label for="grp-year" class="block text-sm font-medium mb-1">
            Год поступления <span aria-hidden="true" class="text-app-danger">*</span>
          </label>
          <input
            id="grp-year"
            v-model.number="groupForm.admission_year"
            type="number"
            min="1990"
            max="2100"
            required
            class="w-full rounded-xl border border-app-border bg-app-canvas px-3.5 py-2.5 text-sm"
          />
        </div>
        <div class="flex justify-end gap-2 pt-2">
          <button
            type="button"
            class="rounded-xl border border-app-border px-4 py-2 text-sm font-medium"
            @click="groupModalOpen = false"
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

    <!-- Curriculum Modal -->
    <AppModal
      :open="currModalOpen"
      :title="editingCurrId ? 'Редактировать учебный план' : 'Добавить дисциплину в план'"
      @close="currModalOpen = false"
    >
      <form class="space-y-4" @submit.prevent="saveCurriculum">
        <div>
          <label for="cur-spec" class="block text-sm font-medium mb-1">Специальность</label>
          <select
            id="cur-spec"
            v-model="currForm.specialty_id"
            required
            class="w-full rounded-xl border border-app-border bg-app-canvas px-3.5 py-2.5 text-sm"
          >
            <option v-for="s in specialties" :key="s.id" :value="s.id">
              {{ s.code }} {{ s.name }}
            </option>
          </select>
        </div>
        <div>
          <label for="cur-disc" class="block text-sm font-medium mb-1">Дисциплина</label>
          <select
            id="cur-disc"
            v-model="currForm.discipline_id"
            required
            class="w-full rounded-xl border border-app-border bg-app-canvas px-3.5 py-2.5 text-sm"
          >
            <option v-for="d in disciplines" :key="d.id" :value="d.id">
              {{ d.code ? `${d.code} — ${d.name}` : d.name }}
            </option>
          </select>
        </div>
        <div class="grid grid-cols-1 sm:grid-cols-3 gap-3">
          <div>
            <label for="cur-sem" class="block text-sm font-medium mb-1">Семестр</label>
            <input
              id="cur-sem"
              v-model.number="currForm.semester"
              type="number"
              min="1"
              max="12"
              required
              class="w-full rounded-xl border border-app-border bg-app-canvas px-3.5 py-2.5 text-sm"
            />
          </div>
          <div>
            <label for="cur-type" class="block text-sm font-medium mb-1">Контроль</label>
            <select
              id="cur-type"
              v-model="currForm.exam_type"
              required
              class="w-full rounded-xl border border-app-border bg-app-canvas px-3.5 py-2.5 text-sm"
            >
              <option value="exam">Экзамен</option>
              <option value="credit">Зачёт</option>
              <option value="diff_credit">Диф. зачёт</option>
            </select>
          </div>
          <div>
            <label for="cur-hours" class="block text-sm font-medium mb-1">Часы</label>
            <input
              id="cur-hours"
              v-model.number="currForm.hours"
              type="number"
              min="1"
              max="2000"
              required
              class="w-full rounded-xl border border-app-border bg-app-canvas px-3.5 py-2.5 text-sm"
            />
          </div>
        </div>
        <div class="flex justify-end gap-2 pt-2">
          <button
            type="button"
            class="rounded-xl border border-app-border px-4 py-2 text-sm font-medium"
            @click="currModalOpen = false"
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
