"use client";

import { cn } from "@/lib/utils";
import type { AgentStepEvent } from "@/lib/types";

interface AgentStepViewerProps {
  steps: AgentStepEvent[];
  isRunning: boolean;
}

const NODE_LABELS: Record<string, string> = {
  // UC1 — Query Resolution
  planner: "Planning",
  executor: "Executing",
  reflector: "Reflecting",
  synthesizer: "Synthesizing",
  clarify: "Clarifying",
  // UC4 — Document Intake
  classifier: "Classifying",
  interviewer: "Interviewing",
  eligibility: "Eligibility Check",
  scheduler: "Scheduling",
  // UC5 — After-Hours
  greeting_intent: "Intent Detection",
  triage: "Triage",
  resolve: "Resolving",
  capture: "Capturing",
  escalate: "Escalating",
  reporting: "Reporting",
};

const NODE_COLORS: Record<string, string> = {
  // UC1
  planner: "bg-blue-500",
  executor: "bg-amber-500",
  reflector: "bg-purple-500",
  synthesizer: "bg-green-500",
  clarify: "bg-orange-500",
  // UC4 — greens/teals
  classifier: "bg-green-600",
  interviewer: "bg-teal-500",
  eligibility: "bg-cyan-500",
  scheduler: "bg-emerald-500",
  // UC5 — roses/reds
  greeting_intent: "bg-rose-500",
  triage: "bg-red-500",
  resolve: "bg-pink-500",
  capture: "bg-rose-400",
  escalate: "bg-red-600",
  reporting: "bg-rose-600",
};

function StepDot({ node, active }: { node: string; active: boolean }) {
  return (
    <div
      className={cn(
        "w-3 h-3 rounded-full shrink-0",
        NODE_COLORS[node] || "bg-gray-400",
        active && "animate-pulse ring-2 ring-offset-2 ring-current",
      )}
    />
  );
}

export function AgentStepViewer({ steps, isRunning }: AgentStepViewerProps) {
  if (steps.length === 0 && !isRunning) return null;

  return (
    <div className="rounded-lg border bg-muted/30 p-3 my-2 text-xs space-y-2">
      <div className="flex items-center gap-2 text-muted-foreground font-medium">
        <span>Agent Steps</span>
        {isRunning && (
          <span className="inline-block w-2 h-2 rounded-full bg-green-500 animate-pulse" />
        )}
      </div>

      <div className="space-y-1.5">
        {steps.map((step, i) => {
          const isLast = i === steps.length - 1;
          return (
            <div key={i} className="flex items-start gap-2">
              <StepDot node={step.node} active={isLast && isRunning} />
              <div className="flex-1 min-w-0">
                <span className="font-medium text-foreground">
                  {NODE_LABELS[step.node] || step.node}
                </span>

                {step.tool && (
                  <span className="ml-1.5 text-muted-foreground">
                    → {step.tool}
                  </span>
                )}

                {step.action && step.node === "planner" && (
                  <span className="ml-1.5 px-1.5 py-0.5 rounded bg-muted text-muted-foreground">
                    {step.action}
                  </span>
                )}

                {step.verdict && (
                  <span
                    className={cn(
                      "ml-1.5 px-1.5 py-0.5 rounded",
                      step.verdict === "sufficient"
                        ? "bg-green-100 text-green-700 dark:bg-green-900 dark:text-green-300"
                        : "bg-yellow-100 text-yellow-700 dark:bg-yellow-900 dark:text-yellow-300",
                    )}
                  >
                    {step.verdict}
                  </span>
                )}

                {step.summary && (
                  <p className="text-muted-foreground mt-0.5 truncate">
                    {step.summary}
                  </p>
                )}

                {step.error && (
                  <p className="text-red-500 mt-0.5">{step.error}</p>
                )}

                {step.latency_ms != null && step.latency_ms > 0 && (
                  <span className="text-muted-foreground ml-1">
                    ({step.latency_ms.toFixed(0)}ms)
                  </span>
                )}

                {step.awaiting_confirmation && (
                  <span className="ml-1.5 px-1.5 py-0.5 rounded bg-orange-100 text-orange-700 dark:bg-orange-900 dark:text-orange-300">
                    awaiting approval
                  </span>
                )}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
