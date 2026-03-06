"use client";

import { useEffect, useState } from "react";
import { useAuth } from "@/lib/auth-context";
import { Card } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { listBenchmarks, compareBenchmarks, type Benchmark, type CompareEntry } from "@/lib/eval-api";
import { Radar, RadarChart, PolarGrid, PolarAngleAxis, PolarRadiusAxis, ResponsiveContainer, Legend } from "recharts";

const COLORS = ["#3b82f6", "#ef4444", "#10b981", "#f59e0b", "#8b5cf6"];

export default function ComparePage() {
  const { token } = useAuth();
  const [benchmarks, setBenchmarks] = useState<Benchmark[]>([]);
  const [selected, setSelected] = useState<string[]>([]);
  const [compareData, setCompareData] = useState<CompareEntry[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (token) listBenchmarks(token).then((b) => setBenchmarks(b.filter((x) => x.status === "completed"))).finally(() => setLoading(false));
  }, [token]);

  const handleCompare = async () => {
    if (!token || selected.length < 2) return;
    const data = await compareBenchmarks(token, selected);
    setCompareData(data);
  };

  const toggleSelect = (id: string) => {
    setSelected((prev) => prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id]);
  };

  // Build radar chart data
  const metrics = ["precision_at_k", "recall_at_k", "mrr", "ndcg_at_k", "faithfulness", "relevance", "correctness", "citation_accuracy"];
  const radarData = metrics.map((m) => {
    const point: Record<string, unknown> = { metric: m.replace(/_/g, " ") };
    compareData.forEach((entry, i) => {
      const allMetrics = { ...entry.retrieval_metrics, ...entry.generation_metrics };
      point[`benchmark_${i}`] = allMetrics[m] ?? 0;
    });
    return point;
  });

  if (loading) return <div className="text-muted-foreground">Loading...</div>;

  return (
    <div className="max-w-5xl mx-auto space-y-6">
      <h2 className="text-xl font-semibold">Compare Benchmarks</h2>

      <div className="space-y-2">
        <p className="text-sm text-muted-foreground">Select 2+ completed benchmarks to compare:</p>
        <div className="flex flex-wrap gap-2">
          {benchmarks.map((b) => (
            <Button
              key={b.id}
              size="sm"
              variant={selected.includes(b.id) ? "default" : "outline"}
              onClick={() => toggleSelect(b.id)}
            >
              {b.name || "Benchmark"} ({b.score?.toFixed(2) ?? "--"})
            </Button>
          ))}
        </div>
        <Button size="sm" onClick={handleCompare} disabled={selected.length < 2}>Compare</Button>
      </div>

      {compareData.length > 0 && (
        <>
          <Card className="p-4" style={{ height: 400 }}>
            <ResponsiveContainer width="100%" height="100%">
              <RadarChart data={radarData}>
                <PolarGrid />
                <PolarAngleAxis dataKey="metric" tick={{ fontSize: 11 }} />
                <PolarRadiusAxis angle={30} domain={[0, 1]} tick={{ fontSize: 10 }} />
                {compareData.map((entry, i) => (
                  <Radar
                    key={entry.benchmark_id}
                    name={entry.name || `Config ${i + 1}`}
                    dataKey={`benchmark_${i}`}
                    stroke={COLORS[i % COLORS.length]}
                    fill={COLORS[i % COLORS.length]}
                    fillOpacity={0.15}
                  />
                ))}
                <Legend />
              </RadarChart>
            </ResponsiveContainer>
          </Card>

          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b">
                  <th className="text-left py-2 px-3">Metric</th>
                  {compareData.map((e, i) => (
                    <th key={e.benchmark_id} className="text-right py-2 px-3" style={{ color: COLORS[i % COLORS.length] }}>
                      {e.name || `Config ${i + 1}`}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {metrics.map((m) => (
                  <tr key={m} className="border-b">
                    <td className="py-2 px-3">{m.replace(/_/g, " ")}</td>
                    {compareData.map((e) => {
                      const val = ({ ...e.retrieval_metrics, ...e.generation_metrics })[m];
                      return <td key={e.benchmark_id} className="text-right py-2 px-3 font-mono">{val != null ? val.toFixed(3) : "--"}</td>;
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  );
}
