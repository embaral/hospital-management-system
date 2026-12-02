import { Component, OnInit, inject, signal } from '@angular/core';
import { HttpErrorResponse } from '@angular/common/http';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { forkJoin } from 'rxjs';
import { MatButtonModule } from '@angular/material/button';
import { MatProgressBarModule } from '@angular/material/progress-bar';
import { MatSnackBar } from '@angular/material/snack-bar';

import { AuthService } from '../../core/auth.service';
import { errorMessage } from '../../core/error-message';
import { Patient, TimelineEvent } from '../../core/models';
import { PatientApi } from '../patient-api';
import { PatientsStore } from '../patients.store';
import { MedicalInfo } from './medical-info';
import { PersonalInfo } from './personal-info';
import { Prescriptions } from './prescriptions';
import { Timeline } from './timeline';

@Component({
  selector: 'app-patient-detail',
  imports: [
    RouterLink,
    MatButtonModule,
    MatProgressBarModule,
    MedicalInfo,
    PersonalInfo,
    Prescriptions,
    Timeline,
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

  readonly patientId = Number(this.route.snapshot.paramMap.get('id'));

  readonly patient = signal<Patient | null>(null);
  readonly timeline = signal<TimelineEvent[]>([]);
  readonly loading = signal(true);
  readonly error = signal('');
  readonly notFound = signal(false);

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

  // a section saved something: show it and reload the patient and timeline
  onSaved(message: string) {
    this.snackBar.open(message, 'OK', { duration: 3000 });
    this.load();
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
