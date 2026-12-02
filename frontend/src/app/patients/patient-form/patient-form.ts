import { Component, OnInit, inject, signal } from '@angular/core';
import { TitleCasePipe } from '@angular/common';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { MatButtonModule } from '@angular/material/button';
import { MatCardModule } from '@angular/material/card';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatSelectModule } from '@angular/material/select';

import { errorMessage } from '../../core/error-message';
import { PatientInput, Ward } from '../../core/models';
import { PatientApi } from '../patient-api';
import { PatientsStore } from '../patients.store';

const HEALTH_PLANS = ['clalit', 'maccabi', 'meuhedet', 'leumit'];

@Component({
  selector: 'app-patient-form',
  imports: [
    TitleCasePipe,
    ReactiveFormsModule,
    RouterLink,
    MatButtonModule,
    MatCardModule,
    MatFormFieldModule,
    MatInputModule,
    MatSelectModule,
  ],
  templateUrl: './patient-form.html',
  styleUrl: './patient-form.scss',
})
export class PatientForm implements OnInit {
  private api = inject(PatientApi);
  private store = inject(PatientsStore);
  private router = inject(Router);

  // /patients/new -> create, /patients/:id/edit -> edit
  readonly patientId = Number(inject(ActivatedRoute).snapshot.paramMap.get('id')) || null;
  readonly isEdit = this.patientId !== null;

  readonly healthPlans = HEALTH_PLANS;
  readonly wards = signal<Ward[]>([]);
  readonly saving = signal(false);
  readonly error = signal('');

  readonly form = inject(FormBuilder).nonNullable.group({
    first_name: ['', Validators.required],
    last_name: ['', Validators.required],
    national_id: ['', [Validators.required, Validators.pattern(/^\d{9}$/)]],
    sex: ['', Validators.required],
    birth_date: ['', Validators.required],
    health_plan: ['', Validators.required],
    ward_id: [null as number | null, Validators.required],
    diagnosis: ['', Validators.required],
  });

  ngOnInit() {
    this.api.getWards().subscribe((wards) => this.wards.set(wards));

    if (this.patientId) {
      // the diagnosis is changed by a doctor on the patient page, not here
      this.form.controls.diagnosis.disable();
      this.api.getPatient(this.patientId).subscribe({
        next: (patient) => this.form.patchValue({ ...patient, ward_id: patient.ward.id }),
        error: (err) => this.error.set(errorMessage(err)),
      });
    }
  }

  submit() {
    this.saving.set(true);
    this.error.set('');

    const data = this.form.getRawValue() as PatientInput;
    if (this.patientId) {
      delete data.diagnosis;
    }
    const request = this.patientId
      ? this.api.updatePatient(this.patientId, data)
      : this.api.createPatient(data);

    request.subscribe({
      next: (patient) => {
        this.store.load(); // refresh the cached list in the background
        this.router.navigate(['/patients', patient.id]);
      },
      error: (err) => {
        this.error.set(errorMessage(err));
        this.saving.set(false);
      },
    });
  }
}
