import { Component, input } from '@angular/core';
import { DatePipe, TitleCasePipe } from '@angular/common';
import { MatCardModule } from '@angular/material/card';

import { Patient } from '../../core/models';

const SEX_LABELS = { M: 'Male', F: 'Female', O: 'Other' };

@Component({
  selector: 'app-personal-info',
  imports: [DatePipe, TitleCasePipe, MatCardModule],
  template: `
    @let p = patient();
    <mat-card class="card">
      <h2>Personal info</h2>
      <dl>
        <dt>ID</dt>
        <dd>{{ p.national_id }}</dd>
        <dt>Sex</dt>
        <dd>{{ sexLabels[p.sex] }}</dd>
        <dt>Age</dt>
        <dd>{{ p.age }}</dd>
        <dt>Birth date</dt>
        <dd>{{ p.birth_date | date: 'd MMM yyyy' }}</dd>
        <dt>Health plan</dt>
        <dd>{{ p.health_plan | titlecase }}</dd>
      </dl>
    </mat-card>
  `,
  styles: `
    dl {
      display: grid;
      grid-template-columns: 110px 1fr;
      gap: 8px;
      margin: 0;
    }

    dt {
      color: var(--color-muted);
    }

    dd {
      margin: 0;
    }
  `,
})
export class PersonalInfo {
  readonly patient = input.required<Patient>();
  readonly sexLabels = SEX_LABELS;
}
