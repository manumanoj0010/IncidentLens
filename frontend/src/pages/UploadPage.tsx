import { useState, useCallback, type DragEvent } from "react";
import { Upload, FileText, CheckCircle2, AlertCircle, X } from "lucide-react";
import { useIncidents } from "@/hooks/useIncidents";
import { useUploadSource } from "@/hooks/useSources";
import type { SourceType } from "@/types";

const SOURCE_TYPE_OPTIONS: { value: SourceType; label: string }[] = [
  { value: "application_log", label: "Application Log" },
  { value: "worker_log", label: "Worker Log" },
  { value: "alert", label: "Alert" },
  { value: "deployment", label: "Deployment" },
  { value: "runbook", label: "Runbook" },
  { value: "architecture_doc", label: "Architecture Doc" },
  { value: "incident_report", label: "Incident Report" },
];

interface QueuedFile {
  id: string;
  file: File;
  sourceType: SourceType;
  status: "pending" | "uploading" | "done" | "error";
  error?: string;
}

export function UploadPage() {
  const [selectedIncident, setSelectedIncident] = useState("");
  const [sourceType, setSourceType] = useState<SourceType>("application_log");
  const [queue, setQueue] = useState<QueuedFile[]>([]);
  const [isDragging, setIsDragging] = useState(false);

  const { data: incidentsData } = useIncidents({ page: 1, page_size: 50 });
  const uploadMutation = useUploadSource(selectedIncident);

  const addFiles = useCallback(
    (files: FileList | File[]) => {
      const newItems: QueuedFile[] = Array.from(files).map((file) => ({
        id: crypto.randomUUID(),
        file,
        sourceType,
        status: "pending" as const,
      }));
      setQueue((prev) => [...prev, ...newItems]);
    },
    [sourceType],
  );

  function handleDrop(e: DragEvent) {
    e.preventDefault();
    setIsDragging(false);
    if (e.dataTransfer.files.length > 0) {
      addFiles(e.dataTransfer.files);
    }
  }

  function handleDragOver(e: DragEvent) {
    e.preventDefault();
    setIsDragging(true);
  }

  function removeFromQueue(id: string) {
    setQueue((prev) => prev.filter((item) => item.id !== id));
  }

  async function uploadAll() {
    if (!selectedIncident) return;

    for (const item of queue) {
      if (item.status !== "pending") continue;

      setQueue((prev) =>
        prev.map((q) => (q.id === item.id ? { ...q, status: "uploading" } : q)),
      );

      try {
        await uploadMutation.mutateAsync({
          file: item.file,
          sourceType: item.sourceType,
        });
        setQueue((prev) =>
          prev.map((q) => (q.id === item.id ? { ...q, status: "done" } : q)),
        );
      } catch (err) {
        const message = err instanceof Error ? err.message : "Upload failed";
        setQueue((prev) =>
          prev.map((q) =>
            q.id === item.id ? { ...q, status: "error", error: message } : q,
          ),
        );
      }
    }
  }

  const pendingCount = queue.filter((q) => q.status === "pending").length;

  return (
    <div>
      <h1 className="text-2xl font-bold text-white mb-2">Upload Evidence</h1>
      <p className="text-slate-400 mb-8">
        Upload logs, runbooks, and documentation for analysis
      </p>

      {/* Configuration */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mb-6">
        <div>
          <label htmlFor="incident" className="block text-sm font-medium text-slate-400 mb-1.5">
            Target Incident *
          </label>
          <select
            id="incident"
            className="input-field"
            value={selectedIncident}
            onChange={(e) => setSelectedIncident(e.target.value)}
          >
            <option value="">Select an incident...</option>
            {incidentsData?.items.map((inc) => (
              <option key={inc.id} value={inc.id}>
                [{inc.severity}] {inc.title}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label htmlFor="sourceType" className="block text-sm font-medium text-slate-400 mb-1.5">
            Source Type
          </label>
          <select
            id="sourceType"
            className="input-field"
            value={sourceType}
            onChange={(e) => setSourceType(e.target.value as SourceType)}
          >
            {SOURCE_TYPE_OPTIONS.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>
        </div>
      </div>

      {/* Drop Zone */}
      <div
        onDrop={handleDrop}
        onDragOver={handleDragOver}
        onDragLeave={() => setIsDragging(false)}
        className={`border-2 border-dashed rounded-xl p-12 text-center transition-colors ${
          isDragging
            ? "border-brand-500 bg-brand-500/5"
            : "border-dark-2 hover:border-dark-3"
        }`}
      >
        <Upload className="h-10 w-10 text-slate-500 mx-auto mb-4" />
        <p className="text-slate-300 font-medium mb-2">
          Drag & drop files here
        </p>
        <p className="text-slate-500 text-sm mb-4">
          Supports .log, .txt, .json, .csv, .md, .pdf (max 50MB)
        </p>
        <label className="btn-secondary cursor-pointer inline-block">
          Browse Files
          <input
            type="file"
            multiple
            accept=".log,.txt,.json,.csv,.md,.pdf"
            className="hidden"
            onChange={(e) => {
              if (e.target.files) addFiles(e.target.files);
              e.target.value = "";
            }}
          />
        </label>
      </div>

      {/* File Queue */}
      {queue.length > 0 && (
        <div className="mt-6">
          <div className="flex items-center justify-between mb-3">
            <h3 className="text-sm font-medium text-slate-300">
              Files ({queue.length})
            </h3>
            {pendingCount > 0 && (
              <button
                onClick={uploadAll}
                disabled={!selectedIncident}
                className="btn-primary text-sm"
              >
                Upload {pendingCount} File{pendingCount > 1 ? "s" : ""}
              </button>
            )}
          </div>

          <div className="space-y-2">
            {queue.map((item) => (
              <div
                key={item.id}
                className="flex items-center justify-between bg-dark-1 border border-dark-2 rounded-lg px-4 py-3"
              >
                <div className="flex items-center gap-3">
                  <FileStatusIcon status={item.status} />
                  <div>
                    <p className="text-sm text-slate-200">{item.file.name}</p>
                    <p className="text-xs text-slate-500">
                      {formatSize(item.file.size)} &middot;{" "}
                      {SOURCE_TYPE_OPTIONS.find((o) => o.value === item.sourceType)?.label}
                    </p>
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  {item.error && (
                    <span className="text-xs text-red-400">{item.error}</span>
                  )}
                  {item.status === "pending" && (
                    <button
                      onClick={() => removeFromQueue(item.id)}
                      className="text-slate-500 hover:text-slate-300"
                    >
                      <X className="h-4 w-4" />
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

function FileStatusIcon({ status }: { status: QueuedFile["status"] }) {
  switch (status) {
    case "done":
      return <CheckCircle2 className="h-5 w-5 text-green-400" />;
    case "error":
      return <AlertCircle className="h-5 w-5 text-red-400" />;
    case "uploading":
      return (
        <div className="h-5 w-5 border-2 border-brand-500 border-t-transparent rounded-full animate-spin" />
      );
    default:
      return <FileText className="h-5 w-5 text-slate-500" />;
  }
}

function formatSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}
