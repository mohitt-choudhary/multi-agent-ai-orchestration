import type {
  CreateResearchTaskRequest,
  HealthResponse,
  HumanDecisionRequest,
  HumanDecisionResponse,
  PaginatedTasksResponse,
  ReportDetailResponse,
  ResearchTaskAcceptedResponse,
  ResearchTaskDetailResponse,
  TaskStatus,
} from '../types/api';

const BASE_URL = (
  import.meta.env.VITE_API_BASE_URL || 'https://multi-agent-ai-orchestration.onrender.com'
).replace(/\/+$/, '');

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

let reachabilityListener: ((connected: boolean) => void) | null = null;

export function setReachabilityListener(listener: ((connected: boolean) => void) | null) {
  reachabilityListener = listener;
}

async function request<T>(
  path: string,
  options: RequestInit = {},
  apiKey?: string
): Promise<T> {
  const headers = new Headers(options.headers);
  if (!headers.has('Content-Type') && options.body) {
    headers.set('Content-Type', 'application/json');
  }
  if (apiKey) {
    headers.set('X-API-Key', apiKey);
  }

  let res: Response;
  try {
    res = await fetch(`${BASE_URL}${path}`, {
      ...options,
      headers,
    });
  } catch (err) {
    reachabilityListener?.(false);
    throw err;
  }

  if (res.status >= 500) {
    reachabilityListener?.(false);
  } else {
    // 2xx, 401, 403, 404, 422, 429 all confirm the backend is reachable.
    reachabilityListener?.(true);
  }

  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const data = await res.json();
      if (data?.detail) {
        detail = typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail);
      }
    } catch {
      // ignore non-JSON error bodies
    }
    if (res.status === 401) detail = 'Unauthorized: invalid or missing X-API-Key.';
    if (res.status === 429) detail = 'Rate limit exceeded. Please wait a moment and try again.';
    throw new ApiError(res.status, detail);
  }

  return res.json() as Promise<T>;
}

export const apiClient = {
  baseUrl: BASE_URL,

  getHealth: (): Promise<HealthResponse> => request<HealthResponse>('/health'),

  createTask: (
    payload: CreateResearchTaskRequest,
    apiKey: string
  ): Promise<ResearchTaskAcceptedResponse> =>
    request<ResearchTaskAcceptedResponse>(
      '/api/v1/research/tasks',
      { method: 'POST', body: JSON.stringify(payload) },
      apiKey
    ),

  listTasks: (
    params: { status?: TaskStatus; limit?: number; offset?: number },
    apiKey: string
  ): Promise<PaginatedTasksResponse> => {
    const qs = new URLSearchParams();
    if (params.status) qs.set('status', params.status);
    if (params.limit !== undefined) qs.set('limit', String(params.limit));
    if (params.offset !== undefined) qs.set('offset', String(params.offset));
    const query = qs.toString();
    return request<PaginatedTasksResponse>(
      `/api/v1/research/tasks${query ? `?${query}` : ''}`,
      {},
      apiKey
    );
  },

  getTask: (taskId: string, apiKey: string): Promise<ResearchTaskDetailResponse> =>
    request<ResearchTaskDetailResponse>(`/api/v1/research/tasks/${taskId}`, {}, apiKey),

  getReport: (taskId: string, apiKey: string): Promise<ReportDetailResponse> =>
    request<ReportDetailResponse>(`/api/v1/research/tasks/${taskId}/report`, {}, apiKey),

  submitDecision: (
    taskId: string,
    payload: HumanDecisionRequest,
    apiKey: string
  ): Promise<HumanDecisionResponse> =>
    request<HumanDecisionResponse>(
      `/api/v1/research/tasks/${taskId}/decision`,
      { method: 'POST', body: JSON.stringify(payload) },
      apiKey
    ),
};
