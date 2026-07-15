import { useState } from "react";
import { Clock, Filter } from "lucide-react";
import { useIncidents } from "@/hooks/useIncidents";
import { useEvents, useEventServices } from "@/hooks/useEvents";
import { TimelineView } from "@/components/timeline/TimelineView";

export function TimelinePage() {
  const [selectedIncident, setSelectedIncident] = useState("");
  const [severityFilter, setSeverityFilter] = useState("");
  const [serviceFilter, setServiceFilter] = useState("");

  const { data: incidentsData } = useIncidents({ page: 1, page_size: 50 });
  const { data: eventsData, isLoading } = useEvents(
    selectedIncident || undefined,
    {
      severity: severityFilter || undefined,
      service: serviceFilter || undefined,
      limit: 200,
    },
  );
  const { data: services } = useEventServices(selectedIncident || undefined);

  return (
    <div>
      <div className="mb-6">
        <h1 className="text-2xl font-bold text-white">Timeline</h1>
        <p className="text-slate-400 mt-1">
          Chronological view of incident events
        </p>
      </div>

      {/* Filters */}
      <div className="flex flex-wrap items-end gap-4 mb-6">
        <div className="min-w-[240px]">
          <label htmlFor="incident-select" className="block text-sm font-medium text-slate-400 mb-1.5">
            Incident
          </label>
          <select
            id="incident-select"
            className="input-field"
            value={selectedIncident}
            onChange={(e) => {
              setSelectedIncident(e.target.value);
              setServiceFilter("");
            }}
          >
            <option value="">Select an incident...</option>
            {incidentsData?.items.map((inc) => (
              <option key={inc.id} value={inc.id}>
                [{inc.severity}] {inc.title}
              </option>
            ))}
          </select>
        </div>

        {selectedIncident && (
          <>
            <div>
              <label htmlFor="severity-filter" className="block text-sm font-medium text-slate-400 mb-1.5">
                Severity
              </label>
              <select
                id="severity-filter"
                className="input-field"
                value={severityFilter}
                onChange={(e) => setSeverityFilter(e.target.value)}
              >
                <option value="">All</option>
                <option value="DEBUG">Debug</option>
                <option value="INFO">Info</option>
                <option value="WARN">Warn</option>
                <option value="ERROR">Error</option>
                <option value="FATAL">Fatal</option>
              </select>
            </div>

            <div>
              <label htmlFor="service-filter" className="block text-sm font-medium text-slate-400 mb-1.5">
                Service
              </label>
              <select
                id="service-filter"
                className="input-field"
                value={serviceFilter}
                onChange={(e) => setServiceFilter(e.target.value)}
              >
                <option value="">All</option>
                {services?.map((svc) => (
                  <option key={svc} value={svc}>
                    {svc}
                  </option>
                ))}
              </select>
            </div>
          </>
        )}
      </div>

      {/* Timeline Content */}
      {!selectedIncident ? (
        <div className="card">
          <div className="flex flex-col items-center py-12 text-center">
            <Filter className="h-10 w-10 text-slate-600 mb-4" />
            <p className="text-slate-400">Select an incident to view its timeline</p>
          </div>
        </div>
      ) : isLoading ? (
        <div className="text-slate-400 text-center py-12">Loading events...</div>
      ) : !eventsData || eventsData.items.length === 0 ? (
        <div className="card">
          <div className="flex flex-col items-center py-12 text-center">
            <Clock className="h-10 w-10 text-slate-600 mb-4" />
            <p className="text-slate-400">No events found</p>
            <p className="text-slate-500 text-sm mt-1">
              Upload log files to populate the timeline
            </p>
          </div>
        </div>
      ) : (
        <div>
          <p className="text-sm text-slate-500 mb-4">
            {eventsData.total} events
          </p>
          <TimelineView events={eventsData.items} />
        </div>
      )}
    </div>
  );
}
