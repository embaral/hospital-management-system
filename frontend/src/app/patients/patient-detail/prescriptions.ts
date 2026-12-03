import { Component, inject, input, output, signal } from '@angular/core';
import { DatePipe } from '@angular/common';
import { MatButtonModule } from '@angular/material/button';
import { MatSnackBar } from '@angular/material/snack-bar';

import { AuthService } from '../../core/auth.service';
import { errorMessage } from '../../core/error-message';
import { Prescription } from '../../core/models';
import { Card } from '../../shared/card';
import { Icon } from '../../shared/icon';
import { PatientApi } from '../patient-api';
import { PrescriptionForm } from './prescription-form';

@Component({
  selector: 'app-prescriptions',
  imports: [DatePipe, MatButtonModule, Card, Icon, PrescriptionForm],
  template: `
    <app-card title="Prescriptions">
      @if (auth.can('prescribe')) {
        <button cardActions mat-stroked-button (click)="formOpen.set(!formOpen())">
          <app-icon matButtonIcon name="add" />
          Prescribe
        </button>
      }

      @if (formOpen()) {
        <app-prescription-form
          [patientId]="patientId()"
          (saved)="onSaved('Medication prescribed')"
          (cancelled)="formOpen.set(false)"
        />
      }

      @for (rx of prescriptions(); track rx.id) {
        <div class="item">
          <div>
            <div>
              <strong>{{ rx.drug_name }}</strong>
              <span class="muted"> {{ rx.dose }} {{ rx.route }}, {{ rx.frequency }}</span>
            </div>
            <div class="muted small">
              @if (rx.last_given_at) {
                Last given {{ rx.last_given_at | date: 'd MMM, HH:mm' }}
              } @else {
                Not given yet
              }
            </div>
          </div>
          @if (auth.can('administer_medication')) {
            <button mat-stroked-button [disabled]="givingId() === rx.id" (click)="markGiven(rx)">
              Mark as given
            </button>
          }
        </div>
      } @empty {
        <p class="muted">No prescriptions.</p>
      }
    </app-card>
  `,
  styles: `
    .item {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 16px;
      padding: 14px 20px;
      border: 1px solid var(--color-border);
      border-radius: var(--radius);

      & + .item {
        margin-top: 10px;
      }
    }

    .small {
      margin-top: 4px;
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
  // the prescription being marked right now, so a double click can't record two doses
  readonly givingId = signal<number | null>(null);

  onSaved(message: string) {
    this.formOpen.set(false);
    this.saved.emit(message);
  }

  markGiven(prescription: Prescription) {
    this.givingId.set(prescription.id);
    this.api.markGiven(prescription.id).subscribe({
      next: () => {
        this.givingId.set(null);
        this.saved.emit(`${prescription.drug_name} marked as given`);
      },
      error: (err) => {
        this.givingId.set(null);
        this.snackBar.open(errorMessage(err), 'OK', { duration: 5000 });
      },
    });
  }
}
