import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';

import { Patient } from '../../core/models';
import { LatestVitals } from './latest-vitals';

const PATIENT: Patient = {
  id: 7,
  national_id: '113427546',
  first_name: 'Noa',
  last_name: 'Levi',
  sex: 'F',
  birth_date: '1980-03-02',
  age: 46,
  health_plan: 'clalit',
  ward: { id: 1, code: 'ER', name: 'Emergency' },
  admitted_at: '2026-11-28T09:00:00Z',
  diagnosis: 'Observation',
  latest_vitals: {
    id: 1,
    heart_rate: 130,
    bp_systolic: 110,
    bp_diastolic: 70,
    temperature_c: '36.8',
    recorded_at: '2026-12-03T09:00:00Z',
    recorded_by: null,
  },
  prescriptions: [],
};

function render(patient: Patient): HTMLElement {
  TestBed.configureTestingModule({ providers: [provideHttpClient()] });
  const fixture = TestBed.createComponent(LatestVitals);
  fixture.componentRef.setInput('patient', patient);
  fixture.detectChanges();
  return fixture.nativeElement;
}

describe('LatestVitals', () => {
  it('shows a status for adults', () => {
    const page = render(PATIENT);

    expect(page.textContent).toContain('Above normal');
    expect(page.textContent).not.toContain('Normal ranges are for adults');
  });

  it('explains why there is no status for a patient under 18', () => {
    const page = render({ ...PATIENT, age: 16 });

    expect(page.textContent).not.toContain('Above normal');
    expect(page.textContent).toContain(
      'Normal ranges are for adults, so no status is shown for patients under 18.',
    );
  });
});
