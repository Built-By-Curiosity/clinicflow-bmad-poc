import type {
  HealthResponse,
  LoginRequest,
  LoginResponse,
  StaffListItem,
} from '@clinicflow/api-types';

export const API_URL: string = import.meta.env.VITE_API_URL ?? 'http://localhost:8000';

export async function getHealth(): Promise<HealthResponse> {
  const res = await fetch(`${API_URL}/health`);
  if (!res.ok) throw new Error(`API health check failed: ${res.status}`);
  return (await res.json()) as HealthResponse;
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
  async function get<T>(path: string): Promise<T> {
    const res = await fetch(`${API_URL}${path}`, {
      headers: { Authorization: `Bearer ${token}` },
    });
    if (res.status === 401) onSessionEnded();
    if (!res.ok) throw new Error(`GET ${path} failed: ${res.status}`);
    return (await res.json()) as T;
  }

  return {
    listStaff: () => get<StaffListItem[]>('/staff'),
  };
}

export type StaffApi = ReturnType<typeof createStaffApi>;
