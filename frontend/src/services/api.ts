export const API_BASE = import.meta.env.VITE_API_BASE_URL ?? 'http://localhost:8000/api/v1';

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) { super(message); this.status = status; }
}

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    ...init,
    credentials: 'include',
    headers: { ...(init.body ? { 'Content-Type': 'application/json' } : {}), ...init.headers },
  });
  if (response.status === 401 && !path.includes('/auth/login') && !path.includes('/auth/register')) {
    window.dispatchEvent(new CustomEvent('pill:unauthorized'));
  }
  if (!response.ok) {
    let message = `Ошибка запроса (${response.status})`;
    try { const data = await response.json(); message = typeof data.detail === 'string' ? data.detail : message; } catch { /* empty response */ }
    throw new ApiError(response.status, message);
  }
  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}

export interface User { id: string; email: string; timezoneName: string }
export interface Medicine {
  id: string; name: string; description: string; dosage: number | null; dosageUnit: string | null;
  quantity: number; quantityUnit: string; instruction: string; color: string; times: string[];
  frequency: 'daily' | 'selected_days'; specificDays: number[]; startDate: string; endDate: string | null;
  reminderBefore: number; isActive: boolean; createdAt: string; updatedAt: string; grlsRecordId: number | null;
  registrationNumber: string | null; tradeName: string | null; innName: string | null; manufacturer: string | null;
  dosageForms: string | null; packageDescription: string | null; registryStatus: string | null;
  registryState: 'active' | 'inactive' | 'unknown' | 'not_linked'; registryCheckedAt: string | null;
  sourceUpdatedAt: string | null;
}
export interface MedicineInput {
  name: string; description?: string; dosage: number | null; dosageUnit: string | null; quantity: number;
  quantityUnit: string; instruction?: string; color?: string; reminderBefore: number; grlsRecordId?: number | null;
  tradeName?: string | null; innName?: string | null; manufacturer?: string | null;
  dosageForms?: string | null; packageDescription?: string | null; times: string[];
  frequency: 'daily' | 'selected_days'; specificDays: number[]; startDate: string; endDate: string | null;
}
export interface Intake {
  id: string; medicineId: string; medicineName: string; intakeQuantity: number; intakeUnit: string;
  strengthAmount: number | null; strengthUnit: string | null; scheduledTime: string; localDate: string;
  takenAt: string | null; resolvedAt: string | null; nextNotificationAt: string | null;
  status: 'pending' | 'taken' | 'skipped' | 'unconfirmed'; notes: string | null;
}
export interface IntakeStatistics {
  total: number;
  taken: number;
  skipped: number;
  missed: number;
  percentage: number;
}
export interface Suggestion { type: string; name: string; rowsCount: number; activeRowsCount: number; statuses: Record<string, number> }
export interface GRLSRecord {
  id: number; status: string; registrationNumber: string | null; registrationDate: string | null;
  expiryDate: string | null; cancelDate: string | null; holder: { name: string | null; country: string | null };
  tradeName: string | null; innName: string | null; dosageForms: string | null; productionStages: string | null;
  normativeDoc: string | null; pharmGroup: string | null; vital: string | null; sourceUpdatedAt: string | null;
}

export const authApi = {
  me: () => api<User>('/auth/me'),
  login: (email: string, password: string) => api<{ user: User }>('/auth/login', { method: 'POST', body: JSON.stringify({ email, password }) }),
  register: (email: string, password: string, timezoneName: string) => api<{ user: User }>('/auth/register', { method: 'POST', body: JSON.stringify({ email, password, timezoneName }) }),
  logout: () => api<void>('/auth/logout', { method: 'POST' }),
  updateTimezone: (timezoneName: string) => api<User>('/auth/timezone', { method: 'PATCH', body: JSON.stringify({ timezoneName }) }),
};
export const medicineApi = {
  list: () => api<Medicine[]>('/medicines'),
  get: (id: string) => api<Medicine>(`/medicines/${id}`),
  create: (data: MedicineInput) => api<Medicine>('/medicines', { method: 'POST', body: JSON.stringify(data) }),
  update: (id: string, data: MedicineInput) => api<Medicine>(`/medicines/${id}`, { method: 'PUT', body: JSON.stringify(data) }),
  archive: (id: string) => api<void>(`/medicines/${id}`, { method: 'DELETE' }),
  linkGrls: (id: string, recordId: number) => api<Medicine>(`/medicines/${id}/grls-link`, { method: 'POST', body: JSON.stringify({ recordId }) }),
};
export const intakeApi = {
  list: (date: string) => api<Intake[]>(`/intakes?date=${encodeURIComponent(date)}`),
  get: (id: string) => api<Intake>(`/intakes/${id}`),
  history: (from: string, to: string) => api<Intake[]>(`/history?from=${from}&to=${to}`),
  statistics: () => api<IntakeStatistics>('/statistics'),
  action: (id: string, action: 'taken' | 'skipped' | 'snooze', delayMinutes?: number) => api<Intake>(`/intakes/${id}/action`, { method: 'POST', body: JSON.stringify({ action, delayMinutes }) }),
  correct: (id: string, status: 'taken' | 'skipped') => api<Intake>(`/history/${id}`, { method: 'PATCH', body: JSON.stringify({ status }) }),
};
export const pharmApi = {
  suggestions: (q: string) => api<{ items: Suggestion[] }>(`/pharmcontrol/drug-suggestions?q=${encodeURIComponent(q)}&limit=10`),
  records: (q: string, activeOnly = true) => api<{ items: GRLSRecord[] }>(`/pharmcontrol/grls-records?q=${encodeURIComponent(q)}&limit=20${activeOnly ? '&active_only=true' : ''}`),
};
