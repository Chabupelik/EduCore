import { ApiClient } from './client';
import type {
  CurriculumItem,
  Department,
  Discipline,
  ExamType,
  Group,
  Specialty,
  Student,
  StudentStatus,
  Teacher,
} from '../types/academics';

export const academicsApi = {
  // Departments
  listDepartments(): Promise<Department[]> {
    return ApiClient.get('/api/departments');
  },
  createDepartment(payload: { name: string; short_name?: string | null }): Promise<Department> {
    return ApiClient.post('/api/departments', payload);
  },
  updateDepartment(
    id: number,
    payload: { name?: string; short_name?: string | null },
  ): Promise<Department> {
    return ApiClient.put(`/api/departments/${id}`, payload);
  },
  deleteDepartment(id: number): Promise<void> {
    return ApiClient.delete(`/api/departments/${id}`);
  },

  // Specialties
  listSpecialties(departmentId?: number): Promise<Specialty[]> {
    return ApiClient.get('/api/specialties', { department_id: departmentId });
  },
  createSpecialty(payload: {
    code: string;
    name: string;
    department_id: number;
  }): Promise<Specialty> {
    return ApiClient.post('/api/specialties', payload);
  },
  updateSpecialty(
    id: number,
    payload: { code?: string; name?: string; department_id?: number },
  ): Promise<Specialty> {
    return ApiClient.put(`/api/specialties/${id}`, payload);
  },
  deleteSpecialty(id: number): Promise<void> {
    return ApiClient.delete(`/api/specialties/${id}`);
  },

  // Groups
  listGroups(params?: { specialty_id?: number; department_id?: number }): Promise<Group[]> {
    return ApiClient.get('/api/groups', params);
  },
  createGroup(payload: {
    name: string;
    specialty_id: number;
    admission_year: number;
  }): Promise<Group> {
    return ApiClient.post('/api/groups', payload);
  },
  updateGroup(
    id: number,
    payload: { name?: string; specialty_id?: number; admission_year?: number },
  ): Promise<Group> {
    return ApiClient.put(`/api/groups/${id}`, payload);
  },
  deleteGroup(id: number): Promise<void> {
    return ApiClient.delete(`/api/groups/${id}`);
  },

  // Students
  listStudents(params?: {
    group_id?: number;
    specialty_id?: number;
    department_id?: number;
    status?: StudentStatus | '';
    search?: string;
  }): Promise<Student[]> {
    return ApiClient.get('/api/students', params);
  },
  getStudent(id: number): Promise<Student> {
    return ApiClient.get(`/api/students/${id}`);
  },
  createStudent(payload: {
    record_book_number: string;
    last_name: string;
    first_name: string;
    middle_name?: string | null;
    group_id: number;
    status: StudentStatus;
  }): Promise<Student> {
    return ApiClient.post('/api/students', payload);
  },
  updateStudent(
    id: number,
    payload: {
      record_book_number?: string;
      last_name?: string;
      first_name?: string;
      middle_name?: string | null;
      group_id?: number;
      status?: StudentStatus;
    },
  ): Promise<Student> {
    return ApiClient.put(`/api/students/${id}`, payload);
  },
  deleteStudent(id: number): Promise<void> {
    return ApiClient.delete(`/api/students/${id}`);
  },

  // Teachers
  listTeachers(search?: string): Promise<Teacher[]> {
    return ApiClient.get('/api/teachers', { search });
  },
  createTeacher(payload: {
    last_name: string;
    first_name: string;
    middle_name?: string | null;
    position?: string | null;
  }): Promise<Teacher> {
    return ApiClient.post('/api/teachers', payload);
  },
  updateTeacher(
    id: number,
    payload: {
      last_name?: string;
      first_name?: string;
      middle_name?: string | null;
      position?: string | null;
    },
  ): Promise<Teacher> {
    return ApiClient.put(`/api/teachers/${id}`, payload);
  },
  deleteTeacher(id: number): Promise<void> {
    return ApiClient.delete(`/api/teachers/${id}`);
  },

  // Disciplines
  listDisciplines(search?: string): Promise<Discipline[]> {
    return ApiClient.get('/api/disciplines', { search });
  },
  createDiscipline(payload: { code?: string | null; name: string }): Promise<Discipline> {
    return ApiClient.post('/api/disciplines', payload);
  },
  updateDiscipline(
    id: number,
    payload: { code?: string | null; name?: string },
  ): Promise<Discipline> {
    return ApiClient.put(`/api/disciplines/${id}`, payload);
  },
  deleteDiscipline(id: number): Promise<void> {
    return ApiClient.delete(`/api/disciplines/${id}`);
  },

  // Curriculum
  listCurriculum(params?: {
    specialty_id?: number;
    discipline_id?: number;
    semester?: number;
  }): Promise<CurriculumItem[]> {
    return ApiClient.get('/api/curriculum', params);
  },
  createCurriculumItem(payload: {
    specialty_id: number;
    discipline_id: number;
    semester: number;
    exam_type: ExamType;
    hours: number;
  }): Promise<CurriculumItem> {
    return ApiClient.post('/api/curriculum', payload);
  },
  updateCurriculumItem(
    id: number,
    payload: {
      specialty_id?: number;
      discipline_id?: number;
      semester?: number;
      exam_type?: ExamType;
      hours?: number;
    },
  ): Promise<CurriculumItem> {
    return ApiClient.put(`/api/curriculum/${id}`, payload);
  },
  deleteCurriculumItem(id: number): Promise<void> {
    return ApiClient.delete(`/api/curriculum/${id}`);
  },
};
