import { ApiClient } from './client';
import type {
  DashboardSummary,
  DebtsReport,
  DepartmentsSummaryReport,
  ExamSheetReport,
  GroupSummaryReport,
  StudentGradebookReport,
} from '../types/report';

export const reportsApi = {
  getDashboard(): Promise<DashboardSummary> {
    return ApiClient.get('/api/reports/dashboard');
  },
  getStudentGradebook(
    studentId: number,
    semester?: number,
  ): Promise<StudentGradebookReport> {
    return ApiClient.get(`/api/reports/gradebook/${studentId}`, { semester });
  },
  exportStudentGradebook(studentId: number, semester?: number): Promise<void> {
    return ApiClient.downloadBlob(
      `/api/reports/gradebook/${studentId}/export`,
      `gradebook_${studentId}.xlsx`,
      { semester },
    );
  },
  getExamSheet(
    groupId: number,
    curriculumItemId: number,
  ): Promise<ExamSheetReport> {
    return ApiClient.get('/api/reports/exam-sheet', {
      group_id: groupId,
      curriculum_item_id: curriculumItemId,
    });
  },
  exportExamSheet(groupId: number, curriculumItemId: number): Promise<void> {
    return ApiClient.downloadBlob(
      '/api/reports/exam-sheet/export',
      `exam_sheet_${groupId}_${curriculumItemId}.xlsx`,
      { group_id: groupId, curriculum_item_id: curriculumItemId },
    );
  },
  getGroupSummary(
    groupId: number,
    semester?: number,
  ): Promise<GroupSummaryReport> {
    return ApiClient.get('/api/reports/group-summary', {
      group_id: groupId,
      semester,
    });
  },
  exportGroupSummary(groupId: number, semester?: number): Promise<void> {
    return ApiClient.downloadBlob(
      '/api/reports/group-summary/export',
      `group_summary_${groupId}.xlsx`,
      { group_id: groupId, semester },
    );
  },
  getDebts(params?: {
    department_id?: number;
    specialty_id?: number;
    group_id?: number;
    semester?: number;
  }): Promise<DebtsReport> {
    return ApiClient.get('/api/reports/debts', params);
  },
  exportDebts(params?: {
    department_id?: number;
    specialty_id?: number;
    group_id?: number;
    semester?: number;
  }): Promise<void> {
    return ApiClient.downloadBlob(
      '/api/reports/debts/export',
      'academic_debts.xlsx',
      params,
    );
  },
  getDepartmentsSummary(semester?: number): Promise<DepartmentsSummaryReport> {
    return ApiClient.get('/api/reports/departments-summary', { semester });
  },
  exportDepartmentsSummary(semester?: number): Promise<void> {
    return ApiClient.downloadBlob(
      '/api/reports/departments-summary/export',
      'departments_summary.xlsx',
      { semester },
    );
  },
};
