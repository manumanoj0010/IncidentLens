import { useNavigate } from "react-router-dom";
import { AlertTriangle, Clock, Activity, Shield } from "lucide-react";
import { useDashboard } from "@/hooks/useIncidents";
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

export function DashboardPage() {
  const { data, isLoading } = useDashboard();
  const navigate = useNavigate();

  return (
    <div>
      <div className="mb-8">
        <h1 className="text-2xl font-bold text-white">Dashboard</h1>
        <p className="text-slate-400 mt-1">Production incident overview</p>
      </div>

      {/* Stats */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4 mb-8">
        <StatCard
          icon={AlertTriangle}
          label="Open Incidents"
          value={isLoading ? "—" : String(data?.stats.open_incidents ?? 0)}
          color="text-red-400"
          bgColor="bg-red-500/10"
        />
        <StatCard
          icon={Clock}
          label="Investigating"
          value={isLoading ? "—" : String(data?.stats.investigating ?? 0)}
          color="text-orange-400"
          bgColor="bg-orange-500/10"
        />
        <StatCard
          icon={Activity}
          label="Monitoring"
          value={isLoading ? "—" : String(data?.stats.monitoring ?? 0)}
          color="text-yellow-400"
          bgColor="bg-yellow-500/10"
        />
        <StatCard
          icon={Shield}
          label="Resolved (30d)"
          value={isLoading ? "—" : String(data?.stats.resolved_30d ?? 0)}
          color="text-green-400"
          bgColor="bg-green-500/10"
        />
      </div>

      {/* Recent Incidents */}
      <div className="card">
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-lg font-semibold text-white">Recent Incidents</h2>
          <button
            onClick={() => navigate("/incidents")}
            className="text-sm text-brand-400 hover:text-brand-300 transition-colors"
          >
            View All
          </button>
        </div>

        {isLoading ? (
          <div className="text-slate-500 text-sm py-8 text-center">Loading...</div>
        ) : !data || data.recent_incidents.length === 0 ? (
          <div className="text-slate-500 text-sm py-8 text-center">
            No incidents yet. Create one to get started.
          </div>
        ) : (
          <div className="space-y-2">
            {data.recent_incidents.map((incident) => (
              <button
                key={incident.id}
                onClick={() => navigate(`/incidents/${incident.id}`)}
                className="w-full flex items-center justify-between px-4 py-3 rounded-lg hover:bg-dark-2 transition-colors text-left"
              >
                <div className="flex items-center gap-3">
                  <AlertTriangle className="h-4 w-4 text-slate-500" />
                  <div>
                    <p className="text-sm font-medium text-slate-200">{incident.title}</p>
                    <p className="text-xs text-slate-500">
                      {incident.service_affected ?? "Unknown"} &middot;{" "}
                      {new Date(incident.created_at).toLocaleDateString()}
                    </p>
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  <span className={`text-xs font-medium px-2 py-0.5 rounded-full ${SEVERITY_STYLES[incident.severity]}`}>
                    {incident.severity}
                  </span>
                  <span className="text-xs text-slate-500">
                    {STATUS_LABELS[incident.status]}
                  </span>
                </div>
              </button>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

function StatCard({
  icon: Icon,
  label,
  value,
  color,
  bgColor,
}: {
  icon: typeof AlertTriangle;
  label: string;
  value: string;
  color: string;
  bgColor: string;
}) {
  return (
    <div className="card flex items-center gap-4">
      <div className={`${bgColor} rounded-lg p-3`}>
        <Icon className={`h-6 w-6 ${color}`} />
      </div>
      <div>
        <p className="text-2xl font-bold text-white">{value}</p>
        <p className="text-sm text-slate-400">{label}</p>
      </div>
    </div>
  );
}
