export type Department = 'Dermatology' | 'Radiology' | 'Primary';

export type RequestStatus = 'Open' | 'Closed';

export interface RequestSummary {
  id: string;
  patient_id: string;
  department: Department;
  status: RequestStatus;
  open_item_count: number;
  messages: string[];
  medications: string[];
  updated_at: string;
}

export interface RequestQuery {
  department: Department;
  status: RequestStatus;
}
