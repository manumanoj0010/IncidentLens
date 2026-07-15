import type { TimelineEvent } from "@/types";

const SEVERITY_COLORS: Record<string, string> = {
  DEBUG: "bg-slate-500",
  INFO: "bg-blue-500",
  WARN: "bg-yellow-500",
  ERROR: "bg-red-500",
  FATAL: "bg-red-700",
};

interface TimelineViewProps {
  events: TimelineEvent[];
  compact?: boolean;
}

export function TimelineView({ events, compact = false }: TimelineViewProps) {
  return (
    <div className="relative">
      {/* Vertical line */}
      <div className="absolute left-[19px] top-2 bottom-2 w-px bg-dark-2" />

      <div className={compact ? "space-y-2" : "space-y-3"}>
        {events.map((event) => (
          <TimelineItem key={event.id} event={event} compact={compact} />
        ))}
      </div>
    </div>
  );
}

function TimelineItem({ event, compact }: { event: TimelineEvent; compact: boolean }) {
  const dotColor = event.severity
    ? SEVERITY_COLORS[event.severity] ?? "bg-slate-500"
    : "bg-slate-600";

  const time = new Date(event.timestamp).toLocaleTimeString([], {
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
  });

  return (
    <div className="relative flex items-start gap-4 pl-10">
      {/* Dot */}
      <div
        className={`absolute left-[15px] top-2 h-[10px] w-[10px] rounded-full ring-2 ring-dark-0 ${dotColor}`}
      />

      <div
        className={`flex-1 ${compact ? "py-1" : "bg-dark-1 border border-dark-2 rounded-lg px-4 py-3"}`}
      >
        <div className="flex items-start justify-between gap-4">
          <div className="flex-1 min-w-0">
            <p className={`text-slate-200 ${compact ? "text-xs" : "text-sm"} break-words`}>
              {event.message}
            </p>
            {!compact && (
              <div className="flex flex-wrap items-center gap-3 mt-1.5">
                {event.service && (
                  <span className="text-xs text-brand-400 bg-brand-500/10 px-2 py-0.5 rounded">
                    {event.service}
                  </span>
                )}
                {event.severity && (
                  <span className="text-xs text-slate-400">
                    {event.severity}
                  </span>
                )}
                {event.host && (
                  <span className="text-xs text-slate-500">
                    {event.host}
                  </span>
                )}
                {event.trace_id && (
                  <span className="text-xs text-slate-600 font-mono truncate max-w-[120px]">
                    {event.trace_id}
                  </span>
                )}
              </div>
            )}
          </div>
          <span className="text-xs text-slate-500 whitespace-nowrap font-mono">
            {time}
          </span>
        </div>
      </div>
    </div>
  );
}
