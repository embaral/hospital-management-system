import { Routes } from '@angular/router';

import { authGuard } from './core/auth.guard';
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
        path: 'patients/:id',
        loadComponent: () =>
          import('./patients/patient-detail/patient-detail').then((m) => m.PatientDetail),
      },
    ],
  },
  { path: '**', redirectTo: '' },
];
