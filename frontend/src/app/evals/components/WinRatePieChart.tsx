"use client";

import { Card } from "@/components/ui/card";
import {
  PieChart,
  Pie,
  Cell,
  ResponsiveContainer,
  Legend,
  Tooltip,
} from "recharts";
import type { ExperimentSummary } from "@/lib/eval-api";

interface WinRatePieChartProps {
  summary: ExperimentSummary;
}

const COLORS = ["#3b82f6", "#ef4444", "#9ca3af"];

export function WinRatePieChart({ summary }: WinRatePieChartProps) {
  const data = [
    { name: "Config A", value: summary.config_a_win_rate },
    { name: "Config B", value: summary.config_b_win_rate },
    { name: "Tie", value: summary.tie_rate },
  ].filter((d) => d.value > 0);

  return (
    <Card className="p-4" style={{ height: 280 }}>
      <h3 className="font-semibold mb-2 text-sm">Win Rate Distribution</h3>
      <ResponsiveContainer width="100%" height="100%">
        <PieChart>
          <Pie
            data={data}
            cx="50%"
            cy="50%"
            innerRadius={50}
            outerRadius={80}
            dataKey="value"
            label={({ name, value }) => `${name}: ${(value * 100).toFixed(0)}%`}
            labelLine={false}
          >
            {data.map((_, i) => (
              <Cell key={i} fill={COLORS[i % COLORS.length]} />
            ))}
          </Pie>
          <Tooltip formatter={(v: number | undefined) => `${((v ?? 0) * 100).toFixed(1)}%`} />
          <Legend />
        </PieChart>
      </ResponsiveContainer>
    </Card>
  );
}
