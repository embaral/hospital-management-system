import { Component, OnDestroy, OnInit, inject, signal } from '@angular/core';
import { DatePipe } from '@angular/common';
import { RouterLink } from '@angular/router';
import { MatButtonModule } from '@angular/material/button';
import { MatCardModule } from '@angular/material/card';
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
    MatProgressBarModule,
    WardCard,
  ],
  templateUrl: './patient-list.html',
  styleUrl: './patient-list.scss',
})
export class PatientList implements OnInit, OnDestroy {
  readonly store = inject(PatientsStore);
  readonly auth = inject(AuthService);

  readonly showSlowMessage = signal(false);
  private slowTimer?: ReturnType<typeof setTimeout>;

  ngOnInit() {
    this.store.load();
    this.slowTimer = setTimeout(() => this.showSlowMessage.set(true), 2000);
  }

  ngOnDestroy() {
    clearTimeout(this.slowTimer);
  }
}
