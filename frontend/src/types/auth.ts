export type UserRole = 'admin' | 'staff' | 'viewer';

export interface UserItem {
  id: number;
  username: string;
  last_name: string;
  first_name: string;
  middle_name: string | null;
  full_name: string;
  role: UserRole;
  is_active: boolean;
  created_at: string;
}

export interface AuthSessionResponse {
  token: string;
  expires_in_seconds: number;
  user: UserItem;
}

export interface SetupStatusResponse {
  needs_setup: boolean;
}

export interface LoginPayload {
  username: string;
  password: string;
}

export interface SetupAdminPayload {
  username: string;
  password: string;
  last_name: string;
  first_name: string;
  middle_name?: string | null;
}

export interface UserCreatePayload {
  username: string;
  password: string;
  last_name: string;
  first_name: string;
  middle_name?: string | null;
  role: UserRole;
  is_active: boolean;
}

export interface UserUpdatePayload {
  last_name?: string;
  first_name?: string;
  middle_name?: string | null;
  role?: UserRole;
  is_active?: boolean;
  password?: string;
}

export interface ActionLogItem {
  id: number;
  user_id: number | null;
  username: string;
  action: string;
  entity_type: string;
  entity_id: number | null;
  details: string | null;
  created_at: string;
}

export interface ActionLogListResponse {
  items: ActionLogItem[];
  total: number;
}
