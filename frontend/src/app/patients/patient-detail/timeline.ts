import { Component, computed, inject, input, output, signal } from '@angular/core';
import { DatePipe } from '@angular/common';
import { MatButtonModule } from '@angular/material/button';

import { AuthService } from '../../core/auth.service';
import { EventType, TimelineEvent } from '../../core/models';
import { Card } from '../../shared/card';
import { Icon } from '../../shared/icon';
import { IconName } from '../../shared/icons';
import { VisitForm } from './visit-form';

const EVENT_ICONS: Record<EventType, IconName> = {
  vitals_recorded: 'monitor-heart',
  medication_prescribed: 'medication',
  medication_given: 'pill',
  diagnosis_changed: 'edit-note',
  visit: 'stethoscope',
  ward_changed: 'swap-horiz',
};

const FILTERS: { label: string; types: EventType[] | null }[] = [
  { label: 'All', types: null },
  { label: 'Vitals', types: ['vitals_recorded'] },
  { label: 'Medications', types: ['medication_prescribed', 'medication_given'] },
  { label: 'Visits', types: ['visit'] },
];

@Component({
  selector: 'app-timeline',
  imports: [DatePipe, MatButtonModule, Card, Icon, VisitForm],
  template: `
    <app-card title="Timeline">
      @if (auth.can('record_visit')) {
        <button cardActions mat-stroked-button (click)="formOpen.set(!formOpen())">
          <app-icon matButtonIcon name="add" />
          Record visit
        </button>
      }

      @if (formOpen()) {
        <app-visit-form
          [patientId]="patientId()"
          (saved)="onSaved('Visit recorded')"
          (cancelled)="formOpen.set(false)"
        />
      }

      <div class="filters">
        @for (option of filters; track option.label) {
          <button
            type="button"
            [class.selected]="option === filter()"
            [attr.aria-pressed]="option === filter()"
            (click)="filter.set(option)"
          >
            {{ option.label }}
          </button>
        }
      </div>

      <ul>
        @for (event of visibleEvents(); track event.id) {
          <li>
            <span class="time">{{ event.occurred_at | date: 'd MMM, HH:mm' }}</span>
            <span class="icon" [class]="event.event_type">
              <app-icon [name]="icons[event.event_type]" />
            </span>
            <div>
              <div>{{ event.summary }}</div>
              @if (event.actor) {
                <div class="muted actor">{{ event.actor.name }}</div>
              }
            </div>
          </li>
        } @empty {
          <li class="muted">No events yet.</li>
        }
      </ul>
    </app-card>
  `,
  styles: `
    .filters {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      margin-bottom: 16px;

      button {
        padding: 6px 14px;
        border: 1px solid var(--color-border-strong);
        border-radius: 999px;
        background: var(--color-surface);
        color: var(--color-text);
        font: inherit;
        font-size: 14px;
        cursor: pointer;

        &:hover {
          background: var(--color-subtle-bg);
        }

        &.selected {
          border-color: var(--color-accent);
          background: var(--color-accent-soft);
          color: var(--color-accent);
          font-weight: 600;
        }
      }
    }

    ul {
      list-style: none;
      margin: 0;
      padding: 0;
    }

    li {
      display: flex;
      align-items: flex-start;
      gap: 16px;
      padding: 14px 0;
      border-bottom: 1px solid var(--color-border);

      &:first-child {
        padding-top: 0;
      }

      &:last-child {
        padding-bottom: 0;
        border-bottom: none;
      }
    }

    .time {
      flex: 0 0 100px;
      padding-top: 6px;
      color: var(--color-muted);
      font-size: 14px;
    }

    .icon {
      display: flex;
      align-items: center;
      justify-content: center;
      flex: 0 0 34px;
      height: 34px;
      border-radius: var(--radius-sm);
      background: var(--color-subtle-bg);
      color: var(--color-muted);
      font-size: 18px;

      &.vitals_recorded {
        background: var(--color-accent-soft);
        color: var(--color-accent);
      }

      &.medication_prescribed,
      &.medication_given {
        background: var(--color-medication-soft);
        color: var(--color-medication);
      }

      &.visit {
        background: var(--color-visit-soft);
        color: var(--color-visit);
      }

      &.diagnosis_changed {
        background: var(--color-diagnosis-soft);
        color: var(--color-diagnosis);
      }
    }

    .actor {
      margin-top: 2px;
      font-size: 14px;
    }
  `,
})
export class Timeline {
  readonly auth = inject(AuthService);

  readonly patientId = input.required<number>();
  readonly events = input.required<TimelineEvent[]>();
  readonly saved = output<string>();

  readonly icons = EVENT_ICONS;
  readonly filters = FILTERS;
  readonly filter = signal(FILTERS[0]);
  readonly formOpen = signal(false);

  readonly visibleEvents = computed(() => {
    const types = this.filter().types;
    return types
      ? this.events().filter((event) => types.includes(event.event_type))
      : this.events();
  });

  onSaved(message: string) {
    this.formOpen.set(false);
    this.saved.emit(message);
  }
}
