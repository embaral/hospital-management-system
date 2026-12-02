import { Component, inject, input, output, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';

import { errorMessage } from '../../core/error-message';
import { VitalsInput } from '../../core/models';
import { PatientApi } from '../patient-api';

@Component({
  selector: 'app-vitals-form',
  imports: [ReactiveFormsModule, MatButtonModule, MatFormFieldModule, MatInputModule],
  template: `
    <form [formGroup]="form" (ngSubmit)="submit()">
      <div class="fields">
        <mat-form-field appearance="outline">
          <mat-label>Heart rate (bpm)</mat-label>
          <input matInput type="number" formControlName="heart_rate" />
          <mat-error>Between 20 and 250</mat-error>
        </mat-form-field>
        <mat-form-field appearance="outline">
          <mat-label>BP systolic</mat-label>
          <input matInput type="number" formControlName="bp_systolic" />
          <mat-error>Between 50 and 260</mat-error>
        </mat-form-field>
        <mat-form-field appearance="outline">
          <mat-label>BP diastolic</mat-label>
          <input matInput type="number" formControlName="bp_diastolic" />
          <mat-error>Between 20 and 160</mat-error>
        </mat-form-field>
        <mat-form-field appearance="outline">
          <mat-label>Temperature (°C)</mat-label>
          <input matInput type="number" step="0.1" formControlName="temperature_c" />
          <mat-error>Between 30 and 45</mat-error>
        </mat-form-field>
      </div>

      @if (error()) {
        <p class="error-text">{{ error() }}</p>
      }

      <button mat-flat-button type="submit" [disabled]="form.invalid || saving()">Save</button>
      <button mat-button type="button" (click)="cancelled.emit()">Cancel</button>
    </form>
  `,
  styleUrl: './inline-form.scss',
})
export class VitalsForm {
  private api = inject(PatientApi);

  readonly patientId = input.required<number>();
  readonly saved = output<void>();
  readonly cancelled = output<void>();

  readonly saving = signal(false);
  readonly error = signal('');

  // same ranges the backend accepts
  readonly form = inject(FormBuilder).group({
    heart_rate: [null as number | null, range(20, 250)],
    bp_systolic: [null as number | null, range(50, 260)],
    bp_diastolic: [null as number | null, range(20, 160)],
    temperature_c: [null as number | null, range(30, 45)],
  });

  submit() {
    this.saving.set(true);
    this.error.set('');
    // the backend also checks that systolic > diastolic and returns a readable error
    this.api.recordVitals(this.patientId(), this.form.getRawValue() as VitalsInput).subscribe({
      next: () => this.saved.emit(),
      error: (err) => {
        this.error.set(errorMessage(err));
        this.saving.set(false);
      },
    });
  }
}

function range(min: number, max: number) {
  return [Validators.required, Validators.min(min), Validators.max(max)];
}
