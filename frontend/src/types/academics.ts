export type StudentStatus = 'active' | 'academic_leave' | 'expelled' | 'graduated';
export type ExamType = 'exam' | 'credit' | 'diff_credit';

export interface Department {
  id: number;
  name: string;
  short_name: string | null;
  created_at: string;
}

export interface Specialty {
  id: number;
  code: string;
  name: string;
  department_id: number;
  department_name: string;
  created_at: string;
}

export interface Group {
  id: number;
  name: string;
  specialty_id: number;
  specialty_code: string;
  specialty_name: string;
  department_id: number;
  department_name: string;
  admission_year: number;
  students_count: number;
  created_at: string;
}

export interface Student {
  id: number;
  record_book_number: string;
  last_name: string;
  first_name: string;
  middle_name: string | null;
  full_name: string;
  group_id: number;
  group_name: string;
  specialty_id: number;
  specialty_code: string;
  specialty_name: string;
  department_id: number;
  department_name: string;
  status: StudentStatus;
  created_at: string;
}

export interface Teacher {
  id: number;
  last_name: string;
  first_name: string;
  middle_name: string | null;
  full_name: string;
  position: string | null;
  created_at: string;
}

export interface Discipline {
  id: number;
  code: string | null;
  name: string;
  created_at: string;
}

export interface CurriculumItem {
  id: number;
  specialty_id: number;
  specialty_code: string;
  specialty_name: string;
  discipline_id: number;
  discipline_code: string | null;
  discipline_name: string;
  semester: number;
  exam_type: ExamType;
  hours: number;
  created_at: string;
}
