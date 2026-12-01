import { Component, inject, input, output, signal } from '@angular/core';
import { DatePipe } from '@angular/common';
import { MatButtonModule } from '@angular/material/button';
import { MatCardModule } from '@angular/material/card';
import { MatSnackBar } from '@angular/material/snack-bar';

import { AuthService } from '../../core/auth.service';
import { errorMessage } from '../../core/error-message';
import { Prescription } from '../../core/models';
import { PatientApi } from '../patient-api';
import { PrescriptionForm } from './prescription-form';

@Component({
  selector: 'app-prescriptions',
  imports: [DatePipe, MatButtonModule, MatCardModule, PrescriptionForm],
  template: `
    <mat-card class="card">
      <div class="card-header">
        <h2>Prescriptions</h2>
        @if (auth.can('prescribe')) {
          <button mat-stroked-button (click)="formOpen.set(!formOpen())">Prescribe</button>
        }
      </div>
      @if (formOpen()) {
        <app-prescription-form
          [patientId]="patientId()"
          (saved)="onSaved('Medication prescribed')"
          (cancelled)="formOpen.set(false)"
        />
      }

      @if (prescriptions().length) {
        <table class="table">
          <thead>
            <tr>
              <th>Drug</th>
              <th>Dose</th>
              <th>Last given</th>
              <th></th>
            </tr>
          </thead>
          <tbody>
            @for (rx of prescriptions(); track rx.id) {
              <tr>
                <td>{{ rx.drug_name }}</td>
                <td>{{ rx.dose }} {{ rx.route }}, {{ rx.frequency }}</td>
                <td>{{ (rx.last_given_at | date: 'd MMM, HH:mm') ?? 'Not given yet' }}</td>
                <td class="actions">
                  @if (auth.can('administer_medication')) {
                    <button mat-button (click)="markGiven(rx)">Mark as given</button>
                  }
                </td>
              </tr>
            }
          </tbody>
        </table>
      } @else {
        <p class="muted">No prescriptions.</p>
      }
    </mat-card>
  `,
  styles: `
    .actions {
      text-align: right;
    }
  `,
})
export class Prescriptions {
  private api = inject(PatientApi);
  private snackBar = inject(MatSnackBar);
  readonly auth = inject(AuthService);

  readonly patientId = input.required<number>();
  readonly prescriptions = input.required<Prescription[]>();
  readonly saved = output<string>();

  readonly formOpen = signal(false);

  onSaved(message: string) {
    this.formOpen.set(false);
    this.saved.emit(message);
  }

  markGiven(prescription: Prescription) {
    this.api.markGiven(prescription.id).subscribe({
      next: () => this.saved.emit(`${prescription.drug_name} marked as given`),
      error: (err) => this.snackBar.open(errorMessage(err), 'OK', { duration: 5000 }),
    });
  }
}
