import type {
  AppointmentListItem,
  AppointmentResponse,
  BookAppointmentRequest,
  CreateStaffRequest,
  DoctorListItem,
  HealthResponse,
  LoginRequest,
  LoginResponse,
  PatientListItem,
  RescheduleRequest,
  StaffListItem,
} from '@clinicflow/api-types';

export const API_URL: string = import.meta.env.VITE_API_URL ?? 'http://localhost:8000';

export async function getHealth(): Promise<HealthResponse> {
  const res = await fetch(`${API_URL}/health`);
  if (!res.ok) throw new Error(`API health check failed: ${res.status}`);
  return (await res.json()) as HealthResponse;
}

/** The API refused a request; `status` says why (409 clash, 422 invalid, ...). */
export class ApiError extends Error {
  readonly status: number;
  /** The API's own words, such as "doctor busy"; null when it sent none. */
  readonly reason: string | null;

  constructor(status: number, reason: string | null) {
    super(`API request failed: ${status}`);
    this.status = status;
    this.reason = reason;
  }
}

async function readReason(res: Response): Promise<string | null> {
  try {
    const { detail } = (await res.json()) as { detail?: unknown };
    return typeof detail === 'string' ? detail : null;
  } catch {
    return null;
  }
}

/** Resolves to null when the email or password is refused. */
export async function logIn(credentials: LoginRequest): Promise<LoginResponse | null> {
  const res = await fetch(`${API_URL}/auth/login`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(credentials),
  });
  if (res.status === 401) return null;
  if (!res.ok) throw new Error(`Login failed: ${res.status}`);
  return (await res.json()) as LoginResponse;
}

/** Calls that need a login. Any 401 ends the session through `onSessionEnded`. */
export function createStaffApi(token: string, onSessionEnded: () => void) {
  async function request<T>(method: 'GET' | 'POST', path: string, body?: unknown): Promise<T> {
    const res = await fetch(`${API_URL}${path}`, {
      method,
      headers: {
        Authorization: `Bearer ${token}`,
        ...(body !== undefined && { 'Content-Type': 'application/json' }),
      },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
    if (res.status === 401) onSessionEnded();
    if (!res.ok) throw new ApiError(res.status, await readReason(res));
    return (await res.json()) as T;
  }

  return {
    listStaff: () => request<StaffListItem[]>('GET', '/staff'),
    createStaff: (staff: CreateStaffRequest) => request<StaffListItem>('POST', '/staff', staff),
    listDoctors: () => request<DoctorListItem[]>('GET', '/doctors'),
    listPatients: () => request<PatientListItem[]>('GET', '/patients'),
    bookAppointment: (booking: BookAppointmentRequest) =>
      request<AppointmentResponse>('POST', '/appointments', booking),
    listAppointments: (date: string) =>
      request<AppointmentListItem[]>('GET', `/appointments?date=${encodeURIComponent(date)}`),
    rescheduleAppointment: (id: number, slot: RescheduleRequest) =>
      request<AppointmentResponse>('POST', `/appointments/${id}/reschedule`, slot),
    cancelAppointment: (id: number, reason: string) =>
      request<AppointmentResponse>('POST', `/appointments/${id}/cancel`, { reason }),
    disableStaff: (id: number) => request<StaffListItem>('POST', `/staff/${id}/disable`),
  };
}

export type StaffApi = ReturnType<typeof createStaffApi>;
