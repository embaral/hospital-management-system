import { Component, inject, input, output, signal } from '@angular/core';
import { DatePipe } from '@angular/common';
import { MatButtonModule } from '@angular/material/button';
import { MatCardModule } from '@angular/material/card';

import { AuthService } from '../../core/auth.service';
import { TimelineEvent } from '../../core/models';
import { VisitForm } from './visit-form';

@Component({
  selector: 'app-timeline',
  imports: [DatePipe, MatButtonModule, MatCardModule, VisitForm],
  template: `
    <mat-card class="card">
      <div class="card-header">
        <h2>Timeline</h2>
        @if (auth.can('record_visit')) {
          <button mat-stroked-button (click)="formOpen.set(!formOpen())">Record visit</button>
        }
      </div>
      @if (formOpen()) {
        <app-visit-form
          [patientId]="patientId()"
          (saved)="onSaved('Visit recorded')"
          (cancelled)="formOpen.set(false)"
        />
      }

      <ul>
        @for (event of events(); track event.id) {
          <li>
            <span class="time">{{ event.occurred_at | date: 'd MMM, HH:mm' }}</span>
            <span>
              {{ event.summary }}
              @if (event.actor) {
                <span class="muted"> · {{ event.actor.name }}</span>
              }
            </span>
          </li>
        } @empty {
          <li class="muted">No events yet.</li>
        }
      </ul>
    </mat-card>
  `,
  styles: `
    ul {
      list-style: none;
      margin: 0;
      padding: 0;
    }

    li {
      display: flex;
      gap: 16px;
      padding: 8px 0;
      border-bottom: 1px solid var(--color-border);
    }

    .time {
      flex: 0 0 110px;
      color: var(--color-muted);
    }
  `,
})
export class Timeline {
  readonly auth = inject(AuthService);

  readonly patientId = input.required<number>();
  readonly events = input.required<TimelineEvent[]>();
  readonly saved = output<string>();

  readonly formOpen = signal(false);

  onSaved(message: string) {
    this.formOpen.set(false);
    this.saved.emit(message);
  }
}
