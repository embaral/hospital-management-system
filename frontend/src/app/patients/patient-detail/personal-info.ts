import { Component, input } from '@angular/core';
import { DatePipe, TitleCasePipe } from '@angular/common';

import { Patient } from '../../core/models';
import { Card } from '../../shared/card';

const SEX_LABELS = { M: 'Male', F: 'Female', O: 'Other' };

@Component({
  selector: 'app-personal-info',
  imports: [DatePipe, TitleCasePipe, Card],
  template: `
    @let p = patient();
    <app-card title="Personal info">
      <dl class="details">
        <div>
          <dt>ID</dt>
          <dd>{{ p.national_id }}</dd>
        </div>
        <div>
          <dt>Sex</dt>
          <dd>{{ sexLabels[p.sex] }}</dd>
        </div>
        <div>
          <dt>Age</dt>
          <dd>{{ p.age }}</dd>
        </div>
        <div>
          <dt>Birth date</dt>
          <dd>{{ p.birth_date | date: 'd MMM yyyy' }}</dd>
        </div>
        <div>
          <dt>Health plan</dt>
          <dd>{{ p.health_plan | titlecase }}</dd>
        </div>
      </dl>
    </app-card>
  `,
})
export class PersonalInfo {
  readonly patient = input.required<Patient>();
  readonly sexLabels = SEX_LABELS;
}
