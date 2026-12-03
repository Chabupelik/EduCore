import type { ExamType } from './academics';

export type GradeValue = '5' | '4' | '3' | '2' | 'passed' | 'failed' | 'absent';

export interface GradeRecord {
  id: number;
  student_id: number;
  student_full_name: string;
  record_book_number: string;
  group_id: number;
  group_name: string;
  curriculum_item_id: number;
  discipline_id: number;
  discipline_name: string;
  semester: number;
  exam_type: ExamType;
  teacher_id: number;
  teacher_full_name: string;
  grade: GradeValue;
  grade_label: string;
  exam_date: string;
  attempt: number;
  created_at: string;
}

export interface SheetStudentContext {
  student_id: number;
  record_book_number: string;
  full_name: string;
  status: string;
  latest_record_id: number | null;
  latest_grade: GradeValue | null;
  latest_exam_date: string | null;
  latest_teacher_id: number | null;
  latest_attempt: number;
  attempts_count: number;
}

export interface GroupSheetContextResponse {
  group_id: number;
  group_name: string;
  curriculum_item_id: number;
  discipline_name: string;
  semester: number;
  exam_type: ExamType;
  students: SheetStudentContext[];
}

export interface BatchSheetEntryPayload {
  student_id: number;
  grade: GradeValue;
  attempt: number;
}

export interface BatchSheetPayload {
  group_id: number;
  curriculum_item_id: number;
  teacher_id: number;
  exam_date: string;
  entries: BatchSheetEntryPayload[];
}
