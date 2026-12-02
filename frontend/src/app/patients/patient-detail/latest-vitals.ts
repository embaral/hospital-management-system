import { Component, inject, input, output, signal } from '@angular/core';
import { DatePipe } from '@angular/common';
import { MatButtonModule } from '@angular/material/button';

import { AuthService } from '../../core/auth.service';
import { Patient } from '../../core/models';
import { Card } from '../../shared/card';
import { Icon } from '../../shared/icon';
import { VitalsForm } from './vitals-form';

@Component({
  selector: 'app-latest-vitals',
  imports: [DatePipe, MatButtonModule, Card, Icon, VitalsForm],
  template: `
    @let p = patient();
    <app-card title="Latest vitals">
      @if (p.latest_vitals; as v) {
        <p cardSubtitle class="muted subtitle">
          {{ v.recorded_at | date: 'd MMM, HH:mm' }}
          @if (v.recorded_by) {
            · {{ v.recorded_by.name }}
          }
        </p>
      }
      @if (auth.can('record_vitals')) {
        <button cardActions mat-stroked-button (click)="formOpen.set(!formOpen())">
          <app-icon matButtonIcon name="add" />
          Record vitals
        </button>
      }

      @if (formOpen()) {
        <app-vitals-form [patientId]="p.id" (saved)="onSaved()" (cancelled)="formOpen.set(false)" />
      }

      @if (p.latest_vitals; as v) {
        <div class="tiles">
          <div class="tile">
            <span class="value">{{ v.heart_rate }}</span>
            <span class="unit">bpm</span>
          </div>
          <div class="tile">
            <span class="value">{{ v.bp_systolic }}/{{ v.bp_diastolic }}</span>
            <span class="unit">mmHg</span>
          </div>
          <div class="tile">
            <span class="value">{{ v.temperature_c }}</span>
            <span class="unit">°C</span>
          </div>
        </div>
      } @else {
        <p class="muted">No vitals recorded yet.</p>
      }
    </app-card>
  `,
  styles: `
    .subtitle {
      margin: 4px 0 0;
      font-size: 14px;
    }

    .tiles {
      display: grid;
      grid-template-columns: repeat(3, 1fr);
      gap: 12px;
    }

    .tile {
      display: flex;
      align-items: baseline;
      gap: 6px;
      padding: 16px 20px;
      border: 1px solid var(--color-border);
      border-radius: var(--radius);
    }

    .value {
      font-size: 30px;
      font-weight: 700;
      letter-spacing: -0.02em;
    }

    .unit {
      color: var(--color-muted);
      font-size: 14px;
    }
  `,
})
export class LatestVitals {
  readonly auth = inject(AuthService);

  readonly patient = input.required<Patient>();
  readonly saved = output<string>();

  readonly formOpen = signal(false);

  onSaved() {
    this.formOpen.set(false);
    this.saved.emit('Vitals recorded');
  }
}
