import { Component, inject, input, output, signal } from '@angular/core';
import { MatButtonModule } from '@angular/material/button';

import { AuthService } from '../../core/auth.service';
import { Patient } from '../../core/models';
import { Card } from '../../shared/card';
import { DiagnosisForm } from './diagnosis-form';

@Component({
  selector: 'app-diagnosis',
  imports: [MatButtonModule, Card, DiagnosisForm],
  template: `
    @let p = patient();
    <app-card title="Diagnosis">
      @if (auth.can('change_diagnosis')) {
        <button cardActions mat-stroked-button (click)="formOpen.set(!formOpen())">Change</button>
      }

      @if (formOpen()) {
        <app-diagnosis-form
          [patientId]="p.id"
          [current]="p.diagnosis"
          (saved)="onSaved()"
          (cancelled)="formOpen.set(false)"
        />
      }
      <p class="diagnosis">{{ p.diagnosis }}</p>
    </app-card>
  `,
  styles: `
    .diagnosis {
      margin: 0;
      font-size: 20px;
      font-weight: 500;
    }
  `,
})
export class Diagnosis {
  readonly auth = inject(AuthService);

  readonly patient = input.required<Patient>();
  readonly saved = output<string>();

  readonly formOpen = signal(false);

  onSaved() {
    this.formOpen.set(false);
    this.saved.emit('Diagnosis updated');
  }
}
