"use client";

import { useEffect, useState, useCallback } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/lib/auth-context";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8002";

interface AgentActivity {
  agent_id: string;
  use_case: string;
  status: string;
  step_count: number;
  query: string;
  created_at: string;
}

export default function AgentsPage() {
  const { token } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (!token) router.replace("/login");
  }, [token, router]);

  if (!token) return null;

  return (
    <div className="container mx-auto max-w-4xl py-8 px-4 space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold">Agent Dashboard</h1>
        <div className="flex gap-3">
          <button
            onClick={() => router.push("/chat")}
            className="text-sm text-muted-foreground hover:text-foreground"
          >
            Chat
          </button>
          <button
            onClick={() => router.push("/campaigns")}
            className="text-sm text-muted-foreground hover:text-foreground"
          >
            Campaigns
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <DashboardCard
          title="Query Resolution"
          description="Multi-step agentic RAG queries"
          href="/chat"
          label="UC1"
        />
        <DashboardCard
          title="Transfer Chain"
          description="Cross-collection orchestration"
          href="/chat"
          label="UC2"
        />
        <DashboardCard
          title="Outbound Campaigns"
          description="AI-powered outbound calling"
          href="/campaigns"
          label="UC3"
        />
        <DashboardCard
          title="Document Intake"
          description="Guided qualification & scheduling"
          href="/intake"
          label="UC4"
        />
        <DashboardCard
          title="After-Hours Agent"
          description="Autonomous call handling & reports"
          href="/morning-report"
          label="UC5"
        />
      </div>

      <div className="rounded-lg border p-6">
        <h2 className="text-lg font-semibold mb-4">How It Works</h2>
        <div className="space-y-3 text-sm text-muted-foreground">
          <div className="flex gap-3 items-start">
            <span className="shrink-0 w-6 h-6 rounded-full bg-blue-100 dark:bg-blue-900 flex items-center justify-center text-xs font-bold text-blue-700 dark:text-blue-300">1</span>
            <p><strong>Plan</strong> — The planner agent analyzes your query and decides which tools to use.</p>
          </div>
          <div className="flex gap-3 items-start">
            <span className="shrink-0 w-6 h-6 rounded-full bg-amber-100 dark:bg-amber-900 flex items-center justify-center text-xs font-bold text-amber-700 dark:text-amber-300">2</span>
            <p><strong>Execute</strong> — The executor runs the selected tool (RAG retrieval, CRM lookup, etc).</p>
          </div>
          <div className="flex gap-3 items-start">
            <span className="shrink-0 w-6 h-6 rounded-full bg-purple-100 dark:bg-purple-900 flex items-center justify-center text-xs font-bold text-purple-700 dark:text-purple-300">3</span>
            <p><strong>Reflect</strong> — The reflector evaluates results and decides if more information is needed.</p>
          </div>
          <div className="flex gap-3 items-start">
            <span className="shrink-0 w-6 h-6 rounded-full bg-green-100 dark:bg-green-900 flex items-center justify-center text-xs font-bold text-green-700 dark:text-green-300">4</span>
            <p><strong>Synthesize</strong> — When sufficient info is gathered, a final answer is produced.</p>
          </div>
        </div>
      </div>
    </div>
  );
}

function DashboardCard({
  title,
  description,
  href,
  label,
}: {
  title: string;
  description: string;
  href: string;
  label: string;
}) {
  const router = useRouter();

  return (
    <button
      onClick={() => router.push(href)}
      className="rounded-lg border p-4 text-left hover:bg-muted/50 transition-colors"
    >
      <div className="flex items-center gap-2 mb-2">
        <span className="text-xs px-2 py-0.5 rounded bg-primary/10 text-primary font-medium">
          {label}
        </span>
        <h3 className="font-medium">{title}</h3>
      </div>
      <p className="text-sm text-muted-foreground">{description}</p>
    </button>
  );
}
