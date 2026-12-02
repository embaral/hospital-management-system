import { TestBed } from '@angular/core/testing';
import { provideHttpClient } from '@angular/common/http';
import {
  ActivatedRouteSnapshot,
  Router,
  RouterStateSnapshot,
  UrlTree,
  provideRouter,
} from '@angular/router';

import { permissionGuard } from './auth.guard';
import { AuthService } from './auth.service';
import { Permission } from './models';

describe('permissionGuard', () => {
  function openAddPatientPageWith(permissions: Permission[]) {
    TestBed.configureTestingModule({ providers: [provideRouter([]), provideHttpClient()] });
    TestBed.inject(AuthService).user.set({
      id: 1,
      username: 'user',
      full_name: 'Test User',
      role: 'nurse',
      permissions,
    });

    const guard = permissionGuard('manage_patients');
    return TestBed.runInInjectionContext(() =>
      guard({} as ActivatedRouteSnapshot, {} as RouterStateSnapshot),
    );
  }

  it('lets a user with the permission in', () => {
    expect(openAddPatientPageWith(['view_patients', 'manage_patients'])).toBe(true);
  });

  it('sends a user without the permission back to the patient list', () => {
    const result = openAddPatientPageWith(['view_patients', 'record_vitals']);

    expect(TestBed.inject(Router).serializeUrl(result as UrlTree)).toBe('/');
  });
});
