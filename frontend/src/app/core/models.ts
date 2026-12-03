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

export interface StaffRef {
  id: number;
  name: string;
  role: Role;
}

export interface Vitals {
  id: number;
  heart_rate: number;
  bp_systolic: number;
  bp_diastolic: number;
  temperature_c: string;
  recorded_at: string;
  recorded_by: StaffRef | null;
}

export interface Prescription {
  id: number;
  drug_name: string;
  dose: string;
  route: string;
  frequency: string;
  prescribed_by: StaffRef | null;
  prescribed_at: string;
  last_given_at: string | null;
}

export interface Patient {
  id: number;
  national_id: string;
  first_name: string;
  last_name: string;
  sex: 'M' | 'F' | 'O';
  birth_date: string;
  age: number;
  health_plan: string;
  ward: Ward;
  admitted_at: string;
  diagnosis: string;
  latest_vitals: Vitals | null;
  prescriptions: Prescription[];
}

export type EventType =
  | 'vitals_recorded'
  | 'medication_prescribed'
  | 'medication_given'
  | 'diagnosis_changed'
  | 'visit'
  | 'ward_changed'
  | 'discharged';

export interface TimelineEvent {
  id: number;
  event_type: EventType;
  occurred_at: string;
  summary: string;
  actor: StaffRef | null;
}

// sent to the API

export interface VitalsInput {
  heart_rate: number;
  bp_systolic: number;
  bp_diastolic: number;
  temperature_c: number;
}

export interface PrescriptionInput {
  drug_name: string;
  dose: string;
  route: string;
  frequency: string;
}

export interface PatientInput {
  national_id: string;
  first_name: string;
  last_name: string;
  sex: string;
  birth_date: string;
  health_plan: string;
  ward_id: number;
  diagnosis?: string; // only when creating; doctors change it on the patient page
}
