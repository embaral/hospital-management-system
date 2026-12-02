import { Component, computed, input } from '@angular/core';
import { DatePipe } from '@angular/common';

import { Patient } from '../../core/models';
import { Card } from '../../shared/card';

const DAY_MS = 24 * 60 * 60 * 1000;

@Component({
  selector: 'app-admission',
  imports: [DatePipe, Card],
  template: `
    @let p = patient();
    <app-card title="Admission">
      <dl class="details">
        <div>
          <dt>Ward</dt>
          <dd>{{ p.ward.name }}</dd>
        </div>
        <div>
          <dt>Admitted</dt>
          <dd>{{ p.admitted_at | date: 'd MMM yyyy, HH:mm' }}</dd>
        </div>
        <div>
          <dt>Days in hospital</dt>
          <dd>{{ daysInHospital() }}</dd>
        </div>
      </dl>
    </app-card>
  `,
})
export class Admission {
  readonly patient = input.required<Patient>();

  // the admission day counts as day 1
  readonly daysInHospital = computed(
    () => Math.floor((Date.now() - new Date(this.patient().admitted_at).getTime()) / DAY_MS) + 1,
  );
}
