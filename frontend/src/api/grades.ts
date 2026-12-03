import { ApiClient } from './client';
import type {
  BatchSheetPayload,
  GradeRecord,
  GradeValue,
  GroupSheetContextResponse,
} from '../types/grade';

export const gradesApi = {
  list(params?: {
    student_id?: number;
    group_id?: number;
    curriculum_item_id?: number;
    semester?: number;
    teacher_id?: number;
  }): Promise<GradeRecord[]> {
    return ApiClient.get('/api/grades', params);
  },
  create(payload: {
    student_id: number;
    curriculum_item_id: number;
    teacher_id: number;
    grade: GradeValue;
    exam_date: string;
    attempt?: number;
  }): Promise<GradeRecord> {
    return ApiClient.post('/api/grades', payload);
  },
  update(
    recordId: number,
    payload: {
      teacher_id?: number;
      grade?: GradeValue;
      exam_date?: string;
      attempt?: number;
    },
  ): Promise<GradeRecord> {
    return ApiClient.put(`/api/grades/${recordId}`, payload);
  },
  remove(recordId: number): Promise<void> {
    return ApiClient.delete(`/api/grades/${recordId}`);
  },
  getSheetContext(
    groupId: number,
    curriculumItemId: number,
  ): Promise<GroupSheetContextResponse> {
    return ApiClient.get('/api/grades/sheet-context', {
      group_id: groupId,
      curriculum_item_id: curriculumItemId,
    });
  },
  saveGroupSheet(payload: BatchSheetPayload): Promise<GradeRecord[]> {
    return ApiClient.post('/api/grades/sheet', payload);
  },
};
