"use client";

import { useEffect, useRef } from "react";
import { cn } from "@/lib/utils";
import { useActivity } from "@/lib/activity-context";

const UC_BADGES: Record<string, { label: string; color: string }> = {
  query: { label: "UC1", color: "bg-blue-500" },
  transfer: { label: "UC2", color: "bg-purple-500" },
  campaign: { label: "UC3", color: "bg-amber-500" },
  intake: { label: "UC4", color: "bg-green-600" },
  after_hours: { label: "UC5", color: "bg-rose-500" },
};

const NODE_COLORS: Record<string, string> = {
  planner: "bg-blue-500",
  executor: "bg-amber-500",
  reflector: "bg-purple-500",
  synthesizer: "bg-green-500",
  classifier: "bg-green-600",
  interviewer: "bg-teal-500",
  eligibility: "bg-cyan-500",
  scheduler: "bg-emerald-500",
  greeting_intent: "bg-rose-500",
  triage: "bg-red-500",
  resolve: "bg-pink-500",
  capture: "bg-rose-400",
  escalate: "bg-red-600",
  reporting: "bg-rose-600",
};

export function ActivityLog() {
  const { events, clearEvents } = useActivity();
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [events.length]);

  return (
    <div className="flex flex-col h-full">
      <div className="flex items-center justify-between mb-3">
        <span className="text-sm text-muted-foreground">
          {events.length} event{events.length !== 1 ? "s" : ""}
        </span>
        {events.length > 0 && (
          <button
            onClick={clearEvents}
            className="text-xs text-muted-foreground hover:text-foreground"
          >
            Clear
          </button>
        )}
      </div>

      <div className="flex-1 overflow-auto rounded-lg border bg-muted/20 p-3 font-mono text-xs space-y-1">
        {events.length === 0 && (
          <p className="text-muted-foreground text-center py-8">
            No activity yet. Events from Agents, Intake, and After-Hours will appear here.
          </p>
        )}

        {events.map((entry) => {
          const badge = UC_BADGES[entry.use_case] || {
            label: entry.use_case,
            color: "bg-gray-500",
          };
          const dotColor = NODE_COLORS[entry.step.node] || "bg-gray-400";
          const ts = new Date(entry.timestamp).toLocaleTimeString();

          return (
            <div key={entry.id} className="flex items-start gap-2 py-0.5">
              <span className="text-muted-foreground shrink-0 w-[70px]">
                {ts}
              </span>
              <span
                className={cn(
                  "shrink-0 px-1.5 py-0.5 rounded text-white text-[10px] font-bold leading-none",
                  badge.color,
                )}
              >
                {badge.label}
              </span>
              <div
                className={cn("w-2.5 h-2.5 rounded-full shrink-0 mt-0.5", dotColor)}
              />
              <span className="font-medium text-foreground">
                {entry.step.node}
              </span>
              {entry.step.summary && (
                <span className="text-muted-foreground truncate">
                  {entry.step.summary}
                </span>
              )}
              {entry.step.latency_ms != null && entry.step.latency_ms > 0 && (
                <span className="text-muted-foreground shrink-0">
                  {entry.step.latency_ms.toFixed(0)}ms
                </span>
              )}
            </div>
          );
        })}
        <div ref={bottomRef} />
      </div>
    </div>
  );
}
