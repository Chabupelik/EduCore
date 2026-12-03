import type { ExamType, StudentStatus } from '../types/academics';
import type { UserRole } from '../types/auth';
import type { GradeValue } from '../types/grade';

export const ROLE_LABELS: Record<UserRole, string> = {
  admin: 'Администратор',
  staff: 'Методист учебной части',
  viewer: 'Просмотр',
};

export const STUDENT_STATUS_LABELS: Record<StudentStatus, string> = {
  active: 'Обучается',
  academic_leave: 'Академ. отпуск',
  expelled: 'Отчислен',
  graduated: 'Выпускник',
};

export const STUDENT_STATUS_BADGE: Record<StudentStatus, string> = {
  active: 'bg-emerald-500/15 text-emerald-700 dark:text-emerald-300',
  academic_leave: 'bg-amber-500/15 text-amber-700 dark:text-amber-300',
  expelled: 'bg-rose-500/15 text-rose-700 dark:text-rose-300',
  graduated: 'bg-blue-500/15 text-blue-700 dark:text-blue-300',
};

export const EXAM_TYPE_LABELS: Record<ExamType, string> = {
  exam: 'Экзамен',
  credit: 'Зачёт',
  diff_credit: 'Диф. зачёт',
};

export const GRADE_LABELS: Record<GradeValue, string> = {
  '5': '5 (отлично)',
  '4': '4 (хорошо)',
  '3': '3 (удовл.)',
  '2': '2 (неуд.)',
  passed: 'Зачтено',
  failed: 'Не зачтено',
  absent: 'Неявка',
};

export const EXAM_GRADE_OPTIONS: { value: GradeValue; label: string }[] = [
  { value: '5', label: '5 (отлично)' },
  { value: '4', label: '4 (хорошо)' },
  { value: '3', label: '3 (удовлетворительно)' },
  { value: '2', label: '2 (неудовлетворительно)' },
  { value: 'absent', label: 'Неявка' },
];

export const CREDIT_GRADE_OPTIONS: { value: GradeValue; label: string }[] = [
  { value: 'passed', label: 'Зачтено' },
  { value: 'failed', label: 'Не зачтено' },
  { value: 'absent', label: 'Неявка' },
];

export function gradeOptionsForExamType(examType: ExamType) {
  return examType === 'credit' ? CREDIT_GRADE_OPTIONS : EXAM_GRADE_OPTIONS;
}

export function gradeBadgeClass(grade: GradeValue | null): string {
  if (!grade) {
    return 'bg-slate-200/70 text-slate-600 dark:bg-slate-800 dark:text-slate-400';
  }
  if (grade === '5' || grade === 'passed') {
    return 'bg-emerald-500/15 text-emerald-700 dark:text-emerald-300';
  }
  if (grade === '4') {
    return 'bg-blue-500/15 text-blue-700 dark:text-blue-300';
  }
  if (grade === '3') {
    return 'bg-amber-500/15 text-amber-700 dark:text-amber-300';
  }
  return 'bg-rose-500/15 text-rose-700 dark:text-rose-300';
}
