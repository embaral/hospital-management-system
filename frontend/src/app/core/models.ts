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

export interface Ward {
  id: number;
  code: string;
  name: string;
}

export interface PatientSummary {
  id: number;
  national_id: string;
  first_name: string;
  last_name: string;
  sex: 'M' | 'F' | 'O';
  age: number;
  diagnosis: string;
  last_vitals_at: string | null;
}

export interface WardGroup {
  ward: Ward;
  patients: PatientSummary[];
}
