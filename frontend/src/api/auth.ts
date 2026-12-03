import { ApiClient } from './client';
import type {
  AuthSessionResponse,
  LoginPayload,
  SetupAdminPayload,
  SetupStatusResponse,
  UserItem,
} from '../types/auth';

export const authApi = {
  getSetupStatus(): Promise<SetupStatusResponse> {
    return ApiClient.get<SetupStatusResponse>('/api/auth/setup-status', undefined, {
      skipUnauthorizedHandler: true,
    });
  },
  setupAdmin(payload: SetupAdminPayload): Promise<AuthSessionResponse> {
    return ApiClient.post<AuthSessionResponse>('/api/auth/setup', payload, {
      skipUnauthorizedHandler: true,
    });
  },
  login(payload: LoginPayload): Promise<AuthSessionResponse> {
    return ApiClient.post<AuthSessionResponse>('/api/auth/login', payload, {
      skipUnauthorizedHandler: true,
    });
  },
  getMe(skipUnauthorizedHandler = false): Promise<UserItem> {
    return ApiClient.get<UserItem>('/api/auth/me', undefined, {
      skipUnauthorizedHandler,
    });
  },
  logout(): Promise<void> {
    return ApiClient.post<void>('/api/auth/logout');
  },
  changePassword(currentPassword: string, newPassword: string): Promise<void> {
    return ApiClient.post<void>('/api/auth/change-password', {
      current_password: currentPassword,
      new_password: newPassword,
    });
  },
};
