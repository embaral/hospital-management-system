export type Role = 'doctor' | 'nurse' | 'secretary';

export type Permission =
  | 'view_patients'
  | 'manage_patients'
  | 'change_diagnosis'
  | 'record_vitals'
  | 'prescribe'
  | 'administer_medication'
  | 'record_visit';

export interface User {
  id: number;
  username: string;
  full_name: string;
  role: Role;
  permissions: Permission[];
}

export interface LoginResponse {
  access_token: string;
  user: User;
}
