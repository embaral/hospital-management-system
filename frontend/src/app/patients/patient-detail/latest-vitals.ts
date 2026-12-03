import { Component, computed, inject, input, output, signal } from '@angular/core';
import { DatePipe } from '@angular/common';
import { MatButtonModule } from '@angular/material/button';

import { AuthService } from '../../core/auth.service';
import { Patient } from '../../core/models';
import { Card } from '../../shared/card';
import { Icon } from '../../shared/icon';
import {
  NORMAL_RANGES,
  NormalRange,
  STATUS_LABELS,
  VitalStatus,
  vitalStatus,
} from './vital-ranges';
import { VitalsForm } from './vitals-form';

interface Tile {
  label: string;
  value: string;
  unit: string;
  status: VitalStatus | null; // null for children: the ranges are for adults
  range: string;
}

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

      @if (tiles().length) {
        <div class="tiles">
          @for (tile of tiles(); track tile.label) {
            <div class="tile" [class]="tile.status">
              <div class="label">{{ tile.label }}</div>
              <div>
                <span class="value">{{ tile.value }}</span>
                <span class="unit">{{ tile.unit }}</span>
              </div>
              @if (tile.status) {
                <div class="status">{{ statusLabels[tile.status] }}</div>
                <div class="range">{{ tile.range }}</div>
              }
            </div>
          }
        </div>
        @if (isAdult()) {
          <div class="legend">
            <span class="in-range">In range</span>
            <span class="near-high">Near the limit</span>
            <span class="high">Out of range</span>
          </div>
        } @else {
          <p class="child-note">
            Normal ranges are for adults, so no status is shown for patients under 18.
          </p>
        }
      } @else {
        <p class="muted">No vitals recorded yet.</p>
      }
    </app-card>
  `,
  styles: `
    .subtitle {
      margin: 4px 0 0;
    }

    .tiles {
      display: grid;
      grid-template-columns: repeat(3, 1fr);
      gap: 12px;
    }

    .tile {
      padding: 16px 18px;
      border: 1px solid var(--color-border);
      border-radius: var(--radius);
    }

    .label {
      font-weight: 600;
    }

    .value {
      font-size: 30px;
      font-weight: 700;
      letter-spacing: -0.02em;
    }

    .unit {
      margin-left: 4px;
      color: var(--color-muted);
    }

    .status {
      margin-top: 4px;
      font-size: 12px;
      font-weight: 600;
    }

    .range {
      margin-top: 2px;
      color: var(--color-muted);
      font-size: 12px;
    }

    .child-note {
      margin: 14px 0 0;
      color: var(--color-muted);
      font-size: 12px;
    }

    .legend {
      display: flex;
      gap: 20px;
      margin-top: 14px;
      color: var(--color-muted);
      font-size: 12px;

      span::before {
        content: '';
        display: inline-block;
        width: 10px;
        height: 10px;
        margin-right: 6px;
        border-radius: 3px;
        background: var(--dot);
      }
    }

    // colors by status, for the tiles and the legend dots
    .in-range {
      --dot: var(--color-ok-border);
    }

    .near-low,
    .near-high {
      --dot: var(--color-warn-border);
    }

    .low,
    .high {
      --dot: var(--color-alert-border);
    }

    .tile.in-range {
      border-color: var(--color-ok-border);
      background: var(--color-ok-soft);

      .status {
        color: var(--color-ok);
      }
    }

    .tile.near-low,
    .tile.near-high {
      border-color: var(--color-warn-border);
      background: var(--color-warn-soft);

      .status {
        color: var(--color-warn);
      }
    }

    .tile.low,
    .tile.high {
      border-color: var(--color-alert-border);
      background: var(--color-alert-soft);

      .status {
        color: var(--color-alert);
      }
    }
  `,
})
export class LatestVitals {
  readonly auth = inject(AuthService);

  readonly patient = input.required<Patient>();
  readonly saved = output<string>();

  readonly formOpen = signal(false);
  readonly statusLabels = STATUS_LABELS;
  readonly isAdult = computed(() => this.patient().age >= 18);

  readonly tiles = computed<Tile[]>(() => {
    const v = this.patient().latest_vitals;
    if (!v) {
      return [];
    }
    return [
      this.tile(
        'Heart rate',
        `${v.heart_rate}`,
        'bpm',
        v.heart_rate,
        NORMAL_RANGES.heart_rate,
        'Normal',
      ),
      this.tile(
        'Blood pressure',
        `${v.bp_systolic}/${v.bp_diastolic}`,
        'mmHg',
        v.bp_systolic,
        NORMAL_RANGES.bp_systolic,
        'Systolic',
      ),
      this.tile(
        'Temperature',
        v.temperature_c,
        '°C',
        Number(v.temperature_c),
        NORMAL_RANGES.temperature_c,
        'Normal',
      ),
    ];
  });

  // value is what's shown, checked is the number compared with the normal range
  private tile(
    label: string,
    value: string,
    unit: string,
    checked: number,
    range: NormalRange,
    rangeLabel: string,
  ): Tile {
    return {
      label,
      value,
      unit,
      status: this.isAdult() ? vitalStatus(checked, range) : null,
      range: `${rangeLabel} ${range.min}–${range.max}`,
    };
  }

  onSaved() {
    this.formOpen.set(false);
    this.saved.emit('Vitals recorded');
  }
}
