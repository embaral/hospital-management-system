import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';

import { clickText, typeInto } from '../../../testing/dom';
import { DiagnosisForm } from './diagnosis-form';

describe('DiagnosisForm', () => {
  it('changes the diagnosis', async () => {
    TestBed.configureTestingModule({
      providers: [provideHttpClient(), provideHttpClientTesting()],
    });
    const httpMock = TestBed.inject(HttpTestingController);
    const fixture = TestBed.createComponent(DiagnosisForm);
    fixture.componentRef.setInput('patientId', 7);
    fixture.componentRef.setInput('current', 'Chest pain');
    const saved = vi.fn();
    fixture.componentInstance.saved.subscribe(saved);
    await fixture.whenStable();

    typeInto(fixture, 'input', 'Unstable angina');
    await fixture.whenStable();
    clickText('Save');

    const request = httpMock.expectOne({ method: 'PUT', url: '/api/v1/patients/7/diagnosis' });
    expect(request.request.body).toEqual({ diagnosis: 'Unstable angina' });
    request.flush({});

    expect(saved).toHaveBeenCalled();
  });
});
