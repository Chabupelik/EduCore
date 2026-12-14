<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue';
import { Check, Pencil, Plus, Save, Trash2 } from 'lucide-vue-next';
import { academicsApi } from '../api/academics';
import { ApiError } from '../api/client';
import { gradesApi } from '../api/grades';
import AppModal from '../components/common/AppModal.vue';
import LoadingPanel from '../components/common/LoadingPanel.vue';
import TableSkeletonRows from '../components/common/TableSkeletonRows.vue';
import AppLayout from '../components/layout/AppLayout.vue';
import { useAuthStore } from '../stores/auth';
import { useUiStore } from '../stores/ui';
import type {
  CurriculumItem,
  Group,
  Student,
  Teacher,
} from '../types/academics';
import type {
  GradeRecord,
  GradeValue,
  GroupSheetContextResponse,
} from '../types/grade';
import {
  EXAM_TYPE_LABELS,
  gradeBadgeClass,
  gradeOptionsForExamType,
} from '../utils/labels';

const auth = useAuthStore();
const ui = useUiStore();

const activeMode = ref<'sheet' | 'records'>('sheet');

const groups = ref<Group[]>([]);
const students = ref<Student[]>([]);
const teachers = ref<Teacher[]>([]);
const curriculum = ref<CurriculumItem[]>([]);

// ── Sheet state ─────────────────────────────────────────────────────────────
const sheetGroupId = ref<number>(0);
const sheetSemester = ref<number | ''>('');
const sheetItemId = ref<number>(0);
const sheetTeacherId = ref<number>(0);
const sheetExamDate = ref<string>(new Date().toISOString().slice(0, 10));
const sheetContext = ref<GroupSheetContextResponse | null>(null);
const refsLoading = ref(true);
const sheetLoading = ref(false);
const sheetBusy = computed(() => refsLoading.value || sheetLoading.value);
const sheetSaving = ref(false);
const sheetDraft = ref<Record<number, { grade: GradeValue | ''; attempt: number }>>({});

const selectedSheetGroup = computed(() =>
  groups.value.find((g) => g.id === sheetGroupId.value),
);

const sheetCurriculumOptions = computed(() => {
  if (!selectedSheetGroup.value) return [];
  return curriculum.value.filter((item) => {
    if (item.specialty_id !== selectedSheetGroup.value?.specialty_id) return false;
    if (sheetSemester.value && item.semester !== sheetSemester.value) return false;
    return true;
  });
});

// ── Individual records state ────────────────────────────────────────────────
const records = ref<GradeRecord[]>([]);
const recordsLoading = ref(false);
const filterGroupId = ref<number | ''>('');
const filterStudentId = ref<number | ''>('');
const filterSemester = ref<number | ''>('');

const recordModalOpen = ref(false);
const editingRecord = ref<GradeRecord | null>(null);
const recordSaving = ref(false);
const recordForm = reactive({
  student_id: 0,
  curriculum_item_id: 0,
  teacher_id: 0,
  grade: '' as GradeValue | '',
  exam_date: new Date().toISOString().slice(0, 10),
  attempt: '' as number | '',
});

const modalStudent = computed(() =>
  students.value.find((s) => s.id === recordForm.student_id),
);

const modalCurriculumOptions = computed(() => {
  if (!modalStudent.value) return [];
  return curriculum.value.filter(
    (c) => c.specialty_id === modalStudent.value?.specialty_id,
  );
});

const modalSelectedItem = computed(() =>
  curriculum.value.find((c) => c.id === recordForm.curriculum_item_id),
);

async function loadReferences(): Promise<void> {
  refsLoading.value = true;
  try {
    const [grps, sts, tchs, curr] = await Promise.all([
      academicsApi.listGroups(),
      academicsApi.listStudents(),
      academicsApi.listTeachers(),
      academicsApi.listCurriculum(),
    ]);
    groups.value = grps;
    students.value = sts;
    teachers.value = tchs;
    curriculum.value = curr;

    if (!sheetGroupId.value && grps.length > 0) {
      sheetGroupId.value = grps[0].id;
    }
    if (!sheetTeacherId.value && tchs.length > 0) {
      sheetTeacherId.value = tchs[0].id;
    }
  } catch (err) {
    ui.notify(err instanceof ApiError ? err.message : 'Ошибка загрузки справочников', 'error');
  } finally {
    refsLoading.value = false;
  }
}

watch([sheetGroupId, sheetSemester], () => {
  const opts = sheetCurriculumOptions.value;
  if (!opts.some((o) => o.id === sheetItemId.value)) {
    sheetItemId.value = opts[0]?.id ?? 0;
  }
});

async function loadSheetContext(): Promise<void> {
  if (!sheetGroupId.value || !sheetItemId.value) {
    sheetContext.value = null;
    return;
  }
  sheetLoading.value = true;
  try {
    const ctx = await gradesApi.getSheetContext(sheetGroupId.value, sheetItemId.value);
    sheetContext.value = ctx;
    const draft: Record<number, { grade: GradeValue | ''; attempt: number }> = {};
    for (const st of ctx.students) {
      draft[st.student_id] = {
        grade: st.latest_grade ?? '',
        attempt: st.latest_attempt > 0 ? st.latest_attempt : 1,
      };
    }
    sheetDraft.value = draft;
  } catch (err) {
    ui.notify(err instanceof ApiError ? err.message : 'Ошибка загрузки ведомости', 'error');
  } finally {
    sheetLoading.value = false;
  }
}

watch([sheetGroupId, sheetItemId], () => {
  void loadSheetContext();
});

async function saveBatchSheet(): Promise<void> {
  if (!sheetContext.value) return;
  const entries = Object.entries(sheetDraft.value)
    .filter(([, val]) => val.grade !== '')
    .map(([studentId, val]) => ({
      student_id: Number(studentId),
      grade: val.grade as GradeValue,
      attempt: val.attempt || 1,
    }));

  if (entries.length === 0) {
    ui.notify('Выберите оценку хотя бы для одного студента', 'info');
    return;
  }

  sheetSaving.value = true;
  try {
    await gradesApi.saveGroupSheet({
      group_id: sheetContext.value.group_id,
      curriculum_item_id: sheetContext.value.curriculum_item_id,
      teacher_id: sheetTeacherId.value,
      exam_date: sheetExamDate.value,
      entries,
    });
    ui.notify(`Ведомость сохранена (записей: ${entries.length})`, 'success');
    await loadSheetContext();
  } catch (err) {
    ui.notify(err instanceof ApiError ? err.message : 'Ошибка сохранения ведомости', 'error');
  } finally {
    sheetSaving.value = false;
  }
}

// ── Individual records CRUD ─────────────────────────────────────────────────
async function loadRecords(): Promise<void> {
  recordsLoading.value = true;
  try {
    records.value = await gradesApi.list({
      group_id: filterGroupId.value || undefined,
      student_id: filterStudentId.value || undefined,
      semester: filterSemester.value || undefined,
    });
  } catch (err) {
    ui.notify(err instanceof ApiError ? err.message : 'Ошибка загрузки оценок', 'error');
  } finally {
    recordsLoading.value = false;
  }
}

watch(activeMode, (mode) => {
  if (mode === 'records') {
    void loadRecords();
  }
});

function openCreateRecord(): void {
  editingRecord.value = null;
  const stId = (filterStudentId.value || students.value[0]?.id) ?? 0;
  recordForm.student_id = stId;
  const st = students.value.find((s) => s.id === stId);
  const items = st
    ? curriculum.value.filter((c) => c.specialty_id === st.specialty_id)
    : [];
  recordForm.curriculum_item_id = items[0]?.id ?? 0;
  recordForm.teacher_id = teachers.value[0]?.id ?? 0;
  recordForm.grade = items[0]
    ? gradeOptionsForExamType(items[0].exam_type)[0].value
    : '5';
  recordForm.exam_date = new Date().toISOString().slice(0, 10);
  recordForm.attempt = '';
  recordModalOpen.value = true;
}

watch(
  () => recordForm.student_id,
  () => {
    if (editingRecord.value) return;
    const opts = modalCurriculumOptions.value;
    if (!opts.some((o) => o.id === recordForm.curriculum_item_id)) {
      recordForm.curriculum_item_id = opts[0]?.id ?? 0;
    }
  },
);

watch(
  () => recordForm.curriculum_item_id,
  () => {
    const item = modalSelectedItem.value;
    if (!item) return;
    const allowed = gradeOptionsForExamType(item.exam_type);
    if (!allowed.some((a) => a.value === recordForm.grade)) {
      recordForm.grade = allowed[0].value;
    }
  },
);

function openEditRecord(rec: GradeRecord): void {
  editingRecord.value = rec;
  recordForm.student_id = rec.student_id;
  recordForm.curriculum_item_id = rec.curriculum_item_id;
  recordForm.teacher_id = rec.teacher_id;
  recordForm.grade = rec.grade;
  recordForm.exam_date = rec.exam_date;
  recordForm.attempt = rec.attempt;
  recordModalOpen.value = true;
}

async function saveRecord(): Promise<void> {
  if (!recordForm.grade) return;
  recordSaving.value = true;
  try {
    if (editingRecord.value) {
      await gradesApi.update(editingRecord.value.id, {
        teacher_id: recordForm.teacher_id,
        grade: recordForm.grade as GradeValue,
        exam_date: recordForm.exam_date,
        attempt: recordForm.attempt ? Number(recordForm.attempt) : undefined,
      });
      ui.notify('Запись обновлена', 'success');
    } else {
      await gradesApi.create({
        student_id: recordForm.student_id,
        curriculum_item_id: recordForm.curriculum_item_id,
        teacher_id: recordForm.teacher_id,
        grade: recordForm.grade as GradeValue,
        exam_date: recordForm.exam_date,
        attempt: recordForm.attempt ? Number(recordForm.attempt) : undefined,
      });
      ui.notify('Запись добавлена в зачётку', 'success');
    }
    recordModalOpen.value = false;
    await loadRecords();
    await loadSheetContext();
  } catch (err) {
    ui.notify(err instanceof ApiError ? err.message : 'Ошибка сохранения', 'error');
  } finally {
    recordSaving.value = false;
  }
}

async function removeRecord(rec: GradeRecord): Promise<void> {
  if (
    !window.confirm(
      `Удалить запись: ${rec.student_full_name} — ${rec.discipline_name} (${rec.grade_label})?`,
    )
  ) {
    return;
  }
  try {
    await gradesApi.remove(rec.id);
    ui.notify('Запись удалена', 'success');
    await loadRecords();
    await loadSheetContext();
  } catch (err) {
    ui.notify(err instanceof ApiError ? err.message : 'Ошибка удаления', 'error');
  }
}

onMounted(async () => {
  await loadReferences();
  await loadSheetContext();
});
</script>

<template>
  <AppLayout>
    <div class="space-y-6">
      <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 class="text-2xl font-bold tracking-tight">Зачётки и ведомости</h1>
          <p class="text-sm text-app-muted mt-1">
            Пакетное заполнение экзаменационных ведомостей и управление попытками/пересдачами
          </p>
        </div>

        <div role="tablist" class="flex gap-2">
          <button
            type="button"
            role="tab"
            :aria-selected="activeMode === 'sheet'"
            class="rounded-xl px-4 py-2 text-sm font-medium"
            :class="
              activeMode === 'sheet'
                ? 'bg-app-accent text-white'
                : 'bg-app-card border border-app-border text-app-muted'
            "
            @click="activeMode = 'sheet'"
          >
            Ведомость группы
          </button>
          <button
            type="button"
            role="tab"
            :aria-selected="activeMode === 'records'"
            class="rounded-xl px-4 py-2 text-sm font-medium"
            :class="
              activeMode === 'records'
                ? 'bg-app-accent text-white'
                : 'bg-app-card border border-app-border text-app-muted'
            "
            @click="activeMode = 'records'"
          >
            Все записи зачёток
          </button>
        </div>
      </div>

      <!-- Mode 1: Batch Sheet -->
      <section v-if="activeMode === 'sheet'" class="space-y-4">
        <div
          class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3 rounded-2xl border border-app-border bg-app-card p-4"
        >
          <div>
            <label for="sh-group" class="block text-xs font-medium text-app-muted mb-1">
              Группа
            </label>
            <select
              id="sh-group"
              v-model="sheetGroupId"
              class="w-full rounded-xl border border-app-border bg-app-canvas px-3 py-2 text-sm"
            >
              <option v-for="g in groups" :key="g.id" :value="g.id">
                {{ g.name }} ({{ g.specialty_code }})
              </option>
            </select>
          </div>
          <div>
            <label for="sh-sem" class="block text-xs font-medium text-app-muted mb-1">
              Семестр
            </label>
            <select
              id="sh-sem"
              v-model="sheetSemester"
              class="w-full rounded-xl border border-app-border bg-app-canvas px-3 py-2 text-sm"
            >
              <option value="">Все семестры</option>
              <option v-for="s in 12" :key="s" :value="s">{{ s }} семестр</option>
            </select>
          </div>
          <div class="lg:col-span-1">
            <label for="sh-item" class="block text-xs font-medium text-app-muted mb-1">
              Дисциплина (по плану)
            </label>
            <select
              id="sh-item"
              v-model="sheetItemId"
              class="w-full rounded-xl border border-app-border bg-app-canvas px-3 py-2 text-sm"
            >
              <option v-if="sheetCurriculumOptions.length === 0" :value="0">
                Нет предметов в плане
              </option>
              <option v-for="c in sheetCurriculumOptions" :key="c.id" :value="c.id">
                {{ c.semester }} сем. — {{ c.discipline_name }} ({{ EXAM_TYPE_LABELS[c.exam_type] }})
              </option>
            </select>
          </div>
          <div>
            <label for="sh-teacher" class="block text-xs font-medium text-app-muted mb-1">
              Преподаватель
            </label>
            <select
              id="sh-teacher"
              v-model="sheetTeacherId"
              class="w-full rounded-xl border border-app-border bg-app-canvas px-3 py-2 text-sm"
            >
              <option v-for="t in teachers" :key="t.id" :value="t.id">
                {{ t.full_name }}
              </option>
            </select>
          </div>
          <div>
            <label for="sh-date" class="block text-xs font-medium text-app-muted mb-1">
              Дата сдачи
            </label>
            <input
              id="sh-date"
              v-model="sheetExamDate"
              type="date"
              class="w-full rounded-xl border border-app-border bg-app-canvas px-3 py-2 text-sm"
            />
          </div>
        </div>

        <LoadingPanel
          v-if="sheetBusy && !sheetContext"
          :loading="true"
          variant="report"
          label="Загрузка ведомости группы..."
        />

        <template v-else-if="sheetContext">
          <LoadingPanel
            v-if="sheetBusy"
            :loading="true"
            compact
            label="Обновление ведомости..."
          />

          <div
            class="rounded-2xl border border-app-border bg-app-card overflow-hidden content-reveal transition-opacity"
            :class="{ 'opacity-60': sheetBusy }"
          >
          <div
            class="flex flex-col sm:flex-row sm:items-center justify-between gap-3 px-5 py-4 border-b border-app-border bg-app-cardSubtle"
          >
            <div>
              <h2 class="font-semibold">
                Группа {{ sheetContext.group_name }} — {{ sheetContext.discipline_name }}
              </h2>
              <p class="text-xs text-app-muted">
                Семестр {{ sheetContext.semester }} ·
                {{ EXAM_TYPE_LABELS[sheetContext.exam_type] }} · Студентов:
                {{ sheetContext.students.length }}
              </p>
            </div>
            <button
              v-if="auth.canEdit && sheetContext.students.length > 0"
              type="button"
              :disabled="sheetSaving || teachers.length === 0"
              class="inline-flex items-center gap-2 rounded-xl bg-app-accent px-4 py-2 text-sm font-semibold text-white hover:bg-app-accentLight disabled:opacity-60"
              @click="saveBatchSheet"
            >
              <Save class="h-4 w-4" />
              <span>{{ sheetSaving ? 'Сохранение...' : 'Сохранить ведомость' }}</span>
            </button>
          </div>

          <div tabindex="0" role="region" aria-label="Ведомость группы" class="table-wrapper">
            <table class="text-sm text-left">
              <thead class="bg-app-cardSubtle border-b border-app-border text-app-muted">
                <tr>
                  <th class="px-4 py-3 font-semibold">№ зачётки</th>
                  <th class="px-4 py-3 font-semibold">ФИО студента</th>
                  <th class="px-4 py-3 font-semibold">Текущая оценка</th>
                  <th v-if="auth.canEdit" class="px-4 py-3 font-semibold">Оценка к записи</th>
                  <th v-if="auth.canEdit" class="px-4 py-3 font-semibold">Попытка</th>
                </tr>
              </thead>
              <tbody class="divide-y divide-app-border">
                <tr v-if="!sheetLoading && sheetContext.students.length === 0">
                  <td :colspan="auth.canEdit ? 5 : 3" class="px-4 py-8 text-center text-app-muted">
                    В группе нет студентов
                  </td>
                </tr>
                <tr
                  v-for="st in sheetContext.students"
                  :key="st.student_id"
                  class="hover:bg-app-cardSubtle/60"
                >
                  <td class="px-4 py-3 font-mono font-medium">{{ st.record_book_number }}</td>
                  <td class="px-4 py-3 font-medium">{{ st.full_name }}</td>
                  <td class="px-4 py-3">
                    <span
                      v-if="st.latest_grade"
                      class="inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-medium"
                      :class="gradeBadgeClass(st.latest_grade)"
                    >
                      <Check class="h-3 w-3" />
                      <span>
                        {{
                          gradeOptionsForExamType(sheetContext.exam_type).find(
                            (o) => o.value === st.latest_grade,
                          )?.label ?? st.latest_grade
                        }}
                        (поп. {{ st.latest_attempt }})
                      </span>
                    </span>
                    <span v-else class="text-xs text-app-muted">Не выставлена</span>
                  </td>
                  <td v-if="auth.canEdit && sheetDraft[st.student_id]" class="px-4 py-2.5">
                    <select
                      v-model="sheetDraft[st.student_id].grade"
                      aria-label="Выбор оценки"
                      class="rounded-lg border border-app-border bg-app-canvas px-2.5 py-1.5 text-sm"
                    >
                      <option value="">— Пропустить —</option>
                      <option
                        v-for="opt in gradeOptionsForExamType(sheetContext.exam_type)"
                        :key="opt.value"
                        :value="opt.value"
                      >
                        {{ opt.label }}
                      </option>
                    </select>
                  </td>
                  <td v-if="auth.canEdit && sheetDraft[st.student_id]" class="px-4 py-2.5">
                    <div class="flex items-center gap-1.5">
                      <input
                        v-model.number="sheetDraft[st.student_id].attempt"
                        type="number"
                        min="1"
                        max="20"
                        aria-label="Номер попытки"
                        class="w-16 rounded-lg border border-app-border bg-app-canvas px-2 py-1.5 text-sm"
                      />
                      <button
                        v-if="st.latest_attempt > 0"
                        type="button"
                        class="rounded-lg border border-app-border px-2 py-1 text-xs hover:bg-app-cardSubtle"
                        title="Оформить пересдачу (следующая попытка)"
                        @click="sheetDraft[st.student_id].attempt = st.latest_attempt + 1"
                      >
                        Пересдача
                      </button>
                    </div>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
        </template>

        <div
          v-else
          class="rounded-2xl border border-app-border bg-app-card p-8 text-center text-sm text-app-muted"
        >
          Выберите группу и дисциплину учебного плана для заполнения ведомости.
        </div>
      </section>

      <!-- Mode 2: All Individual Grade Records -->
      <section v-else class="space-y-4">
        <div class="flex flex-col lg:flex-row lg:items-center justify-between gap-3">
          <div class="flex flex-wrap items-center gap-3">
            <select
              v-model="filterGroupId"
              aria-label="Фильтр по группе"
              class="rounded-xl border border-app-border bg-app-card px-3 py-2 text-sm"
              @change="loadRecords"
            >
              <option value="">Все группы</option>
              <option v-for="g in groups" :key="g.id" :value="g.id">{{ g.name }}</option>
            </select>
            <select
              v-model="filterStudentId"
              aria-label="Фильтр по студенту"
              class="rounded-xl border border-app-border bg-app-card px-3 py-2 text-sm max-w-xs"
              @change="loadRecords"
            >
              <option value="">Все студенты</option>
              <option v-for="s in students" :key="s.id" :value="s.id">
                {{ s.full_name }} ({{ s.group_name }})
              </option>
            </select>
            <select
              v-model="filterSemester"
              aria-label="Фильтр по семестру"
              class="rounded-xl border border-app-border bg-app-card px-3 py-2 text-sm"
              @change="loadRecords"
            >
              <option value="">Все семестры</option>
              <option v-for="sem in 12" :key="sem" :value="sem">{{ sem }} семестр</option>
            </select>
          </div>

          <button
            v-if="auth.canEdit"
            type="button"
            class="inline-flex items-center gap-2 rounded-xl bg-app-accent px-4 py-2.5 text-sm font-semibold text-white hover:bg-app-accentLight disabled:opacity-60"
            :disabled="students.length === 0 || teachers.length === 0"
            @click="openCreateRecord"
          >
            <Plus class="h-4 w-4" />
            <span>Добавить запись / пересдачу</span>
          </button>
        </div>

        <LoadingPanel
          v-if="recordsLoading"
          :loading="true"
          compact
          label="Загрузка записей зачёток..."
        />

        <div
          tabindex="0"
          role="region"
          aria-label="Записи зачётных книжек"
          class="table-wrapper rounded-2xl border border-app-border bg-app-card"
        >
          <table class="text-sm text-left">
            <thead class="bg-app-cardSubtle border-b border-app-border text-app-muted">
              <tr>
                <th class="px-4 py-3 font-semibold">Студент</th>
                <th class="px-4 py-3 font-semibold">Группа</th>
                <th class="px-4 py-3 font-semibold">Сем.</th>
                <th class="px-4 py-3 font-semibold">Дисциплина</th>
                <th class="px-4 py-3 font-semibold">Оценка</th>
                <th class="px-4 py-3 font-semibold">Поп.</th>
                <th class="px-4 py-3 font-semibold">Дата</th>
                <th class="px-4 py-3 font-semibold">Преподаватель</th>
                <th v-if="auth.canEdit" class="px-4 py-3 font-semibold text-right">
                  Действия
                </th>
              </tr>
            </thead>
            <TableSkeletonRows
              v-if="recordsLoading && records.length === 0"
              :columns="auth.canEdit ? 9 : 8"
              :badge-column="4"
              :subtitle-column="0"
              :has-actions="auth.canEdit"
              :rows="7"
            />
            <tbody
              v-else
              class="divide-y divide-app-border content-reveal transition-opacity"
              :class="{ 'opacity-60': recordsLoading }"
            >
              <tr v-if="!recordsLoading && records.length === 0">
                <td :colspan="auth.canEdit ? 9 : 8" class="px-4 py-8 text-center text-app-muted">
                  Записи оценок не найдены
                </td>
              </tr>
              <tr
                v-for="rec in records"
                :key="rec.id"
                class="hover:bg-app-cardSubtle/60"
              >
                <td class="px-4 py-3">
                  <div class="font-medium">{{ rec.student_full_name }}</div>
                  <div class="text-xs font-mono text-app-muted">{{ rec.record_book_number }}</div>
                </td>
                <td class="px-4 py-3 font-medium">{{ rec.group_name }}</td>
                <td class="px-4 py-3">{{ rec.semester }}</td>
                <td class="px-4 py-3">
                  <div class="font-medium">{{ rec.discipline_name }}</div>
                  <div class="text-xs text-app-muted">{{ EXAM_TYPE_LABELS[rec.exam_type] }}</div>
                </td>
                <td class="px-4 py-3">
                  <span
                    class="inline-flex rounded-full px-2.5 py-0.5 text-xs font-medium"
                    :class="gradeBadgeClass(rec.grade)"
                  >
                    {{ rec.grade_label }}
                  </span>
                </td>
                <td class="px-4 py-3">{{ rec.attempt }}</td>
                <td class="px-4 py-3 whitespace-nowrap text-xs">{{ rec.exam_date }}</td>
                <td class="px-4 py-3 text-app-muted">{{ rec.teacher_full_name }}</td>
                <td v-if="auth.canEdit" class="px-4 py-3 text-right whitespace-nowrap">
                  <button
                    type="button"
                    aria-label="Редактировать запись"
                    class="inline-flex p-1.5 rounded-lg text-app-muted hover:text-app-text hover:bg-app-cardSubtle"
                    @click="openEditRecord(rec)"
                  >
                    <Pencil class="h-4 w-4" />
                  </button>
                  <button
                    type="button"
                    aria-label="Удалить запись"
                    class="inline-flex p-1.5 rounded-lg text-rose-600 hover:bg-rose-500/10 ml-1"
                    @click="removeRecord(rec)"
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

    <AppModal
      :open="recordModalOpen"
      :title="editingRecord ? 'Редактировать запись зачётки' : 'Новая запись в зачётную книжку'"
      @close="recordModalOpen = false"
    >
      <form class="space-y-4" @submit.prevent="saveRecord">
        <div v-if="!editingRecord">
          <label for="rec-st" class="block text-sm font-medium mb-1">Студент</label>
          <select
            id="rec-st"
            v-model="recordForm.student_id"
            required
            class="w-full rounded-xl border border-app-border bg-app-canvas px-3.5 py-2.5 text-sm"
          >
            <option v-for="s in students" :key="s.id" :value="s.id">
              {{ s.full_name }} ({{ s.group_name }}, № {{ s.record_book_number }})
            </option>
          </select>
        </div>
        <div v-if="!editingRecord">
          <label for="rec-item" class="block text-sm font-medium mb-1">
            Дисциплина учебного плана
          </label>
          <select
            id="rec-item"
            v-model="recordForm.curriculum_item_id"
            required
            class="w-full rounded-xl border border-app-border bg-app-canvas px-3.5 py-2.5 text-sm"
          >
            <option v-for="c in modalCurriculumOptions" :key="c.id" :value="c.id">
              {{ c.semester }} сем. — {{ c.discipline_name }} ({{ EXAM_TYPE_LABELS[c.exam_type] }})
            </option>
          </select>
        </div>
        <div>
          <label for="rec-teacher" class="block text-sm font-medium mb-1">Преподаватель</label>
          <select
            id="rec-teacher"
            v-model="recordForm.teacher_id"
            required
            class="w-full rounded-xl border border-app-border bg-app-canvas px-3.5 py-2.5 text-sm"
          >
            <option v-for="t in teachers" :key="t.id" :value="t.id">
              {{ t.full_name }}
            </option>
          </select>
        </div>
        <div class="grid grid-cols-1 sm:grid-cols-3 gap-3">
          <div>
            <label for="rec-grade" class="block text-sm font-medium mb-1">Оценка</label>
            <select
              id="rec-grade"
              v-model="recordForm.grade"
              required
              class="w-full rounded-xl border border-app-border bg-app-canvas px-3.5 py-2.5 text-sm"
            >
              <option
                v-for="opt in gradeOptionsForExamType(modalSelectedItem?.exam_type ?? 'exam')"
                :key="opt.value"
                :value="opt.value"
              >
                {{ opt.label }}
              </option>
            </select>
          </div>
          <div>
            <label for="rec-date" class="block text-sm font-medium mb-1">Дата сдачи</label>
            <input
              id="rec-date"
              v-model="recordForm.exam_date"
              type="date"
              required
              class="w-full rounded-xl border border-app-border bg-app-canvas px-3.5 py-2.5 text-sm"
            />
          </div>
          <div>
            <label for="rec-attempt" class="block text-sm font-medium mb-1">
              Попытка (пусто = авто)
            </label>
            <input
              id="rec-attempt"
              v-model="recordForm.attempt"
              type="number"
              min="1"
              max="20"
              placeholder="Авто"
              class="w-full rounded-xl border border-app-border bg-app-canvas px-3.5 py-2.5 text-sm"
            />
          </div>
        </div>
        <div class="flex justify-end gap-2 pt-2">
          <button
            type="button"
            class="rounded-xl border border-app-border px-4 py-2 text-sm font-medium"
            @click="recordModalOpen = false"
          >
            Отмена
          </button>
          <button
            type="submit"
            :disabled="recordSaving"
            class="rounded-xl bg-app-accent px-4 py-2 text-sm font-semibold text-white hover:bg-app-accentLight disabled:opacity-60"
          >
            Сохранить
          </button>
        </div>
      </form>
    </AppModal>
  </AppLayout>
</template>
