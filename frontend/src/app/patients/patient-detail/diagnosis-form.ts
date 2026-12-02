import { Component, OnInit, inject, input, output, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { MatButtonModule } from '@angular/material/button';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';

import { errorMessage } from '../../core/error-message';
import { PatientApi } from '../patient-api';

@Component({
  selector: 'app-diagnosis-form',
  imports: [ReactiveFormsModule, MatButtonModule, MatFormFieldModule, MatInputModule],
  template: `
    <form [formGroup]="form" (ngSubmit)="submit()">
      <div class="fields">
        <mat-form-field appearance="outline" class="wide">
          <mat-label>Diagnosis</mat-label>
          <input matInput formControlName="diagnosis" />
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
export class DiagnosisForm implements OnInit {
  private api = inject(PatientApi);

  readonly patientId = input.required<number>();
  readonly current = input.required<string>();
  readonly saved = output<void>();
  readonly cancelled = output<void>();

  readonly saving = signal(false);
  readonly error = signal('');

  readonly form = inject(FormBuilder).nonNullable.group({
    diagnosis: ['', Validators.required],
  });

  ngOnInit() {
    this.form.setValue({ diagnosis: this.current() });
  }

  submit() {
    this.saving.set(true);
    this.error.set('');
    this.api.changeDiagnosis(this.patientId(), this.form.getRawValue().diagnosis).subscribe({
      next: () => this.saved.emit(),
      error: (err) => {
        this.error.set(errorMessage(err));
        this.saving.set(false);
      },
    });
  }
}
