"use client";

import { useEffect, useState } from "react";
import { useAuth } from "@/lib/auth-context";
import { Card } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { getScorecard, type ScorecardRow } from "@/lib/eval-api";

export default function ScorecardPage() {
  const { token } = useAuth();
  const [rows, setRows] = useState<ScorecardRow[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (token) getScorecard(token).then(setRows).finally(() => setLoading(false));
  }, [token]);

  if (loading) return <div className="text-muted-foreground">Loading scorecard...</div>;

  // Collect all config labels across all rows
  const allLabels = new Set<string>();
  rows.forEach((r) => Object.keys(r.cells).forEach((k) => allLabels.add(k)));
  const labels = Array.from(allLabels).sort();

  if (rows.length === 0 || labels.length === 0) {
    return (
      <div className="max-w-4xl mx-auto space-y-4">
        <h2 className="text-xl font-semibold">Release Scorecard</h2>
        <p className="text-sm text-muted-foreground">No completed benchmarks yet. Run benchmarks to populate the scorecard.</p>
      </div>
    );
  }

  return (
    <div className="max-w-6xl mx-auto space-y-4">
      <h2 className="text-xl font-semibold">Release Scorecard</h2>

      <div className="overflow-x-auto">
        <table className="w-full text-sm border-collapse">
          <thead>
            <tr className="border-b">
              <th className="text-left py-2 px-3">Eval Set</th>
              {labels.map((label) => (
                <th key={label} className="text-center py-2 px-3">{label}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr key={row.eval_set.id} className="border-b hover:bg-muted/50">
                <td className="py-2 px-3 font-medium">{row.eval_set.name}</td>
                {labels.map((label) => {
                  const cell = row.cells[label];
                  if (!cell || cell.status === "not_run") {
                    return <td key={label} className="text-center py-2 px-3 text-muted-foreground">--</td>;
                  }
                  return (
                    <td key={label} className="text-center py-2 px-3">
                      <Badge variant={cell.passed ? "default" : "destructive"} className="text-xs">
                        {cell.passed ? "PASS" : "FAIL"} {cell.score != null ? cell.score.toFixed(2) : ""}
                      </Badge>
                    </td>
                  );
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
