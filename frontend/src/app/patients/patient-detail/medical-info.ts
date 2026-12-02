import { Component, inject, input, output, signal } from '@angular/core';
import { DatePipe } from '@angular/common';
import { MatButtonModule } from '@angular/material/button';
import { MatCardModule } from '@angular/material/card';

import { AuthService } from '../../core/auth.service';
import { Patient } from '../../core/models';
import { DiagnosisForm } from './diagnosis-form';
import { VitalsForm } from './vitals-form';

@Component({
  selector: 'app-medical-info',
  imports: [DatePipe, MatButtonModule, MatCardModule, DiagnosisForm, VitalsForm],
  templateUrl: './medical-info.html',
  styleUrl: './medical-info.scss',
})
export class MedicalInfo {
  readonly auth = inject(AuthService);

  readonly patient = input.required<Patient>();
  readonly saved = output<string>();

  readonly openForm = signal<'diagnosis' | 'vitals' | null>(null);

  toggleForm(form: 'diagnosis' | 'vitals') {
    this.openForm.set(this.openForm() === form ? null : form);
  }

  onSaved(message: string) {
    this.openForm.set(null);
    this.saved.emit(message);
  }
}
