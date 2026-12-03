import { ApiClient } from './client';
import type {
  ActionLogListResponse,
  UserCreatePayload,
  UserItem,
  UserUpdatePayload,
} from '../types/auth';

export const usersApi = {
  list(): Promise<UserItem[]> {
    return ApiClient.get<UserItem[]>('/api/users');
  },
  create(payload: UserCreatePayload): Promise<UserItem> {
    return ApiClient.post<UserItem>('/api/users', payload);
  },
  update(userId: number, payload: UserUpdatePayload): Promise<UserItem> {
    return ApiClient.put<UserItem>(`/api/users/${userId}`, payload);
  },
  remove(userId: number): Promise<void> {
    return ApiClient.delete(`/api/users/${userId}`);
  },
  listAuditLogs(params?: {
    limit?: number;
    offset?: number;
    entity_type?: string;
    action?: string;
    username?: string;
  }): Promise<ActionLogListResponse> {
    return ApiClient.get<ActionLogListResponse>('/api/audit-logs', params);
  },
};
