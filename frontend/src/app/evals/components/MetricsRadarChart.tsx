"use client";

import { Card } from "@/components/ui/card";
import {
  Radar,
  RadarChart,
  PolarGrid,
  PolarAngleAxis,
  PolarRadiusAxis,
  ResponsiveContainer,
} from "recharts";

interface MetricsRadarChartProps {
  retrieval: Record<string, number>;
  generation: Record<string, number>;
  agent?: Record<string, number>;
}

export function MetricsRadarChart({ retrieval, generation, agent }: MetricsRadarChartProps) {
  const hasAgent = agent && Object.keys(agent).length > 0;
  const all = hasAgent
    ? { ...generation, ...agent }
    : { ...retrieval, ...generation };
  if (Object.keys(all).length === 0) return null;

  const data = Object.entries(all).map(([key, value]) => ({
    metric: key.replace(/_/g, " "),
    value: typeof value === "number" ? value : 0,
  }));

  return (
    <Card className="p-4" style={{ height: 320 }}>
      <h3 className="font-semibold mb-2 text-sm">Metrics Radar</h3>
      <ResponsiveContainer width="100%" height="100%">
        <RadarChart data={data}>
          <PolarGrid stroke="hsl(var(--border))" />
          <PolarAngleAxis dataKey="metric" tick={{ fontSize: 10, fill: "hsl(var(--muted-foreground))" }} />
          <PolarRadiusAxis angle={30} domain={[0, 1]} tick={{ fontSize: 9 }} />
          <Radar
            dataKey="value"
            stroke={hasAgent ? "#9333ea" : "#3b82f6"}
            fill={hasAgent ? "#9333ea" : "#3b82f6"}
            fillOpacity={0.2}
          />
        </RadarChart>
      </ResponsiveContainer>
    </Card>
  );
}
