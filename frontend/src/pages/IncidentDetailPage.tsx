import { useState, type FormEvent } from "react";
import { useParams, useNavigate, Link } from "react-router-dom";
import {
  ArrowLeft,
  Clock,
  FileText,
  Trash2,
  CheckCircle2,
  Eye,
  Search,
  Upload,
  X,
  GitCompare,
  Bot,
  Send,
} from "lucide-react";
import { useSources, useDeleteSource } from "@/hooks/useSources";
import { useEvents } from "@/hooks/useEvents";
import { useSimilarIncidents } from "@/hooks/useSearch";
import { useAskQuestion, useQueryHistory } from "@/hooks/useAssistant";
import { useHypotheses, useGenerateHypotheses, useUpdateHypothesisStatus } from "@/hooks/useHypotheses";
import { TimelineView } from "@/components/timeline/TimelineView";
import { IncidentReplay } from "@/components/replay/IncidentReplay";
import { useIncident, useUpdateIncident, useDeleteIncident } from "@/hooks/useIncidents";
import type { IncidentStatus, Severity, HypothesisStatus } from "@/types";

const SEVERITY_STYLES: Record<Severity, string> = {
  "SEV-1": "severity-sev1",
  "SEV-2": "severity-sev2",
  "SEV-3": "severity-sev3",
  "SEV-4": "severity-sev4",
};

const STATUS_CONFIG: Record<IncidentStatus, { label: string; icon: typeof Clock; color: string }> = {
  investigating: { label: "Investigating", icon: Search, color: "text-orange-400" },
  identified: { label: "Identified", icon: Eye, color: "text-yellow-400" },
  monitoring: { label: "Monitoring", icon: Clock, color: "text-blue-400" },
  resolved: { label: "Resolved", icon: CheckCircle2, color: "text-green-400" },
};

export function IncidentDetailPage() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const { data: incident, isLoading } = useIncident(id);
  const { data: eventsData } = useEvents(id, { limit: 200 });
  const updateMutation = useUpdateIncident(id ?? "");
  const deleteMutation = useDeleteIncident();
  const [showDeleteConfirm, setShowDeleteConfirm] = useState(false);
  const [showReplay, setShowReplay] = useState(false);

  if (isLoading) {
    return <div className="text-slate-400 text-center py-12">Loading incident...</div>;
  }

  if (!incident) {
    return (
      <div className="text-center py-12">
        <p className="text-slate-400 text-lg">Incident not found</p>
        <button onClick={() => navigate("/incidents")} className="btn-secondary mt-4">
          Back to Incidents
        </button>
      </div>
    );
  }

  const statusConfig = STATUS_CONFIG[incident.status];

  async function handleStatusChange(newStatus: IncidentStatus) {
    await updateMutation.mutateAsync({ status: newStatus });
  }

  async function handleDelete() {
    await deleteMutation.mutateAsync(incident!.id);
    navigate("/incidents");
  }

  return (
    <div>
      {/* Header */}
      <div className="mb-6">
        <button
          onClick={() => navigate("/incidents")}
          className="flex items-center gap-2 text-sm text-slate-400 hover:text-slate-200 mb-4 transition-colors"
        >
          <ArrowLeft className="h-4 w-4" />
          Back to Incidents
        </button>

        <div className="flex items-start justify-between">
          <div>
            <div className="flex items-center gap-3 mb-2">
              <span className={`text-xs font-medium px-2.5 py-1 rounded-full ${SEVERITY_STYLES[incident.severity]}`}>
                {incident.severity}
              </span>
              <span className={`flex items-center gap-1.5 text-sm ${statusConfig.color}`}>
                <statusConfig.icon className="h-4 w-4" />
                {statusConfig.label}
              </span>
            </div>
            <h1 className="text-2xl font-bold text-white">{incident.title}</h1>
            {incident.description && (
              <p className="text-slate-400 mt-2 max-w-2xl">{incident.description}</p>
            )}
          </div>

          <div className="flex items-center gap-2">
            {eventsData && eventsData.items.length > 0 && (
              <button
                onClick={() => setShowReplay(!showReplay)}
                className={`btn-secondary flex items-center gap-2 text-sm ${showReplay ? "border-brand-500/30 text-brand-400" : ""}`}
              >
                ▶ Replay
              </button>
            )}
            <Link
              to={`/incidents/${incident.id}/report`}
              className="btn-secondary flex items-center gap-2 text-sm"
            >
              <FileText className="h-4 w-4" />
              Report
            </Link>
            <button
              onClick={() => setShowDeleteConfirm(true)}
              className="text-slate-500 hover:text-red-400 transition-colors p-2"
              aria-label="Delete incident"
            >
              <Trash2 className="h-5 w-5" />
            </button>
          </div>
        </div>
      </div>

      {/* Meta info */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-4 mb-8">
        <MetaCard label="Service" value={incident.service_affected ?? "Not specified"} />
        <MetaCard label="Environment" value={incident.environment} />
        <MetaCard label="Created" value={new Date(incident.created_at).toLocaleString()} />
        <MetaCard label="Last Updated" value={new Date(incident.updated_at).toLocaleString()} />
      </div>

      {/* Status Update */}
      <div className="card mb-6">
        <h2 className="text-lg font-semibold text-white mb-4">Update Status</h2>
        <div className="flex flex-wrap gap-2">
          {(Object.keys(STATUS_CONFIG) as IncidentStatus[]).map((s) => {
            const config = STATUS_CONFIG[s];
            const isActive = incident.status === s;
            return (
              <button
                key={s}
                onClick={() => handleStatusChange(s)}
                disabled={isActive || updateMutation.isPending}
                className={`flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-medium border transition-colors ${
                  isActive
                    ? "border-brand-500/30 bg-brand-600/10 text-brand-400"
                    : "border-dark-2 bg-dark-2 text-slate-400 hover:text-slate-200 hover:border-dark-3"
                }`}
              >
                <config.icon className="h-4 w-4" />
                {config.label}
              </button>
            );
          })}
        </div>
      </div>

      {/* Incident Replay */}
      {showReplay && eventsData && eventsData.items.length > 0 && (
        <div className="mb-6">
          <IncidentReplay events={eventsData.items} />
        </div>
      )}

      {/* Panels */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6 mb-6">
        <TimelinePanel incidentId={incident.id} eventCount={incident.event_count} />

        <SourcesPanel incidentId={incident.id} sourceCount={incident.source_count} />

        <AssistantPanel incidentId={incident.id} />

        <SimilarIncidentsPanel incidentId={incident.id} />
      </div>

      {/* Hypotheses - full width */}
      <HypothesesPanel incidentId={incident.id} />

      {/* Delete Confirmation */}
      {showDeleteConfirm && (
        <div className="fixed inset-0 bg-black/60 flex items-center justify-center z-50 p-4" onClick={() => setShowDeleteConfirm(false)}>
          <div className="bg-dark-1 border border-dark-2 rounded-xl w-full max-w-sm p-6" onClick={(e) => e.stopPropagation()}>
            <h3 className="text-lg font-semibold text-white mb-2">Delete Incident?</h3>
            <p className="text-slate-400 text-sm mb-6">
              This will permanently delete this incident and all associated data. This cannot be undone.
            </p>
            <div className="flex justify-end gap-3">
              <button onClick={() => setShowDeleteConfirm(false)} className="btn-secondary">
                Cancel
              </button>
              <button
                onClick={handleDelete}
                disabled={deleteMutation.isPending}
                className="bg-red-600 hover:bg-red-700 text-white font-medium py-2 px-4 rounded-lg transition-colors"
              >
                {deleteMutation.isPending ? "Deleting..." : "Delete"}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

function MetaCard({ label, value }: { label: string; value: string }) {
  return (
    <div className="bg-dark-1 border border-dark-2 rounded-lg px-4 py-3">
      <p className="text-xs text-slate-500 uppercase tracking-wide mb-1">{label}</p>
      <p className="text-sm text-slate-200 font-medium">{value}</p>
    </div>
  );
}

function TimelinePanel({ incidentId, eventCount }: { incidentId: string; eventCount: number }) {
  const { data } = useEvents(incidentId, { limit: 20 });

  return (
    <div className="card">
      <div className="flex items-center justify-between mb-4">
        <h2 className="text-lg font-semibold text-white flex items-center gap-2">
          <Clock className="h-5 w-5 text-slate-500" />
          Timeline
        </h2>
        {eventCount > 0 && (
          <Link
            to="/timeline"
            className="text-sm text-brand-400 hover:text-brand-300 transition-colors"
          >
            View All
          </Link>
        )}
      </div>

      {!data || data.items.length === 0 ? (
        <div className="text-slate-500 text-sm py-8 text-center">
          {eventCount} events &middot; Upload logs to populate timeline
        </div>
      ) : (
        <div className="max-h-[400px] overflow-y-auto pr-2">
          <TimelineView events={data.items} compact />
        </div>
      )}
    </div>
  );
}

const SIMILAR_SEVERITY_STYLES: Record<string, string> = {
  "SEV-1": "severity-sev1",
  "SEV-2": "severity-sev2",
  "SEV-3": "severity-sev3",
  "SEV-4": "severity-sev4",
};

function AssistantPanel({ incidentId }: { incidentId: string }) {
  const [question, setQuestion] = useState("");
  const askMutation = useAskQuestion(incidentId);
  const { data: historyData } = useQueryHistory(incidentId);

  const lastAnswer = historyData?.items?.[0];

  async function handleAsk(e: FormEvent) {
    e.preventDefault();
    if (!question.trim()) return;
    const q = question;
    setQuestion("");
    await askMutation.mutateAsync(q);
  }

  return (
    <div className="card">
      <h2 className="text-lg font-semibold text-white mb-4 flex items-center gap-2">
        <Bot className="h-5 w-5 text-brand-500" />
        Ask IncidentLens
      </h2>

      <form onSubmit={handleAsk} className="flex gap-2 mb-4">
        <input
          type="text"
          className="input-field flex-1 text-sm"
          placeholder="Why did this fail?"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          disabled={askMutation.isPending}
        />
        <button
          type="submit"
          disabled={!question.trim() || askMutation.isPending}
          className="btn-primary px-3"
        >
          <Send className="h-4 w-4" />
        </button>
      </form>

      {askMutation.isPending && (
        <div className="flex items-center gap-2 text-sm text-slate-400 py-4">
          <div className="h-4 w-4 border-2 border-brand-500 border-t-transparent rounded-full animate-spin" />
          Analyzing...
        </div>
      )}

      {lastAnswer && !askMutation.isPending && (
        <div className="bg-dark-0 border border-dark-2 rounded-lg p-3 max-h-[300px] overflow-y-auto">
          <p className="text-xs text-brand-400 mb-1.5 font-medium">{lastAnswer.question}</p>
          <div className="text-sm text-slate-300 whitespace-pre-wrap leading-relaxed">
            {lastAnswer.answer.length > 600
              ? lastAnswer.answer.slice(0, 600) + "..."
              : lastAnswer.answer}
          </div>
          {lastAnswer.confidence && (
            <p className="text-xs text-slate-500 mt-2">
              Confidence: {lastAnswer.confidence} &middot; {lastAnswer.context_events_used} events, {lastAnswer.context_chunks_used} docs
            </p>
          )}
          <Link
            to="/assistant"
            className="text-xs text-brand-400 hover:text-brand-300 mt-2 inline-block"
          >
            Open full assistant
          </Link>
        </div>
      )}

      {!lastAnswer && !askMutation.isPending && (
        <div className="text-slate-500 text-sm text-center py-4">
          Ask a question to begin investigation
        </div>
      )}
    </div>
  );
}

function SimilarIncidentsPanel({ incidentId }: { incidentId: string }) {
  const { data, isLoading } = useSimilarIncidents(incidentId);
  const navigate = useNavigate();

  return (
    <div className="card">
      <h2 className="text-lg font-semibold text-white mb-4 flex items-center gap-2">
        <GitCompare className="h-5 w-5 text-slate-500" />
        Similar Incidents
      </h2>

      {isLoading ? (
        <div className="text-slate-500 text-sm py-8 text-center">Searching...</div>
      ) : !data || data.similar.length === 0 ? (
        <div className="text-slate-500 text-sm py-8 text-center">
          No similar incidents found. Upload more evidence to improve matching.
        </div>
      ) : (
        <div className="space-y-2">
          {data.similar.map((sim) => (
            <button
              key={sim.incident_id}
              onClick={() => navigate(`/incidents/${sim.incident_id}`)}
              className="w-full text-left bg-dark-0 border border-dark-2 rounded-lg px-4 py-3 hover:border-brand-500/30 transition-colors"
            >
              <div className="flex items-center justify-between mb-1">
                <span className="text-sm font-medium text-slate-200 truncate pr-4">
                  {sim.title}
                </span>
                <span className={`text-xs font-medium px-2 py-0.5 rounded-full shrink-0 ${SIMILAR_SEVERITY_STYLES[sim.severity] ?? ""}`}>
                  {sim.severity}
                </span>
              </div>
              <div className="flex items-center gap-3 text-xs text-slate-500">
                <span>{Math.round(sim.avg_similarity * 100)}% similar</span>
                <span>{sim.matching_chunks} matching chunks</span>
                {sim.service_affected && <span>{sim.service_affected}</span>}
              </div>
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

const SOURCE_TYPE_LABELS: Record<string, string> = {
  application_log: "App Log",
  worker_log: "Worker Log",
  alert: "Alert",
  deployment: "Deployment",
  runbook: "Runbook",
  architecture_doc: "Architecture",
  incident_report: "Incident Report",
};

function SourcesPanel({ incidentId, sourceCount }: { incidentId: string; sourceCount: number }) {
  const { data } = useSources(incidentId);
  const deleteMutation = useDeleteSource(incidentId);

  return (
    <div className="card">
      <div className="flex items-center justify-between mb-4">
        <h2 className="text-lg font-semibold text-white flex items-center gap-2">
          <FileText className="h-5 w-5 text-slate-500" />
          Evidence Sources
        </h2>
        <Link
          to="/upload"
          className="flex items-center gap-1.5 text-sm text-brand-400 hover:text-brand-300 transition-colors"
        >
          <Upload className="h-4 w-4" />
          Upload
        </Link>
      </div>

      {!data || data.items.length === 0 ? (
        <div className="text-slate-500 text-sm py-8 text-center">
          {sourceCount} sources &middot; Upload evidence to begin analysis
        </div>
      ) : (
        <div className="space-y-2">
          {data.items.map((source) => (
            <div
              key={source.id}
              className="flex items-center justify-between bg-dark-0 border border-dark-2 rounded-lg px-4 py-2.5"
            >
              <div className="flex items-center gap-3">
                <FileText className="h-4 w-4 text-slate-500" />
                <div>
                  <p className="text-sm text-slate-200">{source.filename}</p>
                  <p className="text-xs text-slate-500">
                    {SOURCE_TYPE_LABELS[source.source_type] ?? source.source_type} &middot;{" "}
                    {formatBytes(source.file_size)} &middot;{" "}
                    {source.processed ? (
                      <span className="text-green-400">Processed</span>
                    ) : (
                      <span className="text-yellow-400">Pending</span>
                    )}
                    {source.chunk_count > 0 && (
                      <span className="text-slate-500">
                        {" "}&middot; {source.chunk_count} chunks
                        {source.embedded_count > 0 && ` (${source.embedded_count} embedded)`}
                      </span>
                    )}
                  </p>
                </div>
              </div>
              <button
                onClick={() => deleteMutation.mutate(source.id)}
                className="text-slate-600 hover:text-red-400 transition-colors"
                aria-label="Delete source"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

const CONFIDENCE_COLORS: Record<string, string> = {
  High: "text-green-400 bg-green-500/10 border-green-500/20",
  "Medium-High": "text-blue-400 bg-blue-500/10 border-blue-500/20",
  Medium: "text-yellow-400 bg-yellow-500/10 border-yellow-500/20",
  "Medium-Low": "text-orange-400 bg-orange-500/10 border-orange-500/20",
  Low: "text-red-400 bg-red-500/10 border-red-500/20",
};

const HYPOTHESIS_STATUS_OPTIONS: { value: HypothesisStatus; label: string }[] = [
  { value: "proposed", label: "Proposed" },
  { value: "investigating", label: "Investigating" },
  { value: "confirmed", label: "Confirmed" },
  { value: "rejected", label: "Rejected" },
];

function HypothesesPanel({ incidentId }: { incidentId: string }) {
  const { data, isLoading } = useHypotheses(incidentId);
  const generateMutation = useGenerateHypotheses(incidentId);
  const statusMutation = useUpdateHypothesisStatus(incidentId);

  return (
    <div className="card">
      <div className="flex items-center justify-between mb-4">
        <h2 className="text-lg font-semibold text-white flex items-center gap-2">
          <Search className="h-5 w-5 text-slate-500" />
          Root-Cause Hypotheses
        </h2>
        <button
          onClick={() => generateMutation.mutate()}
          disabled={generateMutation.isPending}
          className="btn-secondary text-sm"
        >
          {generateMutation.isPending ? "Generating..." : "Generate Hypotheses"}
        </button>
      </div>

      {isLoading ? (
        <div className="text-slate-500 text-sm py-6 text-center">Loading...</div>
      ) : !data || data.items.length === 0 ? (
        <div className="text-slate-500 text-sm py-8 text-center">
          No hypotheses generated yet. Click &quot;Generate Hypotheses&quot; to analyze evidence.
        </div>
      ) : (
        <div className="space-y-4">
          {data.items.map((h) => {
            const confColor = CONFIDENCE_COLORS[h.confidence_level] ?? CONFIDENCE_COLORS["Medium"];
            return (
              <div
                key={h.id}
                className={`border rounded-lg p-4 ${
                  h.is_leading ? "border-brand-500/30 bg-brand-600/5" : "border-dark-2 bg-dark-0"
                }`}
              >
                <div className="flex items-start justify-between gap-4 mb-2">
                  <div className="flex items-center gap-2">
                    {h.is_leading && (
                      <span className="text-xs bg-brand-600/20 text-brand-400 px-2 py-0.5 rounded-full border border-brand-500/20">
                        Leading
                      </span>
                    )}
                    <h3 className="font-medium text-white">{h.title}</h3>
                  </div>
                  <div className="flex items-center gap-2 shrink-0">
                    <span className={`text-xs font-medium px-2.5 py-1 rounded-full border ${confColor}`}>
                      {h.confidence_level} ({h.confidence_score}%)
                    </span>
                    <select
                      className="text-xs bg-dark-1 border border-dark-2 rounded px-2 py-1 text-slate-400"
                      value={h.status}
                      onChange={(e) =>
                        statusMutation.mutate({
                          hypothesisId: h.id,
                          status: e.target.value,
                        })
                      }
                    >
                      {HYPOTHESIS_STATUS_OPTIONS.map((opt) => (
                        <option key={opt.value} value={opt.value}>
                          {opt.label}
                        </option>
                      ))}
                    </select>
                  </div>
                </div>

                <p className="text-sm text-slate-300 mb-3">{h.description}</p>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-xs">
                  {h.supporting_evidence.length > 0 && (
                    <div>
                      <p className="text-green-400 font-medium mb-1">Supporting Evidence</p>
                      <ul className="space-y-0.5 text-slate-400">
                        {h.supporting_evidence.map((ev, i) => (
                          <li key={i}>+ {ev}</li>
                        ))}
                      </ul>
                    </div>
                  )}
                  {h.missing_evidence.length > 0 && (
                    <div>
                      <p className="text-yellow-400 font-medium mb-1">Missing Evidence</p>
                      <ul className="space-y-0.5 text-slate-400">
                        {h.missing_evidence.map((ev, i) => (
                          <li key={i}>? {ev}</li>
                        ))}
                      </ul>
                    </div>
                  )}
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
