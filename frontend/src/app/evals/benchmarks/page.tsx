"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/lib/auth-context";
import { Card } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { listBenchmarks, type Benchmark } from "@/lib/eval-api";

function StatusBadge({ status }: { status: string }) {
  const variant = status === "completed" ? "default" : status === "running" ? "secondary" : status === "failed" ? "destructive" : "outline";
  return <Badge variant={variant} className="text-xs">{status}</Badge>;
}

function ScoreDisplay({ score }: { score: number | null }) {
  if (score === null) return <span className="text-muted-foreground">--</span>;
  const color = score >= 0.7 ? "text-green-600" : score >= 0.4 ? "text-yellow-600" : "text-red-600";
  return <span className={`font-mono font-semibold ${color}`}>{score.toFixed(3)}</span>;
}

export default function BenchmarksPage() {
  const { token } = useAuth();
  const router = useRouter();
  const [benchmarks, setBenchmarks] = useState<Benchmark[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (token) listBenchmarks(token).then(setBenchmarks).finally(() => setLoading(false));
  }, [token]);

  if (loading) return <div className="text-muted-foreground">Loading benchmarks...</div>;

  return (
    <div className="max-w-4xl mx-auto space-y-4">
      <h2 className="text-xl font-semibold">Benchmarks</h2>
      <p className="text-sm text-muted-foreground">Run benchmarks from an eval set detail page.</p>

      {benchmarks.length === 0 ? (
        <p className="text-sm text-muted-foreground">No benchmarks yet. Create an eval set and run a benchmark.</p>
      ) : (
        <div className="space-y-2">
          {benchmarks.map((b) => (
            <Card
              key={b.id}
              className="p-4 flex items-center justify-between cursor-pointer hover:bg-muted/50 transition-colors"
              onClick={() => router.push(`/evals/benchmarks/${b.id}`)}
            >
              <div>
                <div className="flex items-center gap-2">
                  <span className="font-medium">{b.name || "Benchmark"}</span>
                  {b.is_agent && <Badge variant="outline" className="text-purple-600 border-purple-300 text-[10px] px-1 py-0">Agent</Badge>}
                </div>
                <div className="text-sm text-muted-foreground">
                  {b.completed_queries}/{b.total_queries} queries
                  {b.config && ` \u00b7 ${(b.config as Record<string,string>).llm_provider || ""}/${(b.config as Record<string,string>).llm_model || ""}`}
                </div>
                {b.is_agent && b.agent_metrics && Object.keys(b.agent_metrics).length > 0 && (
                  <div className="flex gap-1.5 mt-1">
                    {[
                      { key: "tool_accuracy", label: "Tools" },
                      { key: "trajectory_order", label: "Traj" },
                      { key: "trajectory_data_flow", label: "Flow" },
                    ].map(({ key, label }) => {
                      const v = b.agent_metrics[key];
                      if (v == null) return null;
                      const color = v >= 0.7 ? "bg-green-100 text-green-700" : v >= 0.4 ? "bg-yellow-100 text-yellow-700" : "bg-red-100 text-red-700";
                      return (
                        <span key={key} className={`inline-flex items-center gap-1 px-1.5 py-0.5 rounded text-[10px] font-medium ${color}`}>
                          <span className="opacity-70">{label}:</span>{(v * 100).toFixed(0)}%
                        </span>
                      );
                    })}
                  </div>
                )}
              </div>
              <div className="flex items-center gap-3">
                <ScoreDisplay score={b.score} />
                <StatusBadge status={b.status} />
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
