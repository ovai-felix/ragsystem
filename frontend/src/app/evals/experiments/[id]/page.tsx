"use client";

import { useEffect, useState, useCallback } from "react";
import { useParams } from "next/navigation";
import { useAuth } from "@/lib/auth-context";
import { Card } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { getExperiment, cancelExperiment, type ExperimentDetail } from "@/lib/eval-api";
import { WinRatePieChart } from "@/app/evals/components/WinRatePieChart";
import { XCircle } from "lucide-react";

export default function ExperimentDetailPage() {
  const { id } = useParams<{ id: string }>();
  const { token } = useAuth();
  const [exp, setExp] = useState<ExperimentDetail | null>(null);
  const [loading, setLoading] = useState(true);

  const load = useCallback(() => {
    if (token && id) getExperiment(token, id).then(setExp).finally(() => setLoading(false));
  }, [token, id]);

  useEffect(load, [load]);

  // Poll while running
  useEffect(() => {
    if (!exp || (exp.status !== "running" && exp.status !== "pending")) return;
    const interval = setInterval(load, 3000);
    return () => clearInterval(interval);
  }, [exp, load]);

  const handleCancel = async () => {
    if (!token || !id) return;
    await cancelExperiment(token, id);
    load();
  };

  if (loading) return <div className="text-muted-foreground">Loading experiment...</div>;
  if (!exp) return <div className="text-destructive">Experiment not found</div>;

  const summary = exp.summary;
  const isRunning = exp.status === "running" || exp.status === "pending";

  const recLabel = summary?.recommendation === "adopt_b"
    ? "Adopt Config B"
    : summary?.recommendation === "keep_a"
    ? "Keep Config A"
    : "Inconclusive";
  const recBorder = summary?.recommendation === "adopt_b"
    ? "border-green-500"
    : summary?.recommendation === "keep_a"
    ? "border-blue-500"
    : "border-yellow-500";
  const recText = summary?.recommendation === "adopt_b"
    ? "text-green-600"
    : summary?.recommendation === "keep_a"
    ? "text-blue-600"
    : "text-yellow-600";

  return (
    <div className="max-w-5xl mx-auto space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-xl font-semibold">{exp.name || "Experiment"}</h2>
          <div className="flex items-center gap-2 mt-1">
            <Badge variant={exp.status === "completed" ? "default" : exp.status === "failed" ? "destructive" : "secondary"}>
              {exp.status}
            </Badge>
            {exp.significant !== null && (
              <Badge variant={exp.significant ? "default" : "outline"}>
                {exp.significant ? "Significant" : "Not Significant"}
              </Badge>
            )}
            {exp.p_value != null && (
              <span className="text-xs text-muted-foreground">p={exp.p_value.toFixed(4)}</span>
            )}
            {exp.effect_size != null && (
              <span className="text-xs text-muted-foreground">d={exp.effect_size.toFixed(3)}</span>
            )}
          </div>
        </div>
        {isRunning && (
          <Button size="sm" variant="destructive" onClick={handleCancel}>
            <XCircle className="h-4 w-4 mr-1" /> Cancel
          </Button>
        )}
      </div>

      {/* Config labels */}
      <div className="grid grid-cols-2 gap-4">
        <Card className="p-3">
          <h4 className="text-xs font-semibold text-muted-foreground mb-1">Config A (Baseline)</h4>
          <div className="text-sm">
            {(exp.config_a as Record<string, string>).llm_provider}/{(exp.config_a as Record<string, string>).llm_model}
            {" \u00b7 "}
            {(exp.config_a as Record<string, string>).retrieval_mode}
            {" \u00b7 k={"}
            {String((exp.config_a as Record<string, unknown>).top_k)}
            {"}"}
          </div>
        </Card>
        <Card className="p-3">
          <h4 className="text-xs font-semibold text-muted-foreground mb-1">Config B (Challenger)</h4>
          <div className="text-sm">
            {(exp.config_b as Record<string, string>).llm_provider}/{(exp.config_b as Record<string, string>).llm_model}
            {" \u00b7 "}
            {(exp.config_b as Record<string, string>).retrieval_mode}
            {" \u00b7 k={"}
            {String((exp.config_b as Record<string, unknown>).top_k)}
            {"}"}
          </div>
        </Card>
      </div>

      {/* Running indicator */}
      {isRunning && (
        <Card className="p-4 bg-muted/30">
          <div className="text-sm text-muted-foreground">
            Running... {exp.results.length} comparisons completed so far.
          </div>
        </Card>
      )}

      {/* Recommendation Banner + Summary */}
      {summary && (
        <>
          <Card className={`p-4 border-2 ${recBorder}`}>
            <div className={`text-lg font-bold ${recText}`}>{recLabel}</div>
            <div className="text-sm text-muted-foreground mt-1">
              Based on {exp.results.length} comparisons across {exp.sample_size} queries ({exp.runs_per_query} runs each)
            </div>
          </Card>

          <div className="grid grid-cols-2 md:grid-cols-5 gap-3">
            <Card className="p-3 text-center">
              <div className="text-xs text-muted-foreground">A Win Rate</div>
              <div className="text-lg font-bold">{(summary.config_a_win_rate * 100).toFixed(1)}%</div>
            </Card>
            <Card className="p-3 text-center">
              <div className="text-xs text-muted-foreground">B Win Rate</div>
              <div className="text-lg font-bold">{(summary.config_b_win_rate * 100).toFixed(1)}%</div>
            </Card>
            <Card className="p-3 text-center">
              <div className="text-xs text-muted-foreground">Tie Rate</div>
              <div className="text-lg font-bold">{(summary.tie_rate * 100).toFixed(1)}%</div>
            </Card>
            <Card className="p-3 text-center">
              <div className="text-xs text-muted-foreground">Consistency</div>
              <div className="text-lg font-bold">{(summary.consistency_score * 100).toFixed(1)}%</div>
            </Card>
            <Card className="p-3 text-center">
              <div className="text-xs text-muted-foreground">Latency Delta</div>
              <div className="text-lg font-bold">{summary.avg_latency_delta_ms > 0 ? "+" : ""}{summary.avg_latency_delta_ms.toFixed(0)}ms</div>
            </Card>
          </div>

          <WinRatePieChart summary={summary} />
        </>
      )}

      {/* Comparison Results */}
      <div>
        <h3 className="font-semibold mb-2">Comparison Results ({exp.results.length})</h3>
        <div className="space-y-2">
          {exp.results.map((r) => (
            <Card key={r.id} className="p-4">
              <div className="flex items-start justify-between gap-4">
                <div className="flex-1 space-y-2">
                  <div className="flex items-center gap-2">
                    <span className="font-medium text-sm">{r.query.slice(0, 120)}</span>
                    <Badge variant="outline" className="text-xs">Run {r.run_number}</Badge>
                  </div>
                  <div className="grid grid-cols-2 gap-3 text-xs">
                    <div>
                      <span className="font-medium text-muted-foreground">A:</span>{" "}
                      {r.config_a_output.slice(0, 150)}
                      <span className="text-muted-foreground ml-1">({r.config_a_latency_ms.toFixed(0)}ms)</span>
                    </div>
                    <div>
                      <span className="font-medium text-muted-foreground">B:</span>{" "}
                      {r.config_b_output.slice(0, 150)}
                      <span className="text-muted-foreground ml-1">({r.config_b_latency_ms.toFixed(0)}ms)</span>
                    </div>
                  </div>
                </div>
                <Badge
                  variant={r.winner === "config_a" ? "default" : r.winner === "config_b" ? "secondary" : "outline"}
                  className="shrink-0"
                >
                  {r.winner === "config_a" ? "A wins" : r.winner === "config_b" ? "B wins" : "Tie"}
                </Badge>
              </div>
            </Card>
          ))}
        </div>
      </div>
    </div>
  );
}
