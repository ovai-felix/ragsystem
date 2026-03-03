"use client";

import { useEffect, useState } from "react";
import { MorningReportResponse } from "@/lib/types";
import { getMorningReport } from "@/lib/after-hours-api";
import { AgentStepViewer } from "@/components/agent-step-viewer";
import { useActivity } from "@/lib/activity-context";

interface MorningReportProps {
  token: string;
}

export function MorningReport({ token }: MorningReportProps) {
  const [report, setReport] = useState<MorningReportResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [selectedDate, setSelectedDate] = useState(
    new Date().toISOString().split("T")[0]
  );
  const { addEvent } = useActivity();

  const fetchReport = async (date: string) => {
    setLoading(true);
    setError("");
    try {
      const data = await getMorningReport(token, date);
      setReport(data);
      // Push report steps to activity context
      if (data.steps) {
        for (const step of data.steps) {
          addEvent("after_hours", step);
        }
      }
    } catch (e: any) {
      setError(e.message || "Failed to load report");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchReport(selectedDate);
  }, [selectedDate, token]);

  return (
    <div className="space-y-6">
      {/* Date picker */}
      <div className="flex items-center gap-3">
        <label className="text-sm font-medium">Report Date:</label>
        <input
          type="date"
          value={selectedDate}
          onChange={(e) => setSelectedDate(e.target.value)}
          className="rounded-md border p-2 text-sm bg-background"
        />
      </div>

      {loading && (
        <div className="text-sm text-muted-foreground">Loading report...</div>
      )}

      {error && (
        <div className="rounded-md bg-destructive/10 p-3 text-sm text-destructive">
          {error}
        </div>
      )}

      {report && !loading && (
        <>
          {/* Stats cards */}
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            <StatCard label="Total Calls" value={report.total_calls} />
            <StatCard
              label="Resolved"
              value={report.resolved_count}
              color="text-green-600 dark:text-green-400"
            />
            <StatCard
              label="Captured"
              value={report.captured_count}
              color="text-blue-600 dark:text-blue-400"
            />
            <StatCard
              label="Escalated"
              value={report.escalated_count}
              color="text-red-600 dark:text-red-400"
            />
          </div>

          {/* Agent steps */}
          {report.steps && report.steps.length > 0 && (
            <AgentStepViewer steps={report.steps} isRunning={false} />
          )}

          {/* Highlights */}
          {report.highlights.length > 0 && (
            <div className="rounded-lg border p-4">
              <h3 className="text-sm font-semibold mb-2">Highlights</h3>
              <ul className="space-y-1">
                {report.highlights.map((h, i) => (
                  <li key={i} className="text-sm text-muted-foreground flex gap-2">
                    <span className="shrink-0">-</span>
                    <span>{h}</span>
                  </li>
                ))}
              </ul>
            </div>
          )}

          {/* Action items */}
          {report.action_items.length > 0 && (
            <div className="rounded-lg border border-amber-500/30 bg-amber-50 dark:bg-amber-950/20 p-4">
              <h3 className="text-sm font-semibold mb-2">Action Items</h3>
              <ul className="space-y-1">
                {report.action_items.map((item, i) => (
                  <li key={i} className="text-sm flex gap-2">
                    <input type="checkbox" className="mt-0.5 shrink-0" />
                    <span>{item}</span>
                  </li>
                ))}
              </ul>
            </div>
          )}

          {/* Call table */}
          {report.calls.length > 0 && (
            <div className="rounded-lg border overflow-hidden">
              <table className="w-full text-sm">
                <thead className="bg-muted/50">
                  <tr>
                    <th className="text-left p-3 font-medium">Time</th>
                    <th className="text-left p-3 font-medium">Intent</th>
                    <th className="text-left p-3 font-medium">Priority</th>
                    <th className="text-left p-3 font-medium">Summary</th>
                    <th className="text-left p-3 font-medium">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y">
                  {report.calls.map((call) => (
                    <tr key={call.call_id} className="hover:bg-muted/30">
                      <td className="p-3 text-muted-foreground whitespace-nowrap">
                        {new Date(call.timestamp).toLocaleTimeString()}
                      </td>
                      <td className="p-3 capitalize">{call.intent}</td>
                      <td className="p-3">
                        <span
                          className={`text-xs px-2 py-0.5 rounded-full font-medium ${
                            call.triage_priority === "urgent"
                              ? "bg-red-100 text-red-700 dark:bg-red-900 dark:text-red-300"
                              : call.triage_priority === "high"
                              ? "bg-amber-100 text-amber-700 dark:bg-amber-900 dark:text-amber-300"
                              : "bg-gray-100 text-gray-700 dark:bg-gray-800 dark:text-gray-300"
                          }`}
                        >
                          {call.triage_priority}
                        </span>
                      </td>
                      <td className="p-3 max-w-xs truncate">{call.summary}</td>
                      <td className="p-3">
                        {call.escalated ? (
                          <span className="text-xs text-red-600 dark:text-red-400 font-medium">
                            ESCALATED
                          </span>
                        ) : (
                          <span className="text-xs text-green-600 dark:text-green-400">
                            Handled
                          </span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {report.total_calls === 0 && (
            <div className="rounded-lg border p-8 text-center text-sm text-muted-foreground">
              No after-hours calls recorded for this date.
            </div>
          )}
        </>
      )}
    </div>
  );
}

function StatCard({
  label,
  value,
  color = "",
}: {
  label: string;
  value: number;
  color?: string;
}) {
  return (
    <div className="rounded-lg border p-4 text-center">
      <div className={`text-2xl font-bold ${color}`}>{value}</div>
      <div className="text-xs text-muted-foreground mt-1">{label}</div>
    </div>
  );
}
