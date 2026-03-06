"use client";

import { useEffect, useRef, useState } from "react";
import { Card } from "@/components/ui/card";
import { getBenchmarkLogs, getBenchmarkProgress, type RunLogEntry, type BenchmarkProgress } from "@/lib/eval-api";

interface BenchmarkTerminalProps {
  benchmarkId: string;
  token: string;
  onComplete?: () => void;
}

export function BenchmarkTerminal({ benchmarkId, token, onComplete }: BenchmarkTerminalProps) {
  const [logs, setLogs] = useState<RunLogEntry[]>([]);
  const [progress, setProgress] = useState<BenchmarkProgress | null>(null);
  const bottomRef = useRef<HTMLDivElement>(null);
  const lastSeqRef = useRef(0);

  useEffect(() => {
    let active = true;

    const poll = async () => {
      if (!active) return;
      try {
        const [newLogs, prog] = await Promise.all([
          getBenchmarkLogs(token, benchmarkId, lastSeqRef.current),
          getBenchmarkProgress(token, benchmarkId),
        ]);
        if (!active) return;

        if (newLogs.length > 0) {
          setLogs((prev) => [...prev, ...newLogs]);
          lastSeqRef.current = Math.max(...newLogs.map((l) => l.seq));
        }
        setProgress(prog);

        if (prog.status === "completed" || prog.status === "failed") {
          onComplete?.();
          return;
        }
      } catch {
        // ignore polling errors
      }

      if (active) setTimeout(poll, 1500);
    };

    poll();
    return () => { active = false; };
  }, [benchmarkId, token, onComplete]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [logs]);

  const pct = progress && progress.total_queries > 0
    ? Math.round((progress.completed_queries / progress.total_queries) * 100)
    : 0;

  return (
    <Card className="bg-zinc-950 text-zinc-200 font-mono text-xs overflow-hidden">
      {/* Progress bar */}
      {progress && progress.status === "running" && (
        <div className="px-3 pt-3 pb-1">
          <div className="flex justify-between text-zinc-400 mb-1">
            <span>Progress: {progress.completed_queries}/{progress.total_queries}</span>
            <span>{pct}%</span>
          </div>
          <div className="h-1.5 bg-zinc-800 rounded-full overflow-hidden">
            <div
              className="h-full bg-blue-500 rounded-full transition-all duration-500"
              style={{ width: `${pct}%` }}
            />
          </div>
        </div>
      )}

      {/* Log output */}
      <div className="max-h-[300px] overflow-y-auto p-3 space-y-0.5">
        {logs.length === 0 && (
          <div className="text-zinc-500">Waiting for logs...</div>
        )}
        {logs.map((log) => (
          <div key={log.seq} className="leading-relaxed">
            <span className={
              log.level === "ERROR" ? "text-red-400" :
              log.level === "WARNING" ? "text-yellow-400" :
              log.message.includes("pass") || log.message.includes("PASSED") ? "text-green-400" :
              log.message.includes("FAIL") ? "text-red-400" :
              "text-zinc-300"
            }>
              {log.message}
            </span>
          </div>
        ))}
        <div ref={bottomRef} />
      </div>

      {/* Status footer */}
      {progress && (progress.status === "completed" || progress.status === "failed") && (
        <div className={`px-3 py-2 border-t border-zinc-800 ${progress.status === "completed" ? "text-green-400" : "text-red-400"}`}>
          {progress.status === "completed" ? `Completed — Score: ${progress.score?.toFixed(3) ?? "--"}` : "Failed"}
        </div>
      )}
    </Card>
  );
}
