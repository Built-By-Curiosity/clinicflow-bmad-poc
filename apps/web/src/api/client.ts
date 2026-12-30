import type {
  AppointmentListItem,
  AppointmentResponse,
  BookAppointmentRequest,
  CreateStaffRequest,
  DailyCounts,
  DoctorDay,
  DoctorListItem,
  DuplicateWarning,
  FreeSlots,
  HealthResponse,
  LoginRequest,
  LoginResponse,
  PatientListItem,
  PatientSearch,
  RegisterPatientRequest,
  RescheduleRequest,
  StaffListItem,
  TimeOffItem,
  TimeOffRequest,
  WeeklySchedule,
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
  /** For a possible duplicate: the patients already registered. */
  readonly matches: PatientListItem[];

  constructor(status: number, reason: string | null, matches: PatientListItem[] = []) {
    super(`API request failed: ${status}`);
    this.status = status;
    this.reason = reason;
    this.matches = matches;
  }
}

async function readError(res: Response): Promise<ApiError> {
  try {
    const body = (await res.json()) as { detail?: unknown } & Partial<
      Pick<DuplicateWarning, 'matches'>
    >;
    const reason = typeof body.detail === 'string' ? body.detail : null;
    return new ApiError(res.status, reason, body.matches);
  } catch {
    return new ApiError(res.status, null);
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
  type Method = 'GET' | 'POST' | 'PUT' | 'DELETE';

  async function request<T>(method: Method, path: string, body?: unknown): Promise<T> {
    const res = await fetch(`${API_URL}${path}`, {
      method,
      headers: {
        Authorization: `Bearer ${token}`,
        ...(body !== undefined && { 'Content-Type': 'application/json' }),
      },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
    if (res.status === 401) onSessionEnded();
    if (!res.ok) throw await readError(res);
    if (res.status === 204) return undefined as T;
    return (await res.json()) as T;
  }

  return {
    listStaff: () => request<StaffListItem[]>('GET', '/staff'),
    createStaff: (staff: CreateStaffRequest) => request<StaffListItem>('POST', '/staff', staff),
    listDoctors: () => request<DoctorListItem[]>('GET', '/doctors'),
    readWeeklyHours: (doctorId: number) =>
      request<WeeklySchedule>('GET', `/doctors/${doctorId}/weekly-hours`),
    saveWeeklyHours: (doctorId: number, week: WeeklySchedule) =>
      request<WeeklySchedule>('PUT', `/doctors/${doctorId}/weekly-hours`, week),
    readFreeSlots: (date: string) =>
      request<FreeSlots>('GET', `/dashboard/free-slots?date=${encodeURIComponent(date)}`),
    readDailyCounts: (date: string) =>
      request<DailyCounts>('GET', `/dashboard/counts?date=${encodeURIComponent(date)}`),
    /** The clinic's today, by the API's clock. */
    readDoctorDay: (doctorId: number) =>
      request<DoctorDay>('GET', `/dashboard/doctors/${doctorId}`),
    listTimeOff: (doctorId: number) =>
      request<TimeOffItem[]>('GET', `/doctors/${doctorId}/time-off`),
    addTimeOff: (doctorId: number, block: TimeOffRequest) =>
      request<TimeOffItem>('POST', `/doctors/${doctorId}/time-off`, block),
    removeTimeOff: (doctorId: number, id: number) =>
      request<void>('DELETE', `/doctors/${doctorId}/time-off/${id}`),
    /** One doctor's, or everyone's. */
    listOutsideAvailability: (doctorId?: number) =>
      request<AppointmentListItem[]>(
        'GET',
        `/appointments/outside-availability${doctorId === undefined ? '' : `?doctor_id=${doctorId}`}`,
      ),
    searchPatients: (search: PatientSearch) =>
      request<PatientListItem[]>('POST', '/patients/search', search),
    registerPatient: (patient: RegisterPatientRequest) =>
      request<PatientListItem>('POST', '/patients', patient),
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
