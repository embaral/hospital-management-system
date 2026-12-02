import { Routes } from '@angular/router';

import { authGuard, permissionGuard } from './core/auth.guard';
import { Login } from './login/login';

export const routes: Routes = [
  { path: 'login', component: Login },
  {
    path: '',
    canActivate: [authGuard],
    children: [
      {
        path: '',
        loadComponent: () =>
          import('./patients/patient-list/patient-list').then((m) => m.PatientList),
      },
      {
        path: 'patients/new',
        canActivate: [permissionGuard('manage_patients')],
        loadComponent: () =>
          import('./patients/patient-form/patient-form').then((m) => m.PatientForm),
      },
      {
        path: 'patients/:id/edit',
        canActivate: [permissionGuard('manage_patients')],
        loadComponent: () =>
          import('./patients/patient-form/patient-form').then((m) => m.PatientForm),
      },
      {
        path: 'patients/:id',
        loadComponent: () =>
          import('./patients/patient-detail/patient-detail').then((m) => m.PatientDetail),
      },
    ],
  },
  { path: '**', redirectTo: '' },
];
