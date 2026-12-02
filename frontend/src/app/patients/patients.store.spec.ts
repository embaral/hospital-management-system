import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { provideRouter } from '@angular/router';

import { AuthService } from '../core/auth.service';
import { WardGroup } from '../core/models';
import { PatientsStore } from './patients.store';

const WARDS: WardGroup[] = [{ ward: { id: 1, code: 'ER', name: 'Emergency' }, patients: [] }];

describe('PatientsStore', () => {
  let store: PatientsStore;
  let httpMock: HttpTestingController;

  beforeEach(() => {
    vi.useFakeTimers();
    TestBed.configureTestingModule({
      providers: [provideRouter([]), provideHttpClient(), provideHttpClientTesting()],
    });
    TestBed.inject(AuthService).user.set({
      id: 1,
      username: 'nurse_joy',
      full_name: 'Joy Cohen',
      role: 'nurse',
      permissions: ['view_patients'],
    });
    store = TestBed.inject(PatientsStore);
    httpMock = TestBed.inject(HttpTestingController);
  });

  afterEach(() => {
    httpMock.verify();
    vi.useRealTimers();
  });

  it('retries when the server is temporarily down, then shows the list', () => {
    store.load();
    httpMock
      .expectOne('/api/v1/patients')
      .flush(null, { status: 503, statusText: 'Service Unavailable' });

    // first retry waits 1 second
    vi.advanceTimersByTime(1000);
    httpMock.expectOne('/api/v1/patients').flush(WARDS);

    expect(store.wards()).toEqual(WARDS);
    expect(store.error()).toBe('');
    expect(store.loading()).toBe(false);
  });

  it('keeps showing the last list when a refresh fails', () => {
    store.load();
    httpMock.expectOne('/api/v1/patients').flush(WARDS);

    // 403 won't fix itself, so no retry
    store.load();
    httpMock
      .expectOne('/api/v1/patients')
      .flush({ error: { message: 'Not allowed' } }, { status: 403, statusText: 'Forbidden' });

    expect(store.wards()).toEqual(WARDS);
    expect(store.error()).toBe('Not allowed');
  });
});
