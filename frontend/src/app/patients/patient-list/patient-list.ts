import { Component, OnDestroy, OnInit, computed, inject, signal } from '@angular/core';
import { DatePipe } from '@angular/common';
import { RouterLink } from '@angular/router';
import { MatButtonModule } from '@angular/material/button';
import { MatCardModule } from '@angular/material/card';
import { MatFormFieldModule } from '@angular/material/form-field';
import { MatInputModule } from '@angular/material/input';
import { MatProgressBarModule } from '@angular/material/progress-bar';

import { AuthService } from '../../core/auth.service';
import { PatientsStore } from '../patients.store';
import { WardCard } from './ward-card';

@Component({
  selector: 'app-patient-list',
  imports: [
    DatePipe,
    RouterLink,
    MatButtonModule,
    MatCardModule,
    MatFormFieldModule,
    MatInputModule,
    MatProgressBarModule,
    WardCard,
  ],
  templateUrl: './patient-list.html',
  styleUrl: './patient-list.scss',
})
export class PatientList implements OnInit, OnDestroy {
  readonly store = inject(PatientsStore);
  readonly auth = inject(AuthService);

  readonly search = signal('');
  readonly showSlowMessage = signal(false);
  private slowTimer?: ReturnType<typeof setTimeout>;

  readonly visibleWards = computed(() => {
    const wards = this.store.wards();
    const query = this.search().trim().toLowerCase();
    if (!wards || !query) {
      return wards;
    }
    return wards
      .map((group) => ({
        ...group,
        patients: group.patients.filter((p) =>
          `${p.first_name} ${p.last_name} ${p.national_id}`.toLowerCase().includes(query),
        ),
      }))
      .filter((group) => group.patients.length > 0);
  });

  ngOnInit() {
    this.store.load();
    this.slowTimer = setTimeout(() => this.showSlowMessage.set(true), 2000);
  }

  ngOnDestroy() {
    clearTimeout(this.slowTimer);
  }
}
