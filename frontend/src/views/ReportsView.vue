<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue';
import { useRoute } from 'vue-router';
import { Download, Printer } from 'lucide-vue-next';
import { academicsApi } from '../api/academics';
import { ApiError } from '../api/client';
import { reportsApi } from '../api/reports';
import LoadingPanel from '../components/common/LoadingPanel.vue';
import AppLayout from '../components/layout/AppLayout.vue';
import { useUiStore } from '../stores/ui';
import type {
  CurriculumItem,
  Department,
  Group,
  Specialty,
  Student,
} from '../types/academics';
import type {
  DebtsReport,
  DepartmentsSummaryReport,
  ExamSheetReport,
  GroupSummaryReport,
  StudentGradebookReport,
} from '../types/report';
import { EXAM_TYPE_LABELS, gradeBadgeClass } from '../utils/labels';

const route = useRoute();
const ui = useUiStore();

type ReportTab =
  | 'gradebook'
  | 'exam-sheet'
  | 'group-summary'
  | 'debts'
  | 'departments-summary';

const activeTab = ref<ReportTab>('gradebook');

const departments = ref<Department[]>([]);
const specialties = ref<Specialty[]>([]);
const groups = ref<Group[]>([]);
const students = ref<Student[]>([]);
const curriculum = ref<CurriculumItem[]>([]);

const refsLoading = ref(true);
const loading = ref(false);
const exporting = ref(false);
const isBusy = computed(() => refsLoading.value || loading.value);

// Filters & Data for 5 reports
const gbStudentId = ref<number>(0);
const gbSemester = ref<number | ''>('');
const gbReport = ref<StudentGradebookReport | null>(null);

const esGroupId = ref<number>(0);
const esItemId = ref<number>(0);
const esReport = ref<ExamSheetReport | null>(null);

const gsGroupId = ref<number>(0);
const gsSemester = ref<number | ''>('');
const gsReport = ref<GroupSummaryReport | null>(null);

const debtsDeptId = ref<number | ''>('');
const debtsGroupId = ref<number | ''>('');
const debtsSemester = ref<number | ''>('');
const debtsReport = ref<DebtsReport | null>(null);

const depSummarySemester = ref<number | ''>('');
const depSummaryReport = ref<DepartmentsSummaryReport | null>(null);

const hasActiveReport = computed(() => {
  switch (activeTab.value) {
    case 'gradebook':
      return Boolean(gbReport.value);
    case 'exam-sheet':
      return Boolean(esReport.value);
    case 'group-summary':
      return Boolean(gsReport.value);
    case 'debts':
      return Boolean(debtsReport.value);
    case 'departments-summary':
      return Boolean(depSummaryReport.value);
  }
});

const esGroup = computed(() => groups.value.find((g) => g.id === esGroupId.value));
const esCurriculumOptions = computed(() =>
  esGroup.value
    ? curriculum.value.filter((c) => c.specialty_id === esGroup.value?.specialty_id)
    : [],
);

watch(esGroupId, () => {
  if (!esCurriculumOptions.value.some((c) => c.id === esItemId.value)) {
    esItemId.value = esCurriculumOptions.value[0]?.id ?? 0;
  }
});

async function loadRefs(): Promise<void> {
  refsLoading.value = true;
  try {
    const [deps, specs, grps, sts, curr] = await Promise.all([
      academicsApi.listDepartments(),
      academicsApi.listSpecialties(),
      academicsApi.listGroups(),
      academicsApi.listStudents(),
      academicsApi.listCurriculum(),
    ]);
    departments.value = deps;
    specialties.value = specs;
    groups.value = grps;
    students.value = sts;
    curriculum.value = curr;

    const queryTab = route.query.tab as ReportTab | undefined;
    if (
      queryTab &&
      [
        'gradebook',
        'exam-sheet',
        'group-summary',
        'debts',
        'departments-summary',
      ].includes(queryTab)
    ) {
      activeTab.value = queryTab;
    }

    const queryStudent = Number(route.query.studentId);
    if (queryStudent && sts.some((s) => s.id === queryStudent)) {
      gbStudentId.value = queryStudent;
    } else if (!gbStudentId.value && sts.length > 0) {
      gbStudentId.value = sts[0].id;
    }

    if (!esGroupId.value && grps.length > 0) esGroupId.value = grps[0].id;
    if (!gsGroupId.value && grps.length > 0) gsGroupId.value = grps[0].id;
  } catch (err) {
    ui.notify(err instanceof ApiError ? err.message : 'Ошибка загрузки справочников', 'error');
  } finally {
    refsLoading.value = false;
  }
}

async function fetchActiveReport(): Promise<void> {
  loading.value = true;
  try {
    if (activeTab.value === 'gradebook') {
      if (!gbStudentId.value) {
        gbReport.value = null;
        return;
      }
      gbReport.value = await reportsApi.getStudentGradebook(
        gbStudentId.value,
        gbSemester.value ? Number(gbSemester.value) : undefined,
      );
    } else if (activeTab.value === 'exam-sheet') {
      if (!esGroupId.value || !esItemId.value) {
        esReport.value = null;
        return;
      }
      esReport.value = await reportsApi.getExamSheet(esGroupId.value, esItemId.value);
    } else if (activeTab.value === 'group-summary') {
      if (!gsGroupId.value) {
        gsReport.value = null;
        return;
      }
      gsReport.value = await reportsApi.getGroupSummary(
        gsGroupId.value,
        gsSemester.value ? Number(gsSemester.value) : undefined,
      );
    } else if (activeTab.value === 'debts') {
      debtsReport.value = await reportsApi.getDebts({
        department_id: debtsDeptId.value || undefined,
        group_id: debtsGroupId.value || undefined,
        semester: debtsSemester.value ? Number(debtsSemester.value) : undefined,
      });
    } else if (activeTab.value === 'departments-summary') {
      depSummaryReport.value = await reportsApi.getDepartmentsSummary(
        depSummarySemester.value ? Number(depSummarySemester.value) : undefined,
      );
    }
  } catch (err) {
    ui.notify(err instanceof ApiError ? err.message : 'Ошибка формирования отчёта', 'error');
  } finally {
    loading.value = false;
  }
}

async function handleExport(): Promise<void> {
  exporting.value = true;
  try {
    if (activeTab.value === 'gradebook' && gbStudentId.value) {
      await reportsApi.exportStudentGradebook(
        gbStudentId.value,
        gbSemester.value ? Number(gbSemester.value) : undefined,
      );
    } else if (activeTab.value === 'exam-sheet' && esGroupId.value && esItemId.value) {
      await reportsApi.exportExamSheet(esGroupId.value, esItemId.value);
    } else if (activeTab.value === 'group-summary' && gsGroupId.value) {
      await reportsApi.exportGroupSummary(
        gsGroupId.value,
        gsSemester.value ? Number(gsSemester.value) : undefined,
      );
    } else if (activeTab.value === 'debts') {
      await reportsApi.exportDebts({
        department_id: debtsDeptId.value || undefined,
        group_id: debtsGroupId.value || undefined,
        semester: debtsSemester.value ? Number(debtsSemester.value) : undefined,
      });
    } else if (activeTab.value === 'departments-summary') {
      await reportsApi.exportDepartmentsSummary(
        depSummarySemester.value ? Number(depSummarySemester.value) : undefined,
      );
    }
    ui.notify('Файл Excel выгружен', 'success');
  } catch (err) {
    ui.notify(err instanceof ApiError ? err.message : 'Ошибка экспорта в Excel', 'error');
  } finally {
    exporting.value = false;
  }
}

function handlePrint(): void {
  window.print();
}

watch(
  [
    activeTab,
    gbStudentId,
    gbSemester,
    esGroupId,
    esItemId,
    gsGroupId,
    gsSemester,
    debtsDeptId,
    debtsGroupId,
    debtsSemester,
    depSummarySemester,
  ],
  () => {
    void fetchActiveReport();
  },
);

onMounted(async () => {
  await loadRefs();
  await fetchActiveReport();
});
</script>

<template>
  <AppLayout>
    <div class="space-y-6">
      <div class="no-print flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div>
          <h1 class="text-2xl font-bold tracking-tight">Выходные отчёты</h1>
          <p class="text-sm text-app-muted mt-1">
            Зачётные книжки, ведомости, сводки успеваемости и академические задолженности
          </p>
        </div>
        <div class="flex flex-wrap gap-2">
          <button
            type="button"
            :disabled="exporting || isBusy"
            class="inline-flex items-center gap-2 rounded-xl bg-emerald-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-emerald-500 disabled:opacity-60"
            @click="handleExport"
          >
            <Download class="h-4 w-4" />
            <span>{{ exporting ? 'Выгрузка...' : 'Скачать Excel (.xlsx)' }}</span>
          </button>
          <button
            type="button"
            class="inline-flex items-center gap-2 rounded-xl border border-app-border bg-app-card px-4 py-2.5 text-sm font-medium hover:bg-app-cardSubtle"
            @click="handlePrint"
          >
            <Printer class="h-4 w-4" />
            <span>Печать</span>
          </button>
        </div>
      </div>

      <!-- Report Tabs -->
      <div
        role="tablist"
        aria-label="Виды отчётов"
        class="no-print flex flex-wrap gap-2 border-b border-app-border pb-3"
      >
        <button
          v-for="tab in [
            { key: 'gradebook', label: 'Зачётная книжка' },
            { key: 'exam-sheet', label: 'Ведомость по предмету' },
            { key: 'group-summary', label: 'Сводная ведомость группы' },
            { key: 'debts', label: 'Задолженности' },
            { key: 'departments-summary', label: 'Сводка по отделениям' },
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
          @click="activeTab = tab.key as ReportTab"
        >
          {{ tab.label }}
        </button>
      </div>

      <LoadingPanel
        v-if="isBusy && hasActiveReport"
        :loading="true"
        compact
        label="Обновление отчёта..."
        class="no-print"
      />

      <!-- 1. Student Gradebook -->
      <section v-if="activeTab === 'gradebook'" class="space-y-4">
        <div
          class="no-print flex flex-wrap gap-3 rounded-2xl border border-app-border bg-app-card p-4"
        >
          <select
            v-model="gbStudentId"
            aria-label="Выбор студента"
            class="flex-1 min-w-[240px] rounded-xl border border-app-border bg-app-canvas px-3 py-2 text-sm"
          >
            <option v-for="s in students" :key="s.id" :value="s.id">
              {{ s.full_name }} — {{ s.group_name }} (№ {{ s.record_book_number }})
            </option>
          </select>
          <select
            v-model="gbSemester"
            aria-label="Семестр"
            class="rounded-xl border border-app-border bg-app-canvas px-3 py-2 text-sm"
          >
            <option value="">Все семестры</option>
            <option v-for="sem in 12" :key="sem" :value="sem">{{ sem }} семестр</option>
          </select>
        </div>

        <div
          v-if="gbReport"
          class="space-y-5 content-reveal transition-opacity"
          :class="{ 'opacity-60': isBusy }"
        >
          <div class="rounded-2xl border border-app-border bg-app-card p-5 space-y-2">
            <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
              <div>
                <h2 class="text-xl font-bold">{{ gbReport.full_name }}</h2>
                <p class="text-sm text-app-muted">
                  Зачётная книжка № <span class="font-mono font-semibold">{{ gbReport.record_book_number }}</span>
                  · Группа <span class="font-semibold">{{ gbReport.group_name }}</span>
                </p>
              </div>
              <div class="flex flex-wrap gap-3 text-sm">
                <span class="rounded-xl bg-app-cardSubtle border border-app-border px-3 py-1.5">
                  Ср. балл: <strong>{{ gbReport.average_gpa ?? '—' }}</strong>
                </span>
                <span class="rounded-xl bg-app-cardSubtle border border-app-border px-3 py-1.5">
                  Сдано: <strong>{{ gbReport.passed_count }} / {{ gbReport.total_curriculum_count }}</strong>
                </span>
                <span class="rounded-xl bg-app-cardSubtle border border-app-border px-3 py-1.5">
                  Долгов: <strong class="text-rose-600 dark:text-rose-400">{{ gbReport.debts_count }}</strong>
                </span>
              </div>
            </div>
            <p class="text-xs text-app-muted">
              Отделение: {{ gbReport.department_name }} · Специальность:
              {{ gbReport.specialty_code }} {{ gbReport.specialty_name }} · Статус:
              {{ gbReport.status_label }}
            </p>
          </div>

          <div v-if="gbReport.semesters.length === 0" class="rounded-2xl border border-app-border bg-app-card p-6 text-center text-sm text-app-muted">
            Для специальности студента ещё не заполнен учебный план.
          </div>

          <div
            v-for="sem in gbReport.semesters"
            :key="sem.semester"
            class="rounded-2xl border border-app-border bg-app-card overflow-hidden"
          >
            <div class="px-5 py-3 border-b border-app-border bg-app-cardSubtle font-semibold">
              Семестр {{ sem.semester }}
            </div>
            <div tabindex="0" role="region" :aria-label="`Оценки за ${sem.semester} семестр`" class="table-wrapper">
              <table class="text-sm text-left">
                <thead class="bg-app-cardSubtle border-b border-app-border text-app-muted">
                  <tr>
                    <th class="px-4 py-2.5 font-semibold">Дисциплина</th>
                    <th class="px-4 py-2.5 font-semibold">Контроль</th>
                    <th class="px-4 py-2.5 font-semibold">Часы</th>
                    <th class="px-4 py-2.5 font-semibold">Итог</th>
                    <th class="px-4 py-2.5 font-semibold">Дата</th>
                    <th class="px-4 py-2.5 font-semibold">Преподаватель</th>
                  </tr>
                </thead>
                <tbody class="divide-y divide-app-border">
                  <tr v-for="item in sem.items" :key="item.curriculum_item_id">
                    <td class="px-4 py-2.5 font-medium">
                      {{ item.discipline_name }}
                      <span v-if="item.attempts.length > 1" class="text-xs text-app-muted ml-1">
                        (попыток: {{ item.attempts.length }})
                      </span>
                    </td>
                    <td class="px-4 py-2.5">{{ item.exam_type_label }}</td>
                    <td class="px-4 py-2.5">{{ item.hours }}</td>
                    <td class="px-4 py-2.5">
                      <span
                        class="inline-flex rounded-full px-2.5 py-0.5 text-xs font-medium"
                        :class="gradeBadgeClass(item.effective_grade)"
                      >
                        {{ item.effective_grade_label ?? 'Не выставлена' }}
                      </span>
                    </td>
                    <td class="px-4 py-2.5 text-xs">{{ item.effective_exam_date ?? '—' }}</td>
                    <td class="px-4 py-2.5 text-app-muted">{{ item.effective_teacher_name ?? '—' }}</td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>
        </div>
      </section>

      <!-- 2. Exam Sheet -->
      <section v-if="activeTab === 'exam-sheet'" class="space-y-4">
        <div
          class="no-print flex flex-wrap gap-3 rounded-2xl border border-app-border bg-app-card p-4"
        >
          <select
            v-model="esGroupId"
            aria-label="Группа"
            class="rounded-xl border border-app-border bg-app-canvas px-3 py-2 text-sm"
          >
            <option v-for="g in groups" :key="g.id" :value="g.id">{{ g.name }}</option>
          </select>
          <select
            v-model="esItemId"
            aria-label="Дисциплина учебного плана"
            class="flex-1 min-w-[240px] rounded-xl border border-app-border bg-app-canvas px-3 py-2 text-sm"
          >
            <option v-if="esCurriculumOptions.length === 0" :value="0">
              Нет предметов в учебном плане
            </option>
            <option v-for="c in esCurriculumOptions" :key="c.id" :value="c.id">
              {{ c.semester }} сем. — {{ c.discipline_name }} ({{ EXAM_TYPE_LABELS[c.exam_type] }})
            </option>
          </select>
        </div>

        <div
          v-if="esReport"
          class="rounded-2xl border border-app-border bg-app-card overflow-hidden content-reveal transition-opacity"
          :class="{ 'opacity-60': isBusy }"
        >
          <div class="p-5 border-b border-app-border bg-app-cardSubtle space-y-1">
            <h2 class="text-lg font-bold">
              Экзаменационная / зачётная ведомость — {{ esReport.group_name }}
            </h2>
            <p class="text-sm text-app-muted">
              Дисциплина: <strong>{{ esReport.discipline_name }}</strong> · Семестр
              {{ esReport.semester }} · {{ esReport.exam_type_label }} ({{ esReport.hours }} ч.) ·
              Средний балл: <strong>{{ esReport.average_gpa ?? '—' }}</strong>
            </p>
          </div>
          <div tabindex="0" role="region" aria-label="Экзаменационная ведомость" class="table-wrapper">
            <table class="text-sm text-left">
              <thead class="bg-app-cardSubtle border-b border-app-border text-app-muted">
                <tr>
                  <th class="px-4 py-3 font-semibold">№</th>
                  <th class="px-4 py-3 font-semibold">№ зачётки</th>
                  <th class="px-4 py-3 font-semibold">ФИО студента</th>
                  <th class="px-4 py-3 font-semibold">Оценка</th>
                  <th class="px-4 py-3 font-semibold">Дата сдачи</th>
                  <th class="px-4 py-3 font-semibold">Преподаватель</th>
                  <th class="px-4 py-3 font-semibold">Поп.</th>
                </tr>
              </thead>
              <tbody class="divide-y divide-app-border">
                <tr v-for="(row, idx) in esReport.rows" :key="row.student_id">
                  <td class="px-4 py-2.5 text-app-muted">{{ idx + 1 }}</td>
                  <td class="px-4 py-2.5 font-mono">{{ row.record_book_number }}</td>
                  <td class="px-4 py-2.5 font-medium">{{ row.full_name }}</td>
                  <td class="px-4 py-2.5">
                    <span
                      class="inline-flex rounded-full px-2.5 py-0.5 text-xs font-medium"
                      :class="gradeBadgeClass(row.grade)"
                    >
                      {{ row.grade_label }}
                    </span>
                  </td>
                  <td class="px-4 py-2.5 text-xs">{{ row.exam_date ?? '—' }}</td>
                  <td class="px-4 py-2.5 text-app-muted">{{ row.teacher_full_name ?? '—' }}</td>
                  <td class="px-4 py-2.5">{{ row.attempt ?? '—' }}</td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      </section>

      <!-- 3. Group Summary Matrix -->
      <section v-if="activeTab === 'group-summary'" class="space-y-4">
        <div
          class="no-print flex flex-wrap gap-3 rounded-2xl border border-app-border bg-app-card p-4"
        >
          <select
            v-model="gsGroupId"
            aria-label="Группа"
            class="rounded-xl border border-app-border bg-app-canvas px-3 py-2 text-sm"
          >
            <option v-for="g in groups" :key="g.id" :value="g.id">{{ g.name }}</option>
          </select>
          <select
            v-model="gsSemester"
            aria-label="Семестр"
            class="rounded-xl border border-app-border bg-app-canvas px-3 py-2 text-sm"
          >
            <option value="">Все семестры</option>
            <option v-for="sem in 12" :key="sem" :value="sem">{{ sem }} семестр</option>
          </select>
        </div>

        <div
          v-if="gsReport"
          class="rounded-2xl border border-app-border bg-app-card overflow-hidden content-reveal transition-opacity"
          :class="{ 'opacity-60': isBusy }"
        >
          <div class="p-5 border-b border-app-border bg-app-cardSubtle flex flex-wrap justify-between gap-2">
            <div>
              <h2 class="text-lg font-bold">Сводная ведомость группы {{ gsReport.group_name }}</h2>
              <p class="text-xs text-app-muted">
                {{ gsReport.department_name }} · {{ gsReport.specialty_code }} {{ gsReport.specialty_name }}
              </p>
            </div>
            <div class="flex flex-wrap gap-3 text-sm">
              <span>Ср. балл: <strong>{{ gsReport.average_gpa ?? '—' }}</strong></span>
              <span>Успеваемость: <strong>{{ gsReport.pass_rate_percent !== null ? `${gsReport.pass_rate_percent}%` : '—' }}</strong></span>
              <span>Качество (4/5): <strong>{{ gsReport.quality_rate_percent !== null ? `${gsReport.quality_rate_percent}%` : '—' }}</strong></span>
            </div>
          </div>

          <div tabindex="0" role="region" aria-label="Сводная матрица оценок" class="table-wrapper">
            <table class="text-xs text-left">
              <thead class="bg-app-cardSubtle border-b border-app-border text-app-muted">
                <tr>
                  <th class="px-3 py-2.5 font-semibold sticky left-0 bg-app-cardSubtle z-10">
                    Студент
                  </th>
                  <th
                    v-for="col in gsReport.columns"
                    :key="col.curriculum_item_id"
                    class="px-3 py-2.5 font-semibold min-w-[120px]"
                  >
                    <div>{{ col.discipline_name }}</div>
                    <div class="font-normal opacity-75">
                      {{ col.semester }} сем. · {{ col.exam_type_label }}
                    </div>
                  </th>
                  <th class="px-3 py-2.5 font-semibold">Ср. балл</th>
                  <th class="px-3 py-2.5 font-semibold">Долги</th>
                </tr>
              </thead>
              <tbody class="divide-y divide-app-border">
                <tr v-for="row in gsReport.rows" :key="row.student_id">
                  <th class="px-3 py-2 font-medium sticky left-0 bg-app-card whitespace-nowrap">
                    {{ row.full_name }}
                  </th>
                  <td
                    v-for="col in gsReport.columns"
                    :key="col.curriculum_item_id"
                    class="px-3 py-2"
                  >
                    <span
                      class="inline-flex rounded-full px-2 py-0.5 font-medium"
                      :class="gradeBadgeClass(row.grades[col.curriculum_item_id] ?? null)"
                    >
                      {{ row.grade_labels[col.curriculum_item_id] ?? '—' }}
                    </span>
                  </td>
                  <td class="px-3 py-2 font-semibold">{{ row.average_gpa ?? '—' }}</td>
                  <td class="px-3 py-2 font-semibold text-rose-600 dark:text-rose-400">
                    {{ row.debts_count }}
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      </section>

      <!-- 4. Academic Debts -->
      <section v-if="activeTab === 'debts'" class="space-y-4">
        <div
          class="no-print flex flex-wrap gap-3 rounded-2xl border border-app-border bg-app-card p-4"
        >
          <select
            v-model="debtsDeptId"
            aria-label="Отделение"
            class="rounded-xl border border-app-border bg-app-canvas px-3 py-2 text-sm"
          >
            <option value="">Все отделения</option>
            <option v-for="d in departments" :key="d.id" :value="d.id">{{ d.name }}</option>
          </select>
          <select
            v-model="debtsGroupId"
            aria-label="Группа"
            class="rounded-xl border border-app-border bg-app-canvas px-3 py-2 text-sm"
          >
            <option value="">Все группы</option>
            <option v-for="g in groups" :key="g.id" :value="g.id">{{ g.name }}</option>
          </select>
          <select
            v-model="debtsSemester"
            aria-label="Семестр"
            class="rounded-xl border border-app-border bg-app-canvas px-3 py-2 text-sm"
          >
            <option value="">Актуальные сессии (авто)</option>
            <option v-for="sem in 12" :key="sem" :value="sem">{{ sem }} семестр</option>
          </select>
        </div>

        <div
          v-if="debtsReport"
          class="rounded-2xl border border-app-border bg-app-card overflow-hidden content-reveal transition-opacity"
          :class="{ 'opacity-60': isBusy }"
        >
          <div class="p-5 border-b border-app-border bg-app-cardSubtle flex flex-wrap gap-4 text-sm">
            <span>Всего задолженностей: <strong class="text-rose-600 dark:text-rose-400">{{ debtsReport.total_debts }}</strong></span>
            <span>Студентов с долгами: <strong>{{ debtsReport.affected_students_count }}</strong></span>
          </div>
          <div tabindex="0" role="region" aria-label="Отчёт по задолженностям" class="table-wrapper">
            <table class="text-sm text-left">
              <thead class="bg-app-cardSubtle border-b border-app-border text-app-muted">
                <tr>
                  <th class="px-4 py-3 font-semibold">Студент</th>
                  <th class="px-4 py-3 font-semibold">Группа</th>
                  <th class="px-4 py-3 font-semibold">Сем.</th>
                  <th class="px-4 py-3 font-semibold">Дисциплина</th>
                  <th class="px-4 py-3 font-semibold">Последняя отметка</th>
                  <th class="px-4 py-3 font-semibold">Причина</th>
                </tr>
              </thead>
              <tbody class="divide-y divide-app-border">
                <tr v-if="debtsReport.items.length === 0">
                  <td colspan="6" class="px-4 py-8 text-center text-app-muted">
                    Академических задолженностей не обнаружено
                  </td>
                </tr>
                <tr
                  v-for="(item, idx) in debtsReport.items"
                  :key="`${item.student_id}-${item.curriculum_item_id}-${idx}`"
                >
                  <td class="px-4 py-2.5">
                    <div class="font-medium">{{ item.student_full_name }}</div>
                    <div class="text-xs font-mono text-app-muted">{{ item.record_book_number }}</div>
                  </td>
                  <td class="px-4 py-2.5 font-medium">{{ item.group_name }}</td>
                  <td class="px-4 py-2.5">{{ item.semester }}</td>
                  <td class="px-4 py-2.5">
                    <div>{{ item.discipline_name }}</div>
                    <div class="text-xs text-app-muted">{{ item.exam_type_label }}</div>
                  </td>
                  <td class="px-4 py-2.5">
                    <span
                      class="inline-flex rounded-full px-2.5 py-0.5 text-xs font-medium"
                      :class="gradeBadgeClass(item.last_grade)"
                    >
                      {{ item.last_grade_label }}
                    </span>
                  </td>
                  <td class="px-4 py-2.5 text-xs text-app-muted">{{ item.reason }}</td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      </section>

      <!-- 5. Departments & Specialties Summary -->
      <section v-if="activeTab === 'departments-summary'" class="space-y-4">
        <div
          class="no-print flex flex-wrap gap-3 rounded-2xl border border-app-border bg-app-card p-4"
        >
          <select
            v-model="depSummarySemester"
            aria-label="Семестр"
            class="rounded-xl border border-app-border bg-app-canvas px-3 py-2 text-sm"
          >
            <option value="">Весь период обучения</option>
            <option v-for="sem in 12" :key="sem" :value="sem">{{ sem }} семестр</option>
          </select>
        </div>

        <div
          v-if="depSummaryReport"
          tabindex="0"
          role="region"
          aria-label="Сводка по отделениям и специальностям"
          class="table-wrapper rounded-2xl border border-app-border bg-app-card content-reveal transition-opacity"
          :class="{ 'opacity-60': isBusy }"
        >
          <table class="text-sm text-left">
            <thead class="bg-app-cardSubtle border-b border-app-border text-app-muted">
              <tr>
                <th class="px-4 py-3 font-semibold">Отделение</th>
                <th class="px-4 py-3 font-semibold">Специальность</th>
                <th class="px-4 py-3 font-semibold">Групп</th>
                <th class="px-4 py-3 font-semibold">Студентов</th>
                <th class="px-4 py-3 font-semibold">Ср. балл</th>
                <th class="px-4 py-3 font-semibold">Успеваемость</th>
                <th class="px-4 py-3 font-semibold">Качество (4/5)</th>
                <th class="px-4 py-3 font-semibold">Долги</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-app-border">
              <tr v-if="depSummaryReport.items.length === 0">
                <td colspan="8" class="px-4 py-8 text-center text-app-muted">
                  Данных по специальностям пока нет
                </td>
              </tr>
              <tr v-for="row in depSummaryReport.items" :key="row.specialty_id">
                <td class="px-4 py-3 text-app-muted">{{ row.department_name }}</td>
                <td class="px-4 py-3 font-medium">
                  <span class="font-mono text-xs mr-1.5">{{ row.specialty_code }}</span>
                  {{ row.specialty_name }}
                </td>
                <td class="px-4 py-3">{{ row.groups_count }}</td>
                <td class="px-4 py-3">{{ row.active_students_count }}</td>
                <td class="px-4 py-3 font-semibold">{{ row.average_gpa ?? '—' }}</td>
                <td class="px-4 py-3">
                  {{ row.pass_rate_percent !== null ? `${row.pass_rate_percent}%` : '—' }}
                </td>
                <td class="px-4 py-3">
                  {{ row.quality_rate_percent !== null ? `${row.quality_rate_percent}%` : '—' }}
                </td>
                <td class="px-4 py-3 font-semibold text-rose-600 dark:text-rose-400">
                  {{ row.debts_count }}
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <LoadingPanel
        v-if="isBusy && !hasActiveReport"
        :loading="true"
        variant="report"
        label="Формирование отчёта..."
        class="no-print"
      />
    </div>
  </AppLayout>
</template>
