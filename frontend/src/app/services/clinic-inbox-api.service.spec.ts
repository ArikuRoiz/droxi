import { provideHttpClient } from '@angular/common/http';
import { TestBed } from '@angular/core/testing';
import { firstValueFrom } from 'rxjs';

import { ClinicInboxApiService } from './clinic-inbox-api.service';

describe('ClinicInboxApiService', () => {
  let service: ClinicInboxApiService;

  beforeEach(() => {
    TestBed.configureTestingModule({
      providers: [provideHttpClient()],
    });

    service = TestBed.inject(ClinicInboxApiService);
  });

  it('returns open requests for the selected department newest first', async () => {
    const requests = await firstValueFrom(
      service.getRequests({ department: 'Primary', status: 'Open' }),
    );

    expect(requests.map((request) => request.id)).toEqual([
      'req-1001',
      'req-1002',
    ]);
    expect(
      requests.every(
        (request) =>
          request.department === 'Primary' && request.status === 'Open',
      ),
    ).toBeTrue();
  });

  it('emits immediately when polling mocked requests', async () => {
    const requests = await firstValueFrom(
      service.pollRequests({ department: 'Radiology', status: 'Open' }, 60000),
    );

    expect(requests).toHaveSize(1);
    expect(requests[0].id).toBe('req-3091');
  });
});
