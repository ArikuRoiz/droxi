import { AsyncPipe, DatePipe, NgFor, NgIf } from '@angular/common';
import { Component, inject } from '@angular/core';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { Observable, distinctUntilChanged, startWith, switchMap } from 'rxjs';

import { Department, RequestSummary } from '../models/request-summary';
import { ClinicInboxApiService } from '../services/clinic-inbox-api.service';

@Component({
  selector: 'app-dashboard',
  standalone: true,
  imports: [AsyncPipe, DatePipe, NgFor, NgIf, ReactiveFormsModule],
  templateUrl: './dashboard.component.html',
  styleUrl: './dashboard.component.css',
})
export class DashboardComponent {
  private readonly clinicInboxApi = inject(ClinicInboxApiService);

  readonly departments: Department[] = ['Primary', 'Dermatology', 'Radiology'];
  readonly selectedDepartment = new FormControl<Department>('Primary', {
    nonNullable: true,
  });

  readonly requests$: Observable<RequestSummary[]> =
    this.selectedDepartment.valueChanges.pipe(
      startWith(this.selectedDepartment.value),
      distinctUntilChanged(),
      switchMap((department) =>
        this.clinicInboxApi.pollRequests({
          department,
          status: 'Open',
        }),
      ),
    );
}
