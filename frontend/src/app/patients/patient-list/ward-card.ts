import { Component, inject, input } from '@angular/core';
import { DatePipe } from '@angular/common';
import { Router } from '@angular/router';
import { MatCardModule } from '@angular/material/card';

import { WardGroup } from '../../core/models';

@Component({
  selector: 'app-ward-card',
  imports: [DatePipe, MatCardModule],
  template: `
    @let group = ward();
    <mat-card class="card">
      <h2>
        {{ group.ward.name }}
        <span class="muted">({{ group.patients.length }})</span>
      </h2>

      @if (group.patients.length) {
        <table class="table">
          <thead>
            <tr>
              <th class="name">Name</th>
              <th class="id">ID</th>
              <th class="age">Age</th>
              <th>Diagnosis</th>
              <th class="vitals">Last vitals</th>
            </tr>
          </thead>
          <tbody>
            @for (patient of group.patients; track patient.id) {
              <tr tabindex="0" (click)="open(patient.id)" (keydown.enter)="open(patient.id)">
                <td>{{ patient.first_name }} {{ patient.last_name }}</td>
                <td>{{ patient.national_id }}</td>
                <td>{{ patient.age }}</td>
                <td>{{ patient.diagnosis }}</td>
                <td>{{ (patient.last_vitals_at | date: 'd MMM, HH:mm') ?? '-' }}</td>
              </tr>
            }
          </tbody>
        </table>
      } @else {
        <p class="muted">No patients in this ward.</p>
      }
    </mat-card>
  `,
  styles: `
    table {
      table-layout: fixed; // same column widths in every ward
    }

    .name {
      width: 24%;
    }

    .id {
      width: 16%;
    }

    .age {
      width: 8%;
    }

    .vitals {
      width: 18%;
    }

    tbody tr {
      cursor: pointer;

      &:hover,
      &:focus {
        background: var(--color-hover);
        outline: none;
      }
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
