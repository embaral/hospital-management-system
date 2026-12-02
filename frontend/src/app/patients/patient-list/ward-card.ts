import { Component, inject, input } from '@angular/core';
import { DatePipe } from '@angular/common';
import { Router } from '@angular/router';

import { WardGroup } from '../../core/models';
import { Card } from '../../shared/card';

@Component({
  selector: 'app-ward-card',
  imports: [DatePipe, Card],
  template: `
    @let group = ward();
    <app-card [title]="group.ward.name" [badge]="group.patients.length" flush>
      @if (group.patients.length) {
        <table>
          <thead>
            <tr>
              <th class="name">Name</th>
              <th class="id">ID</th>
              <th class="age">Age · Sex</th>
              <th>Diagnosis</th>
              <th class="vitals">Last vitals</th>
            </tr>
          </thead>
          <tbody>
            @for (patient of group.patients; track patient.id) {
              <tr tabindex="0" (click)="open(patient.id)" (keydown.enter)="open(patient.id)">
                <td class="name">{{ patient.first_name }} {{ patient.last_name }}</td>
                <td class="id">{{ patient.national_id }}</td>
                <td>{{ patient.age }} · {{ patient.sex }}</td>
                <td>{{ patient.diagnosis }}</td>
                <td>{{ (patient.last_vitals_at | date: 'd MMM, HH:mm') ?? '-' }}</td>
              </tr>
            }
          </tbody>
        </table>
      } @else {
        <p class="muted empty">No patients in this ward.</p>
      }
    </app-card>
  `,
  styles: `
    table {
      width: 100%;
      table-layout: fixed; // same column widths in every ward
      border-collapse: collapse;

      th,
      td {
        box-sizing: border-box; // column widths include the padding
        text-align: left;
        padding: 16px var(--card-padding);
        border-top: 1px solid var(--color-border);
      }

      th {
        padding-top: 12px;
        padding-bottom: 12px;
        background: var(--color-subtle-bg);
        color: var(--color-muted);
        font-size: 12px;
        font-weight: 600;
        letter-spacing: 0.05em;
        text-transform: uppercase;
      }
    }

    th.name {
      width: 24%;
    }

    th.id {
      width: 16%;
    }

    th.age {
      width: 10%;
    }

    th.vitals {
      width: 18%;
    }

    td.name {
      font-weight: 600;
    }

    td.id {
      font-family: var(--font-mono);
      font-size: 14px;
    }

    tbody tr {
      cursor: pointer;

      &:hover,
      &:focus-visible {
        background: var(--color-hover);
        outline: none;
      }
    }

    .empty {
      margin: 0;
      padding: 16px var(--card-padding) var(--card-padding);
    }
  `,
})
export class WardCard {
  private router = inject(Router);

  readonly ward = input.required<WardGroup>();

  open(patientId: number) {
    this.router.navigate(['/patients', patientId]);
  }
}
