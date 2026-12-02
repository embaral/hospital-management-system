import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { provideRouter } from '@angular/router';

import { AuthService } from '../../core/auth.service';
import { Permission, Prescription, Role } from '../../core/models';
import { clickText } from '../../../testing/dom';
import { Prescriptions } from './prescriptions';

const ASPIRIN: Prescription = {
  id: 1,
  drug_name: 'Aspirin',
  dose: '100 mg',
  route: 'PO',
  frequency: 'once daily',
  prescribed_by: null,
  prescribed_at: '2026-12-01T08:00:00Z',
  last_given_at: null,
};

describe('Prescriptions', () => {
  async function render(role: Role, permissions: Permission[]) {
    TestBed.configureTestingModule({
      providers: [provideRouter([]), provideHttpClient(), provideHttpClientTesting()],
    });
    TestBed.inject(AuthService).user.set({
      id: 1,
      username: role,
      full_name: role,
      role,
      permissions,
    });

    const fixture = TestBed.createComponent(Prescriptions);
    fixture.componentRef.setInput('patientId', 1);
    fixture.componentRef.setInput('prescriptions', [ASPIRIN]);
    await fixture.whenStable();
    return fixture;
  }

  async function buttonsFor(role: Role, permissions: Permission[]) {
    const fixture = await render(role, permissions);
    const buttons: HTMLButtonElement[] = Array.from(
      fixture.nativeElement.querySelectorAll('button'),
    );
    return buttons.map((button) => button.textContent?.trim());
  }

  it('lets a doctor prescribe and mark as given', async () => {
    const buttons = await buttonsFor('doctor', ['prescribe', 'administer_medication']);

    expect(buttons).toEqual(['Prescribe', 'Mark as given']);
  });

  it('lets a nurse mark as given but not prescribe', async () => {
    const buttons = await buttonsFor('nurse', ['administer_medication']);

    expect(buttons).toEqual(['Mark as given']);
  });

  it('records a dose only once when Mark as given is clicked twice', async () => {
    const fixture = await render('nurse', ['administer_medication']);
    const httpMock = TestBed.inject(HttpTestingController);

    clickText('Mark as given');
    await fixture.whenStable(); // the button is disabled while saving
    clickText('Mark as given');

    httpMock
      .expectOne({ method: 'POST', url: '/api/v1/prescriptions/1/administrations' })
      .flush({});
    httpMock.verify();
  });
});
