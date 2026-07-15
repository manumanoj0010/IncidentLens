import { useState } from "react";
import { useParams, useNavigate } from "react-router-dom";
import { ArrowLeft, FileText, Download, RefreshCw } from "lucide-react";
import { useIncident } from "@/hooks/useIncidents";
import { useReports, useGenerateReport } from "@/hooks/useReports";

export function ReportPage() {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const { data: incident } = useIncident(id);
  const { data: reportsData, isLoading } = useReports(id);
  const generateMutation = useGenerateReport(id ?? "");
  const [selectedReportIdx, setSelectedReportIdx] = useState(0);

  if (!incident) {
    return <div className="text-slate-400 text-center py-12">Loading...</div>;
  }

  const reports = reportsData?.items ?? [];
  const currentReport = reports[selectedReportIdx];

  return (
    <div>
      {/* Header */}
      <div className="mb-6">
        <button
          onClick={() => navigate(`/incidents/${id}`)}
          className="flex items-center gap-2 text-sm text-slate-400 hover:text-slate-200 mb-4 transition-colors"
        >
          <ArrowLeft className="h-4 w-4" />
          Back to Incident
        </button>

        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-2xl font-bold text-white">Incident Report</h1>
            <p className="text-slate-400 mt-1">{incident.title}</p>
          </div>
          <div className="flex items-center gap-3">
            {currentReport && (
              <button
                onClick={() => {
                  const blob = new Blob([currentReport.full_markdown], {
                    type: "text/markdown",
                  });
                  const url = URL.createObjectURL(blob);
                  const a = document.createElement("a");
                  a.href = url;
                  a.download = `incident-report-${incident.title.slice(0, 30).replace(/\s+/g, "-")}.md`;
                  a.click();
                  URL.revokeObjectURL(url);
                }}
                className="btn-secondary flex items-center gap-2"
              >
                <Download className="h-4 w-4" />
                Export
              </button>
            )}
            <button
              onClick={() => generateMutation.mutate()}
              disabled={generateMutation.isPending}
              className="btn-primary flex items-center gap-2"
            >
              <RefreshCw className={`h-4 w-4 ${generateMutation.isPending ? "animate-spin" : ""}`} />
              {generateMutation.isPending ? "Generating..." : reports.length ? "Regenerate" : "Generate Report"}
            </button>
          </div>
        </div>
      </div>

      {/* Report version selector */}
      {reports.length > 1 && (
        <div className="flex items-center gap-2 mb-6">
          <span className="text-sm text-slate-500">Version:</span>
          {reports.map((r, i) => (
            <button
              key={r.id}
              onClick={() => setSelectedReportIdx(i)}
              className={`text-xs px-3 py-1 rounded-full border transition-colors ${
                i === selectedReportIdx
                  ? "border-brand-500/30 bg-brand-600/10 text-brand-400"
                  : "border-dark-2 text-slate-400 hover:text-slate-200"
              }`}
            >
              {new Date(r.created_at).toLocaleString()}
            </button>
          ))}
        </div>
      )}

      {/* Report content */}
      {isLoading ? (
        <div className="text-slate-400 text-center py-12">Loading reports...</div>
      ) : !currentReport ? (
        <div className="card">
          <div className="flex flex-col items-center py-16 text-center">
            <FileText className="h-16 w-16 text-slate-600 mb-4" />
            <p className="text-slate-400 text-lg mb-2">No report generated yet</p>
            <p className="text-slate-500 text-sm mb-6">
              Generate a postmortem report based on evidence, timeline, and hypotheses.
            </p>
            <button
              onClick={() => generateMutation.mutate()}
              disabled={generateMutation.isPending}
              className="btn-primary"
            >
              {generateMutation.isPending ? "Generating..." : "Generate Report"}
            </button>
          </div>
        </div>
      ) : (
        <div className="space-y-6">
          <ReportSection title="Executive Summary" content={currentReport.executive_summary} />
          <ReportSection title="Timeline" content={currentReport.timeline_summary} />
          <ReportSection title="Impact" content={currentReport.impact} />
          <ReportSection title="Root Cause" content={currentReport.root_cause} highlight />
          <ReportSection title="Supporting Evidence" content={currentReport.supporting_evidence} />
          <ReportSection title="Resolution" content={currentReport.resolution} />
          <ReportSection title="Preventive Actions" content={currentReport.preventive_actions} />
          <ReportSection title="Lessons Learned" content={currentReport.lessons_learned} />
        </div>
      )}
    </div>
  );
}

function ReportSection({
  title,
  content,
  highlight = false,
}: {
  title: string;
  content: string;
  highlight?: boolean;
}) {
  return (
    <div className={`card ${highlight ? "border-brand-500/20" : ""}`}>
      <h2 className="text-lg font-semibold text-white mb-3">{title}</h2>
      <div className="text-sm text-slate-300 whitespace-pre-wrap leading-relaxed">
        {content}
      </div>
    </div>
  );
}
