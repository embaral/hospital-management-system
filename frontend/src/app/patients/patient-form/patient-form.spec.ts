import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { ActivatedRoute, Router, convertToParamMap, provideRouter } from '@angular/router';

import { Patient, Ward } from '../../core/models';
import { clickText, typeInto } from '../../../testing/dom';
import { PatientForm } from './patient-form';

const WARDS: Ward[] = [
  { id: 1, code: 'ER', name: 'Emergency' },
  { id: 2, code: 'ICU', name: 'Intensive Care' },
];

const YOSSI: Patient = {
  id: 7,
  national_id: '113427546',
  first_name: 'Yossi',
  last_name: 'Levi',
  sex: 'M',
  birth_date: '1972-12-09',
  age: 53,
  health_plan: 'clalit',
  ward: WARDS[0],
  admitted_at: '2026-11-28T09:00:00Z',
  diagnosis: 'Chest pain',
  latest_vitals: null,
  prescriptions: [],
};

describe('PatientForm', () => {
  // /patients/new when id is null, /patients/:id/edit otherwise
  async function openForm(id: number | null) {
    TestBed.configureTestingModule({
      providers: [
        provideRouter([]),
        provideHttpClient(),
        provideHttpClientTesting(),
        {
          provide: ActivatedRoute,
          useValue: { snapshot: { paramMap: convertToParamMap(id ? { id } : {}) } },
        },
      ],
    });
    const navigate = vi.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);
    const httpMock = TestBed.inject(HttpTestingController);
    const fixture = TestBed.createComponent(PatientForm);
    fixture.detectChanges(); // runs ngOnInit, which loads the wards (and the patient)

    httpMock.expectOne('/api/v1/wards').flush(WARDS);
    if (id) {
      httpMock.expectOne(`/api/v1/patients/${id}`).flush(YOSSI);
    }
    await fixture.whenStable();
    return { fixture, httpMock, navigate };
  }

  it('creates a patient and opens their page', async () => {
    const { fixture, httpMock, navigate } = await openForm(null);

    typeInto(fixture, '#first_name', 'Dana');
    typeInto(fixture, '#last_name', 'Cohen');
    typeInto(fixture, '#national_id', '123456789');
    typeInto(fixture, '#birth_date', '1990-04-01');
    clickText('Female');
    clickText('Maccabi');
    clickText('Emergency');
    typeInto(fixture, '#diagnosis', 'Asthma attack');
    await fixture.whenStable(); // the button gets enabled
    clickText('Add patient');

    const request = httpMock.expectOne({ method: 'POST', url: '/api/v1/patients' });
    expect(request.request.body).toEqual({
      first_name: 'Dana',
      last_name: 'Cohen',
      national_id: '123456789',
      sex: 'F',
      birth_date: '1990-04-01',
      health_plan: 'maccabi',
      ward_id: 1,
      diagnosis: 'Asthma attack',
    });
    request.flush({ ...YOSSI, id: 8 });

    expect(navigate).toHaveBeenCalledWith(['/patients', 8]);
  });

  it("updates a patient's details without touching the diagnosis", async () => {
    const { fixture, httpMock, navigate } = await openForm(7);

    // the form starts with the saved details
    expect(fixture.nativeElement.querySelector('#first_name').value).toBe('Yossi');

    typeInto(fixture, '#first_name', 'Yosef');
    clickText('Intensive Care');
    await fixture.whenStable();
    clickText('Save changes');

    const request = httpMock.expectOne({ method: 'PATCH', url: '/api/v1/patients/7' });
    expect(request.request.body).toEqual({
      first_name: 'Yosef',
      last_name: 'Levi',
      national_id: '113427546',
      sex: 'M',
      birth_date: '1972-12-09',
      health_plan: 'clalit',
      ward_id: 2,
    });
    request.flush({ ...YOSSI, first_name: 'Yosef' });

    expect(navigate).toHaveBeenCalledWith(['/patients', 7]);
  });
});
