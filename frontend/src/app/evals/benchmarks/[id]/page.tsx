"use client";

import { useEffect, useState, useCallback } from "react";
import { useParams } from "next/navigation";
import { useAuth } from "@/lib/auth-context";
import { getBenchmark, type BenchmarkDetail } from "@/lib/eval-api";
import { BenchmarkTerminal } from "@/app/evals/components/BenchmarkTerminal";
import { BenchmarkDashboard } from "./BenchmarkDashboard";
import { Button } from "@/components/ui/button";
import { Terminal, ChevronDown } from "lucide-react";

export default function BenchmarkDetailPage() {
  const { id } = useParams<{ id: string }>();
  const { token } = useAuth();
  const [benchmark, setBenchmark] = useState<BenchmarkDetail | null>(null);
  const [loading, setLoading] = useState(true);
  const [terminalOpen, setTerminalOpen] = useState(false);

  const load = useCallback(() => {
    if (token && id) getBenchmark(token, id).then(setBenchmark).finally(() => setLoading(false));
  }, [token, id]);

  useEffect(load, [load]);

  if (loading) return <div className="text-muted-foreground">Loading benchmark...</div>;
  if (!benchmark) return <div className="text-destructive">Benchmark not found</div>;

  const isRunning = benchmark.status === "running" || benchmark.status === "pending";

  return (
    <div className="max-w-5xl mx-auto space-y-6">
      {/* Live Terminal for running benchmarks */}
      {isRunning && token && id && (
        <BenchmarkTerminal benchmarkId={id} token={token} onComplete={load} />
      )}

      {/* Terminal toggle for completed benchmarks */}
      {!isRunning && (
        <>
          <Button
            variant="outline"
            size="sm"
            onClick={() => setTerminalOpen((o) => !o)}
          >
            <Terminal className="h-4 w-4 mr-1.5" />
            Terminal Logs
            <ChevronDown
              className={`h-4 w-4 ml-1.5 transition-transform duration-200 ${terminalOpen ? "rotate-180" : ""}`}
            />
          </Button>

          <div
            className={`overflow-hidden transition-all duration-300 ease-in-out ${
              terminalOpen ? "max-h-[500px] opacity-100" : "max-h-0 opacity-0"
            }`}
          >
            {token && id && (
              <BenchmarkTerminal benchmarkId={id} token={token} onComplete={load} />
            )}
          </div>
        </>
      )}

      {/* Dashboard */}
      <BenchmarkDashboard benchmark={benchmark} />
    </div>
  );
}
