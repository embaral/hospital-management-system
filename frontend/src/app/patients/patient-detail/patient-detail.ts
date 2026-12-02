import { Component, OnInit, inject, signal } from '@angular/core';
import { DatePipe, TitleCasePipe } from '@angular/common';
import { HttpErrorResponse } from '@angular/common/http';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { forkJoin } from 'rxjs';
import { MatButtonModule } from '@angular/material/button';
import { MatCardModule } from '@angular/material/card';
import { MatProgressBarModule } from '@angular/material/progress-bar';
import { MatSnackBar } from '@angular/material/snack-bar';

import { AuthService } from '../../core/auth.service';
import { errorMessage } from '../../core/error-message';
import { Patient, Prescription, TimelineEvent } from '../../core/models';
import { PatientApi } from '../patient-api';
import { PatientsStore } from '../patients.store';
import { DiagnosisForm } from './diagnosis-form';
import { PrescriptionForm } from './prescription-form';
import { VisitForm } from './visit-form';
import { VitalsForm } from './vitals-form';

type OpenForm = 'vitals' | 'prescription' | 'diagnosis' | 'visit' | null;

const SEX_LABELS = { M: 'Male', F: 'Female', O: 'Other' };

@Component({
  selector: 'app-patient-detail',
  imports: [
    DatePipe,
    TitleCasePipe,
    RouterLink,
    MatButtonModule,
    MatCardModule,
    MatProgressBarModule,
    DiagnosisForm,
    PrescriptionForm,
    VisitForm,
    VitalsForm,
  ],
  templateUrl: './patient-detail.html',
  styleUrl: './patient-detail.scss',
})
export class PatientDetail implements OnInit {
  private api = inject(PatientApi);
  private route = inject(ActivatedRoute);
  private router = inject(Router);
  private store = inject(PatientsStore);
  private snackBar = inject(MatSnackBar);
  readonly auth = inject(AuthService);

  readonly sexLabels = SEX_LABELS;
  readonly patientId = Number(this.route.snapshot.paramMap.get('id'));

  readonly patient = signal<Patient | null>(null);
  readonly timeline = signal<TimelineEvent[]>([]);
  readonly loading = signal(true);
  readonly error = signal('');
  readonly notFound = signal(false);
  readonly openForm = signal<OpenForm>(null);

  ngOnInit() {
    this.load();
  }

  load() {
    this.loading.set(true);
    this.error.set('');
    forkJoin({
      patient: this.api.getPatient(this.patientId),
      timeline: this.api.getTimeline(this.patientId),
    }).subscribe({
      next: ({ patient, timeline }) => {
        this.patient.set(patient);
        this.timeline.set(timeline);
        this.loading.set(false);
      },
      error: (err: HttpErrorResponse) => {
        this.notFound.set(err.status === 404);
        this.error.set(errorMessage(err));
        this.loading.set(false);
      },
    });
  }

  toggleForm(form: OpenForm) {
    this.openForm.set(this.openForm() === form ? null : form);
  }

  // called by the forms after a successful save
  onSaved(message: string) {
    this.openForm.set(null);
    this.snackBar.open(message, 'OK', { duration: 3000 });
    this.load();
  }

  markGiven(prescription: Prescription) {
    this.api.markGiven(prescription.id).subscribe({
      next: () => this.onSaved(`${prescription.drug_name} marked as given`),
      error: (err) => this.snackBar.open(errorMessage(err), 'OK', { duration: 5000 }),
    });
  }

  deletePatient(patient: Patient) {
    if (!confirm(`Delete ${patient.first_name} ${patient.last_name}? This can't be undone.`)) {
      return;
    }
    this.api.deletePatient(patient.id).subscribe({
      next: () => {
        this.store.removePatient(patient.id);
        this.snackBar.open('Patient deleted', 'OK', { duration: 3000 });
        this.router.navigate(['/']);
      },
      error: (err) => this.snackBar.open(errorMessage(err), 'OK', { duration: 5000 }),
    });
  }
}
