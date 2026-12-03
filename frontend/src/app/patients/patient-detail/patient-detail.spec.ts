import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { ActivatedRoute, Router, convertToParamMap, provideRouter } from '@angular/router';
import { MATERIAL_ANIMATIONS } from '@angular/material/core';

import { AuthService } from '../../core/auth.service';
import { Patient } from '../../core/models';
import { clickText } from '../../../testing/dom';
import { PatientDetail } from './patient-detail';

const YOSSI: Patient = {
  id: 7,
  national_id: '113427546',
  first_name: 'Yossi',
  last_name: 'Levi',
  sex: 'M',
  birth_date: '1972-12-09',
  age: 53,
  health_plan: 'clalit',
  ward: { id: 1, code: 'ER', name: 'Emergency' },
  admitted_at: '2026-11-28T09:00:00Z',
  diagnosis: 'Chest pain',
  latest_vitals: null,
  prescriptions: [],
};

describe('PatientDetail', () => {
  it('discharges a patient only after the user confirms', async () => {
    TestBed.configureTestingModule({
      providers: [
        provideRouter([]),
        provideHttpClient(),
        provideHttpClientTesting(),
        // the dialog answers right away instead of waiting for its closing animation
        { provide: MATERIAL_ANIMATIONS, useValue: { animationsDisabled: true } },
        {
          provide: ActivatedRoute,
          useValue: { snapshot: { paramMap: convertToParamMap({ id: 7 }) } },
        },
      ],
    });
    TestBed.inject(AuthService).user.set({
      id: 3,
      username: 'pam_beesly',
      full_name: 'Pam Beesly',
      role: 'secretary',
      permissions: ['view_patients', 'manage_patients'],
    });
    const navigate = vi.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);
    const httpMock = TestBed.inject(HttpTestingController);

    const fixture = TestBed.createComponent(PatientDetail);
    fixture.detectChanges(); // runs ngOnInit, which loads the patient
    httpMock.expectOne('/api/v1/patients/7').flush(YOSSI);
    httpMock.expectOne('/api/v1/patients/7/timeline').flush([]);
    await fixture.whenStable();

    // Cancel: nothing is sent
    clickText('Discharge');
    await fixture.whenStable();
    clickText('Cancel');
    await fixture.whenStable();
    httpMock.expectNone({ method: 'DELETE' });

    // Confirm: the patient is discharged and we go back to the list
    clickText('Discharge');
    await fixture.whenStable();
    clickText('Discharge patient');
    await fixture.whenStable();
    httpMock.expectOne({ method: 'DELETE', url: '/api/v1/patients/7' }).flush(null);

    expect(navigate).toHaveBeenCalledWith(['/']);
  });
});
