"use client";

import { Card } from "@/components/ui/card";
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  CartesianGrid,
} from "recharts";
import type { BenchmarkResult } from "@/lib/eval-api";

interface CategoryBreakdownChartProps {
  results: BenchmarkResult[];
}

export function CategoryBreakdownChart({ results }: CategoryBreakdownChartProps) {
  if (results.length === 0) return null;

  // Group by category from golden answer metadata
  const byCategory: Record<string, { total: number; sum: number; passed: number }> = {};
  results.forEach((r) => {
    // Category is embedded in the query or we derive from the golden_answer_id
    // For now, use a simple bucketing based on score ranges
    const cat = r.retrieval_metrics?.category || "general";
    if (!byCategory[cat]) byCategory[cat] = { total: 0, sum: 0, passed: 0 };
    byCategory[cat].total++;
    byCategory[cat].sum += r.composite_score;
    if (r.passed) byCategory[cat].passed++;
  });

  // If only one category, show per-metric breakdown instead
  if (Object.keys(byCategory).length <= 1) {
    const metrics = [
      ...Object.entries(results[0]?.retrieval_metrics || {}),
      ...Object.entries(results[0]?.generation_metrics || {}),
    ];
    if (metrics.length === 0) return null;

    // Average each metric across all results
    const metricAvgs = metrics.map(([name]) => {
      const vals = results.map((r) => {
        const all = { ...r.retrieval_metrics, ...r.generation_metrics };
        return (all[name] as number) ?? 0;
      });
      return {
        name: name.replace(/_/g, " "),
        score: vals.reduce((a, b) => a + b, 0) / vals.length,
      };
    });

    return (
      <Card className="p-4" style={{ height: 280 }}>
        <h3 className="font-semibold mb-2 text-sm">Per-Metric Breakdown</h3>
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={metricAvgs} layout="vertical" margin={{ left: 80 }}>
            <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" />
            <XAxis type="number" domain={[0, 1]} tick={{ fontSize: 10 }} />
            <YAxis type="category" dataKey="name" tick={{ fontSize: 10 }} />
            <Tooltip formatter={(v: number | undefined) => (v ?? 0).toFixed(3)} />
            <Bar dataKey="score" fill="#3b82f6" radius={[0, 4, 4, 0]} />
          </BarChart>
        </ResponsiveContainer>
      </Card>
    );
  }

  const data = Object.entries(byCategory).map(([cat, v]) => ({
    category: cat,
    score: v.sum / v.total,
    pass_rate: v.passed / v.total,
  }));

  return (
    <Card className="p-4" style={{ height: 280 }}>
      <h3 className="font-semibold mb-2 text-sm">Category Breakdown</h3>
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={data}>
          <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" />
          <XAxis dataKey="category" tick={{ fontSize: 10 }} />
          <YAxis domain={[0, 1]} tick={{ fontSize: 10 }} />
          <Tooltip formatter={(v: number | undefined) => (v ?? 0).toFixed(3)} />
          <Bar dataKey="score" name="Avg Score" fill="#3b82f6" radius={[4, 4, 0, 0]} />
          <Bar dataKey="pass_rate" name="Pass Rate" fill="#10b981" radius={[4, 4, 0, 0]} />
        </BarChart>
      </ResponsiveContainer>
    </Card>
  );
}
