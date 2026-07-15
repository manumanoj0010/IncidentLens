import { useState, type FormEvent } from "react";
import { useNavigate } from "react-router-dom";
import { Plus, AlertTriangle, Search } from "lucide-react";
import { useIncidents, useCreateIncident } from "@/hooks/useIncidents";
import type { Severity, IncidentStatus } from "@/types";

const SEVERITY_STYLES: Record<Severity, string> = {
  "SEV-1": "severity-sev1",
  "SEV-2": "severity-sev2",
  "SEV-3": "severity-sev3",
  "SEV-4": "severity-sev4",
};

const STATUS_LABELS: Record<IncidentStatus, string> = {
  investigating: "Investigating",
  identified: "Identified",
  monitoring: "Monitoring",
  resolved: "Resolved",
};

export function IncidentsPage() {
  const [page, setPage] = useState(1);
  const [showCreate, setShowCreate] = useState(false);
  const navigate = useNavigate();

  const { data, isLoading } = useIncidents({ page, page_size: 20 });

  return (
    <div>
      <div className="flex items-center justify-between mb-8">
        <div>
          <h1 className="text-2xl font-bold text-white">Incidents</h1>
          <p className="text-slate-400 mt-1">Manage production incidents</p>
        </div>
        <button className="btn-primary flex items-center gap-2" onClick={() => setShowCreate(true)}>
          <Plus className="h-4 w-4" />
          New Incident
        </button>
      </div>

      {isLoading ? (
        <div className="text-slate-400 text-center py-12">Loading...</div>
      ) : !data || data.items.length === 0 ? (
        <div className="card">
          <div className="flex flex-col items-center justify-center py-12 text-center">
            <Search className="h-12 w-12 text-slate-600 mb-4" />
            <p className="text-slate-400 text-lg mb-2">No incidents found</p>
            <p className="text-slate-500 text-sm">Create your first incident to get started.</p>
          </div>
        </div>
      ) : (
        <>
          <div className="space-y-3">
            {data.items.map((incident) => (
              <button
                key={incident.id}
                onClick={() => navigate(`/incidents/${incident.id}`)}
                className="card w-full text-left hover:border-brand-500/30 transition-colors cursor-pointer"
              >
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-4">
                    <AlertTriangle className="h-5 w-5 text-slate-500" />
                    <div>
                      <h3 className="font-medium text-white">{incident.title}</h3>
                      <p className="text-sm text-slate-400 mt-0.5">
                        {incident.service_affected ?? "Unknown service"} &middot;{" "}
                        {incident.environment} &middot;{" "}
                        {new Date(incident.created_at).toLocaleDateString()}
                      </p>
                    </div>
                  </div>
                  <div className="flex items-center gap-3">
                    <span className={`text-xs font-medium px-2.5 py-1 rounded-full ${SEVERITY_STYLES[incident.severity]}`}>
                      {incident.severity}
                    </span>
                    <span className="text-xs text-slate-400 bg-dark-2 px-2.5 py-1 rounded-full">
                      {STATUS_LABELS[incident.status]}
                    </span>
                  </div>
                </div>
              </button>
            ))}
          </div>

          {/* Pagination */}
          {data.total > data.page_size && (
            <div className="flex items-center justify-center gap-4 mt-6">
              <button
                onClick={() => setPage((p) => Math.max(1, p - 1))}
                disabled={page === 1}
                className="btn-secondary text-sm"
              >
                Previous
              </button>
              <span className="text-sm text-slate-400">
                Page {data.page} of {Math.ceil(data.total / data.page_size)}
              </span>
              <button
                onClick={() => setPage((p) => p + 1)}
                disabled={page >= Math.ceil(data.total / data.page_size)}
                className="btn-secondary text-sm"
              >
                Next
              </button>
            </div>
          )}
        </>
      )}

      {showCreate && <CreateIncidentModal onClose={() => setShowCreate(false)} />}
    </div>
  );
}

function CreateIncidentModal({ onClose }: { onClose: () => void }) {
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [severity, setSeverity] = useState<Severity>("SEV-2");
  const [service, setService] = useState("");
  const [environment, setEnvironment] = useState("production");

  const createMutation = useCreateIncident();
  const navigate = useNavigate();

  async function handleSubmit(e: FormEvent) {
    e.preventDefault();
    const result = await createMutation.mutateAsync({
      title,
      description: description || undefined,
      severity,
      service_affected: service || undefined,
      environment,
    });
    navigate(`/incidents/${result.id}`);
  }

  return (
    <div className="fixed inset-0 bg-black/60 flex items-center justify-center z-50 p-4" onClick={onClose}>
      <div className="bg-dark-1 border border-dark-2 rounded-xl w-full max-w-lg p-6" onClick={(e) => e.stopPropagation()}>
        <h2 className="text-xl font-semibold text-white mb-6">Create Incident</h2>
        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label htmlFor="title" className="block text-sm font-medium text-slate-400 mb-1.5">
              Title *
            </label>
            <input
              id="title"
              required
              className="input-field"
              placeholder="Payroll Export Failure"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
            />
          </div>

          <div>
            <label htmlFor="description" className="block text-sm font-medium text-slate-400 mb-1.5">
              Description
            </label>
            <textarea
              id="description"
              className="input-field min-h-[80px] resize-y"
              placeholder="Describe the incident..."
              value={description}
              onChange={(e) => setDescription(e.target.value)}
            />
          </div>

          <div className="grid grid-cols-2 gap-4">
            <div>
              <label htmlFor="severity" className="block text-sm font-medium text-slate-400 mb-1.5">
                Severity *
              </label>
              <select
                id="severity"
                className="input-field"
                value={severity}
                onChange={(e) => setSeverity(e.target.value as Severity)}
              >
                <option value="SEV-1">SEV-1 (Critical)</option>
                <option value="SEV-2">SEV-2 (High)</option>
                <option value="SEV-3">SEV-3 (Medium)</option>
                <option value="SEV-4">SEV-4 (Low)</option>
              </select>
            </div>

            <div>
              <label htmlFor="environment" className="block text-sm font-medium text-slate-400 mb-1.5">
                Environment
              </label>
              <select
                id="environment"
                className="input-field"
                value={environment}
                onChange={(e) => setEnvironment(e.target.value)}
              >
                <option value="production">Production</option>
                <option value="staging">Staging</option>
                <option value="development">Development</option>
              </select>
            </div>
          </div>

          <div>
            <label htmlFor="service" className="block text-sm font-medium text-slate-400 mb-1.5">
              Affected Service
            </label>
            <input
              id="service"
              className="input-field"
              placeholder="payroll-worker"
              value={service}
              onChange={(e) => setService(e.target.value)}
            />
          </div>

          {createMutation.isError && (
            <div className="bg-red-500/10 border border-red-500/20 text-red-400 text-sm rounded-lg px-4 py-2.5">
              Failed to create incident. Please try again.
            </div>
          )}

          <div className="flex justify-end gap-3 pt-2">
            <button type="button" onClick={onClose} className="btn-secondary">
              Cancel
            </button>
            <button type="submit" disabled={createMutation.isPending} className="btn-primary">
              {createMutation.isPending ? "Creating..." : "Create Incident"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
