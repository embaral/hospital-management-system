import { HttpClient, HttpErrorResponse } from '@angular/common/http';
import { Injectable, effect, inject, signal } from '@angular/core';
import { TimeoutError, finalize, retry, throwError, timeout, timer } from 'rxjs';

import { AuthService } from '../core/auth.service';
import { errorMessage } from '../core/error-message';
import { WardGroup } from '../core/models';

// The patient list endpoint is slow on purpose, so the list is kept here between page visits.
// Coming back to the list shows the last data right away and refreshes it in the background.
@Injectable({ providedIn: 'root' })
export class PatientsStore {
  private http = inject(HttpClient);
  private auth = inject(AuthService);

  readonly wards = signal<WardGroup[] | null>(null);
  readonly loading = signal(false);
  readonly error = signal('');
  readonly updatedAt = signal<Date | null>(null);

  constructor() {
    // don't keep the data after logout
    effect(() => {
      if (!this.auth.isLoggedIn()) {
        this.wards.set(null);
        this.updatedAt.set(null);
      }
    });
  }

  load() {
    if (this.loading()) {
      return; // already loading
    }
    this.loading.set(true);
    this.error.set('');

    this.http
      .get<WardGroup[]>('/api/v1/patients')
      .pipe(
        timeout(10_000),
        retry({
          count: 2,
          delay: (err, attempt) =>
            isTemporary(err) ? timer(attempt * 1000) : throwError(() => err),
        }),
        finalize(() => this.loading.set(false)),
      )
      .subscribe({
        next: (wards) => {
          this.wards.set(wards);
          this.updatedAt.set(new Date());
        },
        error: (err) => {
          this.error.set(
            err instanceof TimeoutError
              ? 'The server is taking too long to answer.'
              : errorMessage(err),
          );
        },
      });
  }

  // after a discharge, update the cached list right away instead of waiting for the slow reload
  removePatient(id: number) {
    this.wards.update(
      (wards) =>
        wards?.map((group) => ({
          ...group,
          patients: group.patients.filter((p) => p.id !== id),
        })) ?? null,
    );
  }
}

// worth retrying: network errors, timeouts and 5xx. 4xx won't fix itself.
function isTemporary(err: unknown): boolean {
  return (
    err instanceof TimeoutError ||
    (err instanceof HttpErrorResponse && (err.status === 0 || err.status >= 500))
  );
}
