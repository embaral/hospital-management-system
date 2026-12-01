import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';

import { Patient, PrescriptionInput, TimelineEvent, VitalsInput } from '../core/models';

@Injectable({ providedIn: 'root' })
export class PatientApi {
  private http = inject(HttpClient);

  getPatient(id: number) {
    return this.http.get<Patient>(`/api/v1/patients/${id}`);
  }

  getTimeline(id: number) {
    return this.http.get<TimelineEvent[]>(`/api/v1/patients/${id}/timeline`);
  }

  recordVitals(patientId: number, vitals: VitalsInput) {
    return this.http.post(`/api/v1/patients/${patientId}/vitals`, vitals);
  }

  prescribe(patientId: number, prescription: PrescriptionInput) {
    return this.http.post(`/api/v1/patients/${patientId}/prescriptions`, prescription);
  }

  markGiven(prescriptionId: number) {
    return this.http.post(`/api/v1/prescriptions/${prescriptionId}/administrations`, {});
  }

  changeDiagnosis(patientId: number, diagnosis: string) {
    return this.http.put(`/api/v1/patients/${patientId}/diagnosis`, { diagnosis });
  }

  recordVisit(patientId: number, notes: string) {
    return this.http.post(`/api/v1/patients/${patientId}/visits`, { notes });
  }
}
