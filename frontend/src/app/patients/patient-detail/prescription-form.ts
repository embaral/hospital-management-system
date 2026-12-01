import { Component, inject, input, output, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';

import { errorMessage } from '../../core/error-message';
import { PatientApi } from '../patient-api';

@Component({
  selector: 'app-prescription-form',
  imports: [ReactiveFormsModule, MatButtonModule, MatFormFieldModule, MatInputModule],
  template: `
    <form [formGroup]="form" (ngSubmit)="submit()">
      <div class="fields">
        <mat-form-field appearance="outline">
          <mat-label>Drug</mat-label>
          <input matInput formControlName="drug_name" />
        </mat-form-field>
        <mat-form-field appearance="outline">
          <mat-label>Dose</mat-label>
          <input matInput formControlName="dose" placeholder="500 mg" />
        </mat-form-field>
        <mat-form-field appearance="outline">
          <mat-label>Route</mat-label>
          <input matInput formControlName="route" placeholder="PO / IV" />
        </mat-form-field>
        <mat-form-field appearance="outline">
          <mat-label>Frequency</mat-label>
          <input matInput formControlName="frequency" placeholder="every 8 hours" />
        </mat-form-field>
      </div>

      @if (error()) {
        <p class="error-text">{{ error() }}</p>
      }

      <button mat-flat-button type="submit" [disabled]="form.invalid || saving()">Prescribe</button>
      <button mat-button type="button" (click)="cancelled.emit()">Cancel</button>
    </form>
  `,
  styleUrl: './inline-form.scss',
})
export class PrescriptionForm {
  private api = inject(PatientApi);

  readonly patientId = input.required<number>();
  readonly saved = output<void>();
  readonly cancelled = output<void>();

  readonly saving = signal(false);
  readonly error = signal('');

  readonly form = inject(FormBuilder).nonNullable.group({
    drug_name: ['', Validators.required],
    dose: ['', Validators.required],
    route: ['', Validators.required],
    frequency: ['', Validators.required],
  });

  submit() {
    this.saving.set(true);
    this.error.set('');
    this.api.prescribe(this.patientId(), this.form.getRawValue()).subscribe({
      next: () => this.saved.emit(),
      error: (err) => {
        this.error.set(errorMessage(err));
        this.saving.set(false);
      },
    });
  }
}
