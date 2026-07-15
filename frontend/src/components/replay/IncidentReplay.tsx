import { useState, useEffect, useCallback, useRef } from "react";
import { Play, Pause, RotateCcw, FastForward } from "lucide-react";
import type { TimelineEvent } from "@/types";

const SEVERITY_COLORS: Record<string, string> = {
  DEBUG: "bg-slate-500",
  INFO: "bg-blue-500",
  WARN: "bg-yellow-500",
  ERROR: "bg-red-500",
  FATAL: "bg-red-700",
};

const SEVERITY_ICONS: Record<string, string> = {
  INFO: "✅",
  WARN: "🚨",
  ERROR: "❌",
  FATAL: "💥",
};

interface IncidentReplayProps {
  events: TimelineEvent[];
}

export function IncidentReplay({ events }: IncidentReplayProps) {
  const [currentIndex, setCurrentIndex] = useState(-1);
  const [isPlaying, setIsPlaying] = useState(false);
  const [speed, setSpeed] = useState(1); // 1 = normal, 2 = fast
  const timerRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  const visibleEvents = events.slice(0, currentIndex + 1);
  const isComplete = currentIndex >= events.length - 1;

  const playNext = useCallback(() => {
    setCurrentIndex((prev) => {
      if (prev >= events.length - 1) {
        setIsPlaying(false);
        return prev;
      }
      return prev + 1;
    });
  }, [events.length]);

  useEffect(() => {
    if (isPlaying && !isComplete) {
      const delay = speed === 2 ? 400 : 800;
      timerRef.current = setTimeout(playNext, delay);
    }
    return () => {
      if (timerRef.current) clearTimeout(timerRef.current);
    };
  }, [isPlaying, currentIndex, isComplete, playNext, speed]);

  function handlePlay() {
    if (isComplete) {
      setCurrentIndex(-1);
      setTimeout(() => setIsPlaying(true), 100);
    } else {
      setIsPlaying(true);
    }
  }

  function handlePause() {
    setIsPlaying(false);
  }

  function handleReset() {
    setIsPlaying(false);
    setCurrentIndex(-1);
  }

  function toggleSpeed() {
    setSpeed((s) => (s === 1 ? 2 : 1));
  }

  return (
    <div className="card">
      <div className="flex items-center justify-between mb-4">
        <h2 className="text-lg font-semibold text-white flex items-center gap-2">
          <Play className="h-5 w-5 text-brand-500" />
          Incident Replay
        </h2>

        <div className="flex items-center gap-2">
          <button
            onClick={toggleSpeed}
            className={`text-xs px-2.5 py-1 rounded border transition-colors ${
              speed === 2
                ? "border-brand-500/30 text-brand-400 bg-brand-600/10"
                : "border-dark-2 text-slate-400 hover:text-slate-200"
            }`}
          >
            <FastForward className="h-3.5 w-3.5 inline mr-1" />
            {speed}x
          </button>
          <button
            onClick={handleReset}
            className="text-slate-500 hover:text-slate-300 p-1.5 transition-colors"
            aria-label="Reset"
          >
            <RotateCcw className="h-4 w-4" />
          </button>
          {isPlaying ? (
            <button onClick={handlePause} className="btn-primary px-3 py-1.5 text-sm">
              <Pause className="h-4 w-4" />
            </button>
          ) : (
            <button onClick={handlePlay} className="btn-primary px-3 py-1.5 text-sm">
              <Play className="h-4 w-4" />
            </button>
          )}
        </div>
      </div>

      {/* Progress bar */}
      <div className="w-full bg-dark-2 rounded-full h-1.5 mb-6">
        <div
          className="bg-brand-500 h-1.5 rounded-full transition-all duration-300"
          style={{ width: `${events.length > 0 ? ((currentIndex + 1) / events.length) * 100 : 0}%` }}
        />
      </div>

      {/* Replay timeline */}
      <div className="space-y-0 min-h-[200px] max-h-[500px] overflow-y-auto pr-2">
        {currentIndex === -1 && (
          <div className="text-center py-12 text-slate-500">
            <p className="text-lg mb-2">Press play to replay the incident</p>
            <p className="text-sm">{events.length} events will animate chronologically</p>
          </div>
        )}

        {visibleEvents.map((event, i) => {
          const isLatest = i === currentIndex;
          const icon = SEVERITY_ICONS[event.severity ?? "INFO"] ?? "•";
          const dotColor = event.severity
            ? SEVERITY_COLORS[event.severity] ?? "bg-slate-500"
            : "bg-slate-600";
          const time = new Date(event.timestamp).toLocaleTimeString([], {
            hour: "2-digit",
            minute: "2-digit",
            second: "2-digit",
          });

          return (
            <div
              key={event.id}
              className={`relative flex items-start gap-4 pl-8 py-2 transition-all duration-300 ${
                isLatest
                  ? "bg-brand-600/5 border-l-2 border-brand-500 -ml-px rounded-r-lg"
                  : "opacity-70"
              }`}
            >
              {/* Connector line */}
              {i < visibleEvents.length - 1 && (
                <div className="absolute left-[13px] top-6 bottom-0 w-px bg-dark-2" />
              )}

              {/* Dot */}
              <div
                className={`absolute left-[9px] top-2.5 h-[10px] w-[10px] rounded-full ${dotColor} ${
                  isLatest ? "ring-2 ring-brand-500/50 scale-125" : ""
                } transition-all duration-300`}
              />

              {/* Content */}
              <div className="flex-1 min-w-0">
                <div className="flex items-center gap-2">
                  <span className="text-xs font-mono text-slate-500">{time}</span>
                  <span className="text-sm">{icon}</span>
                  {event.service && (
                    <span className="text-xs text-brand-400 bg-brand-500/10 px-1.5 py-0.5 rounded">
                      {event.service}
                    </span>
                  )}
                </div>
                <p className={`text-sm mt-0.5 ${isLatest ? "text-white font-medium" : "text-slate-400"}`}>
                  {event.message}
                </p>
              </div>
            </div>
          );
        })}

        {isComplete && visibleEvents.length > 0 && (
          <div className="relative flex items-start gap-4 pl-8 py-3 mt-2">
            <div className="absolute left-[9px] top-3 h-[10px] w-[10px] rounded-full bg-brand-500 ring-2 ring-brand-500/30" />
            <div className="text-sm text-brand-400 font-medium">
              🤖 Incident replay complete — {events.length} events
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
