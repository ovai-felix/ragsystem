"use client";

interface CallResult {
  contact_id: string;
  call_id: string;
  status: string;
  duration_seconds: number;
  summary: string;
  next_action: string;
  crm_updated: boolean;
  timestamp: string;
}

interface CallLogTableProps {
  calls: CallResult[];
  loading?: boolean;
}

const statusColors: Record<string, string> = {
  completed: "bg-green-100 text-green-800 dark:bg-green-900 dark:text-green-300",
  no_answer: "bg-yellow-100 text-yellow-800 dark:bg-yellow-900 dark:text-yellow-300",
  voicemail: "bg-blue-100 text-blue-800 dark:bg-blue-900 dark:text-blue-300",
  failed: "bg-red-100 text-red-800 dark:bg-red-900 dark:text-red-300",
  pending_approval: "bg-purple-100 text-purple-800 dark:bg-purple-900 dark:text-purple-300",
};

export function CallLogTable({ calls, loading }: CallLogTableProps) {
  if (loading) {
    return (
      <div className="flex items-center justify-center py-12 text-muted-foreground">
        Loading call logs...
      </div>
    );
  }

  if (calls.length === 0) {
    return (
      <div className="flex items-center justify-center py-12 text-muted-foreground">
        No call records yet. Start a campaign to see results here.
      </div>
    );
  }

  return (
    <div className="overflow-x-auto">
      <table className="w-full text-sm">
        <thead>
          <tr className="border-b text-left text-muted-foreground">
            <th className="pb-2 pr-4 font-medium">Contact</th>
            <th className="pb-2 pr-4 font-medium">Status</th>
            <th className="pb-2 pr-4 font-medium">Duration</th>
            <th className="pb-2 pr-4 font-medium">Summary</th>
            <th className="pb-2 pr-4 font-medium">Next Action</th>
            <th className="pb-2 pr-4 font-medium">CRM</th>
            <th className="pb-2 font-medium">Time</th>
          </tr>
        </thead>
        <tbody>
          {calls.map((call, i) => (
            <tr key={call.call_id || `${call.contact_id}-${i}`} className="border-b last:border-0">
              <td className="py-2 pr-4 font-mono text-xs">{call.contact_id}</td>
              <td className="py-2 pr-4">
                <span
                  className={`inline-block rounded-full px-2 py-0.5 text-xs font-medium ${
                    statusColors[call.status] || "bg-gray-100 text-gray-800 dark:bg-gray-800 dark:text-gray-300"
                  }`}
                >
                  {call.status}
                </span>
              </td>
              <td className="py-2 pr-4 tabular-nums">
                {call.duration_seconds > 0 ? `${Math.round(call.duration_seconds)}s` : "—"}
              </td>
              <td className="py-2 pr-4 max-w-xs truncate">{call.summary || "—"}</td>
              <td className="py-2 pr-4 text-xs">{call.next_action || "—"}</td>
              <td className="py-2 pr-4">
                {call.crm_updated ? (
                  <span className="text-green-600 dark:text-green-400">Yes</span>
                ) : (
                  <span className="text-muted-foreground">No</span>
                )}
              </td>
              <td className="py-2 text-xs text-muted-foreground whitespace-nowrap">
                {call.timestamp ? new Date(call.timestamp).toLocaleString() : "—"}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
