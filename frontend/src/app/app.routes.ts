import { Routes } from '@angular/router';

import { authGuard } from './core/auth.guard';
import { Login } from './login/login';
import { PatientList } from './patients/patient-list/patient-list';

export const routes: Routes = [
  { path: 'login', component: Login },
  {
    path: '',
    canActivate: [authGuard],
    children: [{ path: '', component: PatientList }],
  },
  { path: '**', redirectTo: '' },
];
