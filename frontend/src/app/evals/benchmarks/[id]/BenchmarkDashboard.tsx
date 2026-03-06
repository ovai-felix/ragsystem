"use client";

import { useState, useMemo } from "react";
import {
  RadarChart, PolarGrid, PolarAngleAxis, PolarRadiusAxis, Radar,
  BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Legend,
  ResponsiveContainer,
} from "recharts";
import type { BenchmarkDetail, BenchmarkResult } from "@/lib/eval-api";

/* ── Helpers ── */
const pctFmt = (v: number | null | undefined) => v != null ? `${(v * 100).toFixed(1)}%` : "--";
const num = (v: unknown): number | null => (v != null && !isNaN(Number(v)) ? Number(v) : null);

const CHART = {
  cyan: "#06B6D4",
  green: "#22C55E",
  orange: "#F59E0B",
  purple: "#A78BFA",
  blue: "#60A5FA",
  rose: "#FB7185",
};

/* ── Sub-components ── */
function Chip({ label, value, variant }: { label: string; value: string; variant: "cyan" | "green" | "orange" | "purple" }) {
  const styles = {
    cyan: "bg-cyan-100 dark:bg-cyan-900/20 text-cyan-700 dark:text-cyan-400",
    green: "bg-green-100 dark:bg-green-900/20 text-green-700 dark:text-green-400",
    orange: "bg-orange-100 dark:bg-orange-900/20 text-orange-700 dark:text-orange-400",
    purple: "bg-purple-100 dark:bg-purple-900/20 text-purple-700 dark:text-purple-400",
  };
  return (
    <span className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md text-xs font-mono ${styles[variant]}`}>
      <span className="opacity-60 font-sans text-[11px]">{label}</span>
      {value}
    </span>
  );
}

function MetricBar({ label, value, max = 1, color }: { label: string; value: number | null; max?: number; color: string }) {
  if (value == null) return null;
  const pctWidth = Math.min((value / max) * 100, 100);
  return (
    <div className="mb-2">
      <div className="flex justify-between text-[11px] mb-0.5">
        <span className="text-slate-500 dark:text-slate-400">{label}</span>
        <span className="font-mono text-slate-700 dark:text-slate-200">
          {max === 1 ? pctFmt(value) : value.toFixed(max > 100 ? 0 : 2)}
        </span>
      </div>
      <div className="h-1.5 rounded-full bg-slate-200 dark:bg-slate-700">
        <div
          className="h-1.5 rounded-full transition-all duration-400"
          style={{ width: `${pctWidth}%`, background: color }}
        />
      </div>
    </div>
  );
}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div className="mb-6">
      <h3 className="text-xs font-semibold text-slate-500 dark:text-slate-400 uppercase tracking-wider mb-3">
        {title}
      </h3>
      {children}
    </div>
  );
}

/* ── Main Dashboard ── */
interface BenchmarkDashboardProps {
  benchmark: BenchmarkDetail;
}

export function BenchmarkDashboard({ benchmark }: BenchmarkDashboardProps) {
  const retMetrics = benchmark.retrieval_metrics || {};
  const genMetrics = benchmark.generation_metrics || {};
  const agentMetrics = benchmark.agent_metrics || {};
  const results = benchmark.results || [];
  const isAgent = benchmark.is_agent || Object.keys(agentMetrics).length > 0;
  const [expandedQuery, setExpandedQuery] = useState<number | null>(null);

  const score = benchmark.score ?? 0;
  const failedCount = results.filter(r => !r.passed).length;

  /* aggregate stat cards */
  const aggs = useMemo(() => {
    const entries: { label: string; value: number; unit: "pct" | "ms" }[] = [];

    if (isAgent) {
      const agentKeys: [string, string][] = [
        ["Tool Accuracy", "tool_accuracy"],
        ["Trajectory Order", "trajectory_order"],
        ["Data Flow", "trajectory_data_flow"],
        ["Efficiency", "trajectory_efficiency"],
        ["Arg Accuracy", "arg_accuracy"],
      ];
      for (const [label, key] of agentKeys) {
        const v = num(agentMetrics[key]);
        if (v != null) entries.push({ label, value: v, unit: "pct" });
      }
    } else {
      const retKeys: [string, string][] = [
        ["Precision@k", "precision_at_k"],
        ["Recall@k", "recall_at_k"],
        ["MRR", "mrr"],
        ["nDCG@k", "ndcg_at_k"],
      ];
      for (const [label, key] of retKeys) {
        const v = num(retMetrics[key]);
        if (v != null) entries.push({ label, value: v, unit: "pct" });
      }
    }

    const genKeys: [string, string][] = [
      ["Faithfulness", "faithfulness"],
      ["Relevance", "relevance"],
      ["Correctness", "correctness"],
      ["Citation Acc", "citation_accuracy"],
    ];
    for (const [label, key] of genKeys) {
      const v = num(genMetrics[key]);
      if (v != null) entries.push({ label, value: v, unit: "pct" });
    }

    return entries;
  }, [retMetrics, genMetrics, agentMetrics, isAgent]);

  /* radar data */
  const radarData = useMemo(() => {
    const axes: { label: string; value: number }[] = [];

    if (isAgent) {
      const agentAxes: [string, string][] = [
        ["Tool Acc", "tool_accuracy"],
        ["Traj Order", "trajectory_order"],
        ["Data Flow", "trajectory_data_flow"],
        ["Efficiency", "trajectory_efficiency"],
      ];
      for (const [label, key] of agentAxes) {
        const v = num(agentMetrics[key]);
        if (v != null) axes.push({ label, value: v * 100 });
      }
    } else {
      const retAxes: [string, string][] = [
        ["Precision", "precision_at_k"],
        ["Recall", "recall_at_k"],
        ["MRR", "mrr"],
        ["nDCG", "ndcg_at_k"],
      ];
      for (const [label, key] of retAxes) {
        const v = num(retMetrics[key]);
        if (v != null) axes.push({ label, value: v * 100 });
      }
    }

    const genAxes: [string, string][] = [
      ["Faithfulness", "faithfulness"],
      ["Relevance", "relevance"],
      ["Correctness", "correctness"],
      ["Citation", "citation_accuracy"],
    ];
    for (const [label, key] of genAxes) {
      const v = num(genMetrics[key]);
      if (v != null) axes.push({ label, value: v * 100 });
    }

    return axes;
  }, [retMetrics, genMetrics, agentMetrics, isAgent]);

  /* quality per query chart */
  const qualityData = useMemo(() =>
    results.map((r, i) => {
      if (isAgent || r.is_agent) {
        const am = r.agent_metrics || {};
        return {
          name: `Q${i + 1}`,
          "Tool Acc": num(am.tool_accuracy) != null ? Number(am.tool_accuracy) * 100 : null,
          "Traj Order": num(am.trajectory_order) != null ? Number(am.trajectory_order) * 100 : null,
          "Data Flow": num(am.trajectory_data_flow) != null ? Number(am.trajectory_data_flow) * 100 : null,
          "Faithfulness": num(r.generation_metrics?.faithfulness) != null ? Number(r.generation_metrics.faithfulness) * 100 : null,
        };
      }
      return {
        name: `Q${i + 1}`,
        "Precision": num(r.retrieval_metrics?.precision_at_k) != null ? Number(r.retrieval_metrics.precision_at_k) * 100 : null,
        "Faithfulness": num(r.generation_metrics?.faithfulness) != null ? Number(r.generation_metrics.faithfulness) * 100 : null,
        "Relevance": num(r.generation_metrics?.relevance) != null ? Number(r.generation_metrics.relevance) * 100 : null,
        "Correctness": num(r.generation_metrics?.correctness) != null ? Number(r.generation_metrics.correctness) * 100 : null,
      };
    }), [results, isAgent]);

  /* latency per query */
  const latencyData = useMemo(() =>
    results.map((r, i) => ({
      name: `Q${i + 1}`,
      latency: r.total_latency_ms > 0 ? r.total_latency_ms / 1000 : 0,
    })), [results]);

  /* analysis insights */
  const analysis = useMemo(() => {
    const notes: { icon: string; text: string; variant: "green" | "cyan" | "orange" | "rose" }[] = [];

    if (results.length > 0 && failedCount === 0) {
      notes.push({ icon: "\u2713", text: "All queries passed.", variant: "green" });
    }

    if (isAgent) {
      const toolAcc = num(agentMetrics.tool_accuracy);
      const trajOrder = num(agentMetrics.trajectory_order);
      const dataFlow = num(agentMetrics.trajectory_data_flow);

      if (toolAcc != null && toolAcc >= 0.9 && trajOrder != null && trajOrder >= 0.9) {
        notes.push({ icon: "\u2713", variant: "green", text: `Strong agent behavior — tool accuracy (${pctFmt(toolAcc)}) and trajectory order (${pctFmt(trajOrder)}) are both high.` });
      }
      if (trajOrder != null && trajOrder < 0.7) {
        notes.push({ icon: "\u21AF", variant: "orange", text: `Trajectory order is ${pctFmt(trajOrder)} — the agent calls tools in the wrong sequence. Review multi-step flows.` });
      }
      if (dataFlow != null && dataFlow < 0.5) {
        notes.push({ icon: "\u21E5", variant: "cyan", text: `Data flow score is ${pctFmt(dataFlow)} — tool outputs aren't chaining into subsequent inputs.` });
      }

      const multiTurnCount = results.filter(r => r.turn_count > 0).length;
      if (multiTurnCount > 0) {
        notes.push({ icon: "\u27F3", variant: "cyan", text: `${multiTurnCount} of ${results.length} queries were multi-turn scenarios.` });
      }
    }

    if (failedCount > 0) {
      notes.push({ icon: "\u26A0", variant: "rose", text: `${failedCount} of ${results.length} queries failed.` });
    }

    const latencies = results.map(r => r.total_latency_ms).filter(v => v > 0);
    if (latencies.length > 2) {
      const sorted = [...latencies].sort((a, b) => a - b);
      const median = sorted[Math.floor(sorted.length / 2)];
      const max = sorted[sorted.length - 1];
      if (max > 2 * median) {
        notes.push({ icon: "\u26A1", variant: "orange", text: `Latency outlier: ${(max / 1000).toFixed(1)}s (median ${(median / 1000).toFixed(1)}s).` });
      }
    }

    return notes;
  }, [results, agentMetrics, isAgent, failedCount]);

  const scoreColor = score >= 0.7
    ? "text-green-600 dark:text-green-400"
    : score >= 0.4 ? "text-orange-500 dark:text-orange-400" : "text-red-600 dark:text-red-400";

  const analysisStyles = {
    green: "text-green-600 dark:text-green-400",
    cyan: "text-cyan-600 dark:text-cyan-400",
    orange: "text-orange-500 dark:text-orange-400",
    rose: "text-rose-500 dark:text-rose-400",
  };

  const avgLatency = results.length > 0
    ? results.reduce((a, r) => a + r.total_latency_ms, 0) / results.length
    : null;

  return (
    <div className="bg-white dark:bg-zinc-950 text-slate-900 dark:text-slate-100 p-7 rounded-xl border border-slate-200 dark:border-slate-800">
      {/* ── Header ── */}
      <div className="mb-5">
        <div className="flex items-center gap-2.5 mb-2">
          <span className={`w-2.5 h-2.5 rounded-full ${failedCount === 0 ? "bg-green-500 shadow-[0_0_8px_rgba(34,197,94,0.6)]" : "bg-red-500 shadow-[0_0_8px_rgba(251,113,133,0.6)]"}`} />
          <span className="text-lg font-semibold">{benchmark.name || "Benchmark"}</span>
          {isAgent && (
            <span className="px-2.5 py-0.5 rounded text-[11px] font-semibold bg-purple-100 dark:bg-purple-900/20 text-purple-700 dark:text-purple-400">
              AGENT
            </span>
          )}
          <span className={`px-2.5 py-0.5 rounded text-[11px] font-semibold ${failedCount === 0 ? "bg-green-100 dark:bg-green-900/20 text-green-700 dark:text-green-400" : "bg-red-100 dark:bg-red-900/20 text-red-700 dark:text-red-400"}`}>
            {failedCount === 0 ? "ALL PASS" : `${failedCount} FAILED`}
          </span>
        </div>
        <div className="flex gap-5 text-xs text-slate-500 dark:text-slate-400 font-mono">
          <span>{benchmark.total_queries} queries</span>
          {avgLatency != null && <span>{(avgLatency / 1000).toFixed(2)}s avg</span>}
          {benchmark.ci_lower != null && benchmark.ci_upper != null && (
            <span>CI: [{benchmark.ci_lower.toFixed(3)}, {benchmark.ci_upper.toFixed(3)}]</span>
          )}
        </div>
        <div className="h-0.5 mt-3.5 bg-gradient-to-r from-cyan-500 via-purple-500 to-transparent" />
      </div>

      {/* ── Overview ── */}
      <Section title="Overview">
        <div className="flex gap-6 flex-wrap">
          <div className="flex flex-col items-center justify-center min-w-[120px] p-4 rounded-xl bg-slate-50 dark:bg-zinc-900 border border-slate-200 dark:border-slate-700">
            <span className={`text-[44px] font-bold font-mono leading-none ${scoreColor}`}>
              {(score * 100).toFixed(0)}
            </span>
            <span className="text-[11px] text-slate-400 dark:text-slate-500 mt-1">SCORE</span>
          </div>
          <div className="flex-1 grid grid-cols-[repeat(auto-fill,minmax(140px,1fr))] gap-2">
            {aggs.map(a => (
              <div key={a.label} className="px-3.5 py-2.5 rounded-lg bg-slate-50 dark:bg-zinc-900 border border-slate-200 dark:border-slate-700">
                <div className="text-[10px] text-slate-400 dark:text-slate-500 mb-1">{a.label}</div>
                <div className="text-base font-semibold font-mono text-slate-800 dark:text-slate-100">
                  {a.unit === "pct" ? pctFmt(a.value) : `${a.value.toFixed(0)}ms`}
                </div>
              </div>
            ))}
          </div>
        </div>
      </Section>

      {/* ── Charts ── */}
      {(radarData.length >= 3 || results.length > 0) && (
        <Section title="Charts">
          <div className={`grid gap-5 ${radarData.length >= 3 ? "grid-cols-2" : "grid-cols-1"}`}>
            {radarData.length >= 3 && (
              <div className="bg-slate-50 dark:bg-zinc-900 border border-slate-200 dark:border-slate-700 rounded-xl p-4">
                <div className="text-xs text-slate-500 dark:text-slate-400 mb-2">Quality Radar</div>
                <ResponsiveContainer width="100%" height={280}>
                  <RadarChart data={radarData}>
                    <PolarGrid stroke="currentColor" className="text-slate-200 dark:text-slate-700" />
                    <PolarAngleAxis dataKey="label" tick={{ fill: "currentColor", fontSize: 10 }} className="text-slate-500 dark:text-slate-400" />
                    <PolarRadiusAxis domain={[0, 100]} tick={{ fill: "currentColor", fontSize: 9 }} className="text-slate-300 dark:text-slate-600" />
                    <Radar dataKey="value" stroke={isAgent ? CHART.purple : CHART.cyan} fill={isAgent ? CHART.purple : CHART.cyan} fillOpacity={0.15} strokeWidth={2} />
                  </RadarChart>
                </ResponsiveContainer>
              </div>
            )}
            <div className="flex flex-col gap-4">
              {latencyData.some(d => d.latency > 0) && (
                <div className="bg-slate-50 dark:bg-zinc-900 border border-slate-200 dark:border-slate-700 rounded-xl p-4 flex-1">
                  <div className="text-xs text-slate-500 dark:text-slate-400 mb-2">Latency per Query (seconds)</div>
                  <ResponsiveContainer width="100%" height={latencyData.length > 8 ? 200 : 130}>
                    <BarChart data={latencyData} layout="vertical" margin={{ left: 10 }}>
                      <CartesianGrid strokeDasharray="3 3" className="text-slate-200 dark:text-slate-700" stroke="currentColor" />
                      <XAxis type="number" tick={{ fill: "currentColor", fontSize: 10 }} className="text-slate-400 dark:text-slate-500" />
                      <YAxis dataKey="name" type="category" tick={{ fill: "currentColor", fontSize: 10 }} width={30} className="text-slate-400 dark:text-slate-500" />
                      <Tooltip contentStyle={{ backgroundColor: "#fff", borderColor: "#e2e8f0", borderRadius: 8, fontSize: 12 }} />
                      <Bar dataKey="latency" name="Latency" fill={CHART.blue} radius={[0, 4, 4, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              )}
              {qualityData.length > 0 && (
                <div className="bg-slate-50 dark:bg-zinc-900 border border-slate-200 dark:border-slate-700 rounded-xl p-4 flex-1">
                  <div className="text-xs text-slate-500 dark:text-slate-400 mb-2">Quality per Query</div>
                  <ResponsiveContainer width="100%" height={180}>
                    <BarChart data={qualityData} margin={{ left: -10 }}>
                      <CartesianGrid strokeDasharray="3 3" className="text-slate-200 dark:text-slate-700" stroke="currentColor" />
                      <XAxis dataKey="name" tick={{ fill: "currentColor", fontSize: 10 }} className="text-slate-400 dark:text-slate-500" />
                      <YAxis domain={[0, 100]} tick={{ fill: "currentColor", fontSize: 10 }} className="text-slate-400 dark:text-slate-500" />
                      <Tooltip contentStyle={{ backgroundColor: "#fff", borderColor: "#e2e8f0", borderRadius: 8, fontSize: 12 }} />
                      <Legend wrapperStyle={{ fontSize: 11 }} />
                      {isAgent ? (
                        <>
                          <Bar dataKey="Tool Acc" fill={CHART.green} radius={[4, 4, 0, 0]} />
                          <Bar dataKey="Traj Order" fill={CHART.orange} radius={[4, 4, 0, 0]} />
                          <Bar dataKey="Data Flow" fill={CHART.purple} radius={[4, 4, 0, 0]} />
                          <Bar dataKey="Faithfulness" fill={CHART.cyan} radius={[4, 4, 0, 0]} />
                        </>
                      ) : (
                        <>
                          <Bar dataKey="Precision" fill={CHART.cyan} radius={[4, 4, 0, 0]} />
                          <Bar dataKey="Faithfulness" fill={CHART.green} radius={[4, 4, 0, 0]} />
                          <Bar dataKey="Relevance" fill={CHART.orange} radius={[4, 4, 0, 0]} />
                          <Bar dataKey="Correctness" fill={CHART.purple} radius={[4, 4, 0, 0]} />
                        </>
                      )}
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              )}
            </div>
          </div>
        </Section>
      )}

      {/* ── Per-Query Breakdown ── */}
      {results.length > 0 && (
        <Section title="Per-Query Breakdown">
          <div className="flex flex-col gap-1.5">
            {results.map((r, i) => {
              const isOpen = expandedQuery === i;
              const rAgent = r.is_agent || Object.keys(r.agent_metrics || {}).length > 0;

              return (
                <div key={r.id} className={`rounded-xl overflow-hidden transition-colors border bg-slate-50 dark:bg-zinc-900 ${isOpen ? "border-slate-300 dark:border-slate-600" : "border-slate-200 dark:border-slate-700"}`}>
                  <div
                    onClick={() => setExpandedQuery(isOpen ? null : i)}
                    className="flex items-center justify-between px-3.5 py-2.5 cursor-pointer hover:bg-slate-100 dark:hover:bg-zinc-800/50 transition-colors"
                  >
                    <div className="flex items-center gap-2.5">
                      <span className="font-mono text-xs text-slate-400 dark:text-slate-500 min-w-[28px]">#{i + 1}</span>
                      <span className="text-[13px] text-slate-800 dark:text-slate-200 max-w-[220px] overflow-hidden text-ellipsis whitespace-nowrap">
                        {r.query.slice(0, 40)}{r.query.length > 40 ? "\u2026" : ""}
                      </span>
                    </div>
                    <div className="flex items-center gap-2 flex-wrap">
                      <span className="text-[11px] text-slate-400 dark:text-slate-500 font-mono">
                        {(r.total_latency_ms / 1000).toFixed(2)}s
                      </span>
                      {rAgent && r.agent_metrics?.tool_accuracy != null && (
                        <Chip label="tool" value={pctFmt(r.agent_metrics.tool_accuracy)} variant="green" />
                      )}
                      {rAgent && r.agent_metrics?.trajectory_order != null && (
                        <Chip label="traj" value={pctFmt(r.agent_metrics.trajectory_order)} variant="purple" />
                      )}
                      {!rAgent && r.generation_metrics?.faithfulness != null && (
                        <Chip label="faith" value={pctFmt(r.generation_metrics.faithfulness)} variant="cyan" />
                      )}
                      <Chip label="comp" value={pctFmt(r.composite_score)} variant="orange" />
                      {r.turn_count > 0 && (
                        <span className="px-2 py-0.5 rounded text-[10px] font-semibold bg-blue-100 dark:bg-blue-900/20 text-blue-700 dark:text-blue-400">
                          {r.turn_count}T
                        </span>
                      )}
                      <span className={`px-2.5 py-0.5 rounded text-[11px] font-semibold font-mono ${r.passed ? "bg-green-100 dark:bg-green-900/20 text-green-700 dark:text-green-400" : "bg-red-100 dark:bg-red-900/20 text-red-700 dark:text-red-400"}`}>
                        {r.passed ? "PASS" : "FAIL"}
                      </span>
                      <span className={`inline-block w-4 text-center text-xs text-slate-400 dark:text-slate-500 transition-transform ${isOpen ? "rotate-180" : ""}`}>{"\u25BE"}</span>
                    </div>
                  </div>

                  {isOpen && (
                    <div className="px-3.5 pb-3.5 border-t border-slate-200 dark:border-slate-700">
                      <p className="text-xs italic text-slate-500 dark:text-slate-400 my-3 leading-relaxed">{r.query}</p>

                      {r.turn_count > 0 && (
                        <div className="flex items-center gap-2 mb-3 px-2.5 py-1.5 rounded-lg bg-purple-50 dark:bg-purple-900/10 border border-purple-200 dark:border-purple-800">
                          <span className="text-[10px] font-semibold text-purple-600 dark:text-purple-400 uppercase tracking-wider">Multi-Turn</span>
                          <span className="text-xs text-purple-500 dark:text-purple-400 font-mono">{r.turn_count} turns</span>
                        </div>
                      )}

                      <div className="grid grid-cols-2 gap-5 mb-3.5">
                        {rAgent ? (
                          <>
                            <div>
                              <div className="text-[10px] text-slate-400 dark:text-slate-500 uppercase tracking-wider mb-2">Agent Metrics</div>
                              <MetricBar label="Tool Accuracy" value={num(r.agent_metrics?.tool_accuracy)} color={CHART.green} />
                              <MetricBar label="Precision" value={num(r.agent_metrics?.precision)} color={CHART.orange} />
                              <MetricBar label="Recall" value={num(r.agent_metrics?.recall)} color={CHART.purple} />
                              <MetricBar label="Arg Accuracy" value={num(r.agent_metrics?.arg_accuracy)} color={CHART.cyan} />
                            </div>
                            <div>
                              <div className="text-[10px] text-slate-400 dark:text-slate-500 uppercase tracking-wider mb-2">Trajectory</div>
                              <MetricBar label="Order" value={num(r.agent_metrics?.trajectory_order)} color={CHART.orange} />
                              <MetricBar label="Efficiency" value={num(r.agent_metrics?.trajectory_efficiency)} color={CHART.green} />
                              <MetricBar label="Data Flow" value={num(r.agent_metrics?.trajectory_data_flow)} color={CHART.purple} />
                            </div>
                          </>
                        ) : (
                          <>
                            <div>
                              <div className="text-[10px] text-slate-400 dark:text-slate-500 uppercase tracking-wider mb-2">Retrieval</div>
                              <MetricBar label="Precision@k" value={num(r.retrieval_metrics?.precision_at_k)} color={CHART.cyan} />
                              <MetricBar label="Recall@k" value={num(r.retrieval_metrics?.recall_at_k)} color={CHART.green} />
                              <MetricBar label="MRR" value={num(r.retrieval_metrics?.mrr)} color={CHART.orange} />
                              <MetricBar label="nDCG@k" value={num(r.retrieval_metrics?.ndcg_at_k)} color={CHART.purple} />
                            </div>
                            <div>
                              <div className="text-[10px] text-slate-400 dark:text-slate-500 uppercase tracking-wider mb-2">Generation</div>
                              <MetricBar label="Faithfulness" value={num(r.generation_metrics?.faithfulness)} color={CHART.cyan} />
                              <MetricBar label="Relevance" value={num(r.generation_metrics?.relevance)} color={CHART.green} />
                              <MetricBar label="Correctness" value={num(r.generation_metrics?.correctness)} color={CHART.orange} />
                              <MetricBar label="Citation Acc" value={num(r.generation_metrics?.citation_accuracy)} color={CHART.purple} />
                            </div>
                          </>
                        )}
                      </div>

                      {/* Generation quality (shown for agent too) */}
                      {rAgent && Object.keys(r.generation_metrics || {}).length > 0 && (
                        <div className="mb-3.5">
                          <div className="text-[10px] text-slate-400 dark:text-slate-500 uppercase tracking-wider mb-2">Generation Quality</div>
                          <div className="grid grid-cols-4 gap-3">
                            <MetricBar label="Faithfulness" value={num(r.generation_metrics?.faithfulness)} color={CHART.cyan} />
                            <MetricBar label="Relevance" value={num(r.generation_metrics?.relevance)} color={CHART.green} />
                            <MetricBar label="Correctness" value={num(r.generation_metrics?.correctness)} color={CHART.orange} />
                            <MetricBar label="Citation" value={num(r.generation_metrics?.citation_accuracy)} color={CHART.purple} />
                          </div>
                        </div>
                      )}

                      {/* Expected vs Actual */}
                      <div className="grid grid-cols-2 gap-3 mb-3.5">
                        <div className="p-3 rounded-lg bg-white dark:bg-zinc-950 border border-slate-200 dark:border-slate-700">
                          <div className="text-[10px] text-slate-400 dark:text-slate-500 uppercase mb-1.5">Expected</div>
                          <div className="text-xs text-slate-600 dark:text-slate-400 leading-relaxed max-h-[100px] overflow-auto">{r.expected_output}</div>
                        </div>
                        <div className="p-3 rounded-lg bg-white dark:bg-zinc-950 border border-slate-200 dark:border-slate-700">
                          <div className="text-[10px] text-slate-400 dark:text-slate-500 uppercase mb-1.5">Actual</div>
                          <div className="text-xs text-slate-800 dark:text-slate-200 leading-relaxed max-h-[100px] overflow-auto">{r.actual_output || "No output"}</div>
                        </div>
                      </div>

                      {/* Tool calls */}
                      {(r.tool_calls_made || []).length > 0 && (
                        <div className="p-3 rounded-lg bg-white dark:bg-zinc-950 border border-purple-200 dark:border-purple-800 font-mono text-[11px] leading-relaxed max-h-[140px] overflow-auto">
                          <div className="text-[10px] text-purple-500 dark:text-purple-400 uppercase mb-1.5 font-sans font-semibold">Tool Calls ({r.tool_calls_made.length})</div>
                          {r.tool_calls_made.map((tc, j) => {
                            const tool = tc as { name?: string; args?: Record<string, unknown>; result?: string };
                            const argsStr = tool.args && Object.keys(tool.args).length > 0
                              ? ` (${Object.entries(tool.args).map(([k, v]) => `${k}=${JSON.stringify(v)}`).join(", ")})`
                              : "";
                            return (
                              <div key={j} className="text-slate-600 dark:text-slate-400">
                                <span className="text-purple-600 dark:text-purple-400 font-semibold">{tool.name}</span>
                                <span className="text-slate-400 dark:text-slate-500">{argsStr}</span>
                              </div>
                            );
                          })}
                        </div>
                      )}
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        </Section>
      )}

      {/* ── Analysis ── */}
      {analysis.length > 0 && (
        <Section title="Analysis">
          <div className="flex flex-col gap-2">
            {analysis.map((a, i) => (
              <div key={i} className="flex items-start gap-2.5 px-3.5 py-2.5 rounded-lg bg-slate-50 dark:bg-zinc-900 border border-slate-200 dark:border-slate-700">
                <span className={`text-base flex-shrink-0 leading-snug ${analysisStyles[a.variant]}`}>{a.icon}</span>
                <span className="text-[13px] text-slate-700 dark:text-slate-200 leading-relaxed">{a.text}</span>
              </div>
            ))}
          </div>
        </Section>
      )}
    </div>
  );
}
