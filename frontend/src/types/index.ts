export interface User {
  id: string;
  email: string;
  full_name: string;
  is_active: boolean;
  created_at: string;
}

export interface AuthTokens {
  access_token: string;
  token_type: string;
}

export interface LoginPayload {
  email: string;
  password: string;
}

export interface RegisterPayload {
  email: string;
  password: string;
  full_name: string;
}

export interface HealthStatus {
  status: string;
  version: string;
  database: string;
}

export type Severity = "SEV-1" | "SEV-2" | "SEV-3" | "SEV-4";

export type IncidentStatus =
  | "investigating"
  | "identified"
  | "monitoring"
  | "resolved";

export interface Incident {
  id: string;
  title: string;
  description: string | null;
  severity: Severity;
  status: IncidentStatus;
  service_affected: string | null;
  environment: string;
  created_by: string;
  created_at: string;
  updated_at: string;
  source_count: number;
  event_count: number;
}

export interface IncidentListResponse {
  items: Incident[];
  total: number;
  page: number;
  page_size: number;
}

export interface IncidentCreate {
  title: string;
  description?: string;
  severity: Severity;
  service_affected?: string;
  environment?: string;
}

export interface IncidentUpdate {
  title?: string;
  description?: string;
  severity?: Severity;
  status?: IncidentStatus;
  service_affected?: string;
  environment?: string;
}

export interface DashboardStats {
  open_incidents: number;
  investigating: number;
  monitoring: number;
  resolved_30d: number;
}

export interface RecentIncident {
  id: string;
  title: string;
  severity: Severity;
  status: IncidentStatus;
  service_affected: string | null;
  created_at: string;
}

export interface DashboardResponse {
  stats: DashboardStats;
  recent_incidents: RecentIncident[];
}

// ---------- Sources ----------

export type SourceType =
  | "application_log"
  | "worker_log"
  | "alert"
  | "deployment"
  | "runbook"
  | "architecture_doc"
  | "incident_report";

export interface Source {
  id: string;
  incident_id: string;
  filename: string;
  source_type: SourceType;
  file_size: number;
  mime_type: string | null;
  processed: boolean;
  chunk_count: number;
  embedded_count: number;
  created_at: string;
}

export interface SourceListResponse {
  items: Source[];
  total: number;
}

// ---------- Events / Timeline ----------

export interface TimelineEvent {
  id: string;
  incident_id: string;
  source_id: string | null;
  timestamp: string;
  severity: string | null;
  service: string | null;
  message: string;
  trace_id: string | null;
  host: string | null;
  created_at: string;
}

export interface EventListResponse {
  items: TimelineEvent[];
  total: number;
}

// ---------- Similar Incidents ----------

export interface SimilarIncident {
  incident_id: string;
  title: string;
  severity: Severity;
  status: IncidentStatus;
  service_affected: string | null;
  description: string | null;
  created_at: string | null;
  avg_similarity: number;
  max_similarity: number;
  matching_chunks: number;
}

export interface SimilarIncidentsResponse {
  incident_id: string;
  similar: SimilarIncident[];
}

// ---------- AI Assistant ----------

export interface InvestigationAnswer {
  id: string;
  question: string;
  answer: string;
  citations: string[];
  confidence: string | null;
  context_events_used: number;
  context_chunks_used: number;
  created_at: string;
}

export interface QueryHistoryResponse {
  items: InvestigationAnswer[];
}

// ---------- Hypotheses ----------

export type HypothesisStatus = "proposed" | "investigating" | "confirmed" | "rejected";

export interface HypothesisItem {
  id: string;
  title: string;
  description: string;
  confidence_level: string;
  confidence_score: number;
  confidence_explanation?: string;
  supporting_evidence: string[];
  missing_evidence: string[];
  is_leading: boolean;
  status: HypothesisStatus;
  created_at?: string;
}

export interface HypothesesListResponse {
  items: HypothesisItem[];
}

// ---------- Reports ----------

export interface IncidentReportItem {
  id: string;
  incident_id: string;
  executive_summary: string;
  timeline_summary: string;
  impact: string;
  root_cause: string;
  supporting_evidence: string;
  resolution: string;
  preventive_actions: string;
  lessons_learned: string;
  full_markdown: string;
  created_at: string;
}

export interface ReportsListResponse {
  items: IncidentReportItem[];
}
