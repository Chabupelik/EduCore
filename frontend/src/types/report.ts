import type { ExamType, StudentStatus } from './academics';
import type { GradeValue } from './grade';

export interface DashboardSummary {
  departments_count: number;
  specialties_count: number;
  groups_count: number;
  active_students_count: number;
  teachers_count: number;
  disciplines_count: number;
  debts_count: number;
  average_gpa: number | null;
}

export interface GradeAttemptInfo {
  id: number;
  attempt: number;
  grade: GradeValue;
  grade_label: string;
  exam_date: string;
  teacher_id: number;
  teacher_full_name: string;
}

export interface GradebookEntry {
  curriculum_item_id: number;
  discipline_id: number;
  discipline_code: string | null;
  discipline_name: string;
  semester: number;
  exam_type: ExamType;
  exam_type_label: string;
  hours: number;
  effective_grade: GradeValue | null;
  effective_grade_label: string | null;
  effective_exam_date: string | null;
  effective_teacher_name: string | null;
  effective_attempt: number | null;
  is_debt: boolean;
  attempts: GradeAttemptInfo[];
}

export interface GradebookSemester {
  semester: number;
  items: GradebookEntry[];
}

export interface StudentGradebookReport {
  student_id: number;
  record_book_number: string;
  full_name: string;
  status: StudentStatus;
  status_label: string;
  group_id: number;
  group_name: string;
  admission_year: number;
  specialty_code: string;
  specialty_name: string;
  department_name: string;
  average_gpa: number | null;
  passed_count: number;
  total_curriculum_count: number;
  debts_count: number;
  semesters: GradebookSemester[];
}

export interface ExamSheetRow {
  student_id: number;
  record_book_number: string;
  full_name: string;
  grade: GradeValue | null;
  grade_label: string;
  exam_date: string | null;
  teacher_full_name: string | null;
  attempt: number | null;
}

export interface ExamSheetReport {
  group_id: number;
  group_name: string;
  specialty_code: string;
  specialty_name: string;
  department_name: string;
  curriculum_item_id: number;
  discipline_name: string;
  semester: number;
  exam_type: ExamType;
  exam_type_label: string;
  hours: number;
  rows: ExamSheetRow[];
  average_gpa: number | null;
  stats: Record<string, number>;
}

export interface GroupSummaryColumn {
  curriculum_item_id: number;
  discipline_name: string;
  semester: number;
  exam_type: ExamType;
  exam_type_label: string;
}

export interface GroupSummaryRow {
  student_id: number;
  record_book_number: string;
  full_name: string;
  grades: Record<number, GradeValue | null>;
  grade_labels: Record<number, string>;
  average_gpa: number | null;
  debts_count: number;
}

export interface GroupSummaryReport {
  group_id: number;
  group_name: string;
  specialty_code: string;
  specialty_name: string;
  department_name: string;
  semester: number | null;
  columns: GroupSummaryColumn[];
  rows: GroupSummaryRow[];
  average_gpa: number | null;
  pass_rate_percent: number | null;
  quality_rate_percent: number | null;
}

export interface DebtRecord {
  student_id: number;
  record_book_number: string;
  student_full_name: string;
  group_id: number;
  group_name: string;
  specialty_code: string;
  department_name: string;
  curriculum_item_id: number;
  semester: number;
  discipline_name: string;
  exam_type: ExamType;
  exam_type_label: string;
  reason: string;
  last_grade: GradeValue | null;
  last_grade_label: string;
  last_exam_date: string | null;
  attempts_count: number;
}

export interface DebtsReport {
  total_debts: number;
  affected_students_count: number;
  items: DebtRecord[];
}

export interface SpecialtySummaryRow {
  specialty_id: number;
  specialty_code: string;
  specialty_name: string;
  department_id: number;
  department_name: string;
  groups_count: number;
  active_students_count: number;
  total_grade_records: number;
  average_gpa: number | null;
  pass_rate_percent: number | null;
  quality_rate_percent: number | null;
  debts_count: number;
}

export interface DepartmentsSummaryReport {
  semester: number | null;
  items: SpecialtySummaryRow[];
}
