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

interface LatencyHistogramProps {
  results: BenchmarkResult[];
}

export function LatencyHistogram({ results }: LatencyHistogramProps) {
  if (results.length === 0) return null;

  const latencies = results.map((r) => r.total_latency_ms).sort((a, b) => a - b);
  const min = latencies[0];
  const max = latencies[latencies.length - 1];
  const bucketCount = Math.min(10, results.length);
  const bucketSize = Math.ceil((max - min + 1) / bucketCount) || 1;

  const buckets: { range: string; count: number }[] = [];
  for (let i = 0; i < bucketCount; i++) {
    const lo = Math.round(min + i * bucketSize);
    const hi = Math.round(min + (i + 1) * bucketSize);
    const count = latencies.filter((l) => l >= lo && l < hi).length;
    buckets.push({ range: `${lo}-${hi}ms`, count });
  }

  const avgLatency = latencies.reduce((a, b) => a + b, 0) / latencies.length;
  const p95 = latencies[Math.floor(latencies.length * 0.95)];

  return (
    <Card className="p-4" style={{ height: 280 }}>
      <div className="flex items-center justify-between mb-2">
        <h3 className="font-semibold text-sm">Latency Distribution</h3>
        <div className="flex gap-3 text-xs text-muted-foreground">
          <span>Avg: {avgLatency.toFixed(0)}ms</span>
          <span>P95: {p95.toFixed(0)}ms</span>
        </div>
      </div>
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={buckets}>
          <CartesianGrid strokeDasharray="3 3" stroke="hsl(var(--border))" />
          <XAxis dataKey="range" tick={{ fontSize: 9 }} interval={0} angle={-25} textAnchor="end" height={50} />
          <YAxis tick={{ fontSize: 10 }} />
          <Tooltip />
          <Bar dataKey="count" name="Queries" fill="#8b5cf6" radius={[4, 4, 0, 0]} />
        </BarChart>
      </ResponsiveContainer>
    </Card>
  );
}
