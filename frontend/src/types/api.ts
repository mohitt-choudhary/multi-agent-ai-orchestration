export type TaskStatus =
  | 'PENDING'
  | 'RUNNING'
  | 'AWAITING_APPROVAL'
  | 'COMPLETED'
  | 'REJECTED'
  | 'FAILED';

export type ReportStatus =
  | 'DRAFT'
  | 'UNDER_REVIEW'
  | 'REVISION_REQUESTED'
  | 'APPROVED'
  | 'FINAL';

export type LLMProvider = 'openai' | 'gemini';

export interface HealthResponse {
  status: string;
  app_name: string;
  environment: string;
  database: string;
}

export interface CreateResearchTaskRequest {
  research_query: string;
  selected_provider?: LLMProvider;
  max_revisions?: number;
}

export interface ResearchTaskAcceptedResponse {
  task_id: string;
  status: TaskStatus;
  selected_provider: string;
  message: string;
}

export interface ResearchTaskDetailResponse {
  task_id: string;
  research_query: string;
  status: TaskStatus;
  selected_provider: string;
  workflow_status: string | null;
  revision_count: number;
  error_message: string | null;
  created_at: string;
  updated_at: string;
}

export interface PaginatedTasksResponse {
  items: ResearchTaskDetailResponse[];
  total: number;
  limit: number;
  offset: number;
}

export interface ReportDetailResponse {
  report_id: string;
  task_id: string;
  title: string;
  outline: Record<string, unknown> | unknown[];
  content: Record<string, unknown> | unknown[];
  final_markdown: string | null;
  version: number;
  status: ReportStatus;
  approval_status: string | null;
  sources: Array<{ title?: string; url?: string; snippet?: string }>;
  created_at: string;
  updated_at: string;
}

export interface HumanDecisionRequest {
  decision: 'approve' | 'reject';
  feedback?: string;
}

export interface HumanDecisionResponse {
  task_id: string;
  decision: 'approve' | 'reject';
  status: TaskStatus;
  workflow_status: string;
  revision_count: number;
}
