import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable, interval, startWith, switchMap } from 'rxjs';

import { RequestQuery, RequestSummary } from '../models/request-summary';

@Injectable({ providedIn: 'root' })
export class ClinicInboxApiService {
  private readonly http = inject(HttpClient);

  getRequests(query: RequestQuery): Observable<RequestSummary[]> {
    const params = new HttpParams()
      .set('department', query.department)
      .set('status', query.status);

    return this.http.get<RequestSummary[]>('/requests', { params });
  }

  pollRequests(
    query: RequestQuery,
    pollIntervalMs = 5000,
  ): Observable<RequestSummary[]> {
    return interval(pollIntervalMs).pipe(
      startWith(0),
      switchMap(() => this.getRequests(query)),
    );
  }
}
