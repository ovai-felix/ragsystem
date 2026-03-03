"use client";

import { useEffect, useState, useCallback } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/lib/auth-context";
import { CallLogTable } from "@/components/call-log-table";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8002";

interface CallResult {
  contact_id: string;
  call_id: string;
  status: string;
  duration_seconds: number;
  summary: string;
  next_action: string;
  crm_updated: boolean;
  timestamp: string;
}

interface CampaignSummary {
  campaign_id: string;
  name: string;
  status: string;
}

export default function CallsPage() {
  const { token } = useAuth();
  const router = useRouter();
  const [campaigns, setCampaigns] = useState<CampaignSummary[]>([]);
  const [selectedCampaignId, setSelectedCampaignId] = useState<string>("");
  const [calls, setCalls] = useState<CallResult[]>([]);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!token) router.replace("/login");
  }, [token, router]);

  // Load campaigns list
  useEffect(() => {
    if (!token) return;
    fetch(`${API_URL}/agent/campaigns`, {
      headers: { Authorization: `Bearer ${token}` },
    })
      .then((r) => r.json())
      .then((data) => {
        setCampaigns(data);
        if (data.length > 0 && !selectedCampaignId) {
          setSelectedCampaignId(data[0].campaign_id);
        }
      })
      .catch(() => setCampaigns([]));
  }, [token, selectedCampaignId]);

  // Load calls for selected campaign
  const loadCalls = useCallback(async () => {
    if (!token || !selectedCampaignId) return;
    setLoading(true);
    try {
      const res = await fetch(`${API_URL}/agent/campaigns/${selectedCampaignId}/calls`, {
        headers: { Authorization: `Bearer ${token}` },
      });
      if (res.ok) {
        setCalls(await res.json());
      }
    } catch {
      setCalls([]);
    } finally {
      setLoading(false);
    }
  }, [token, selectedCampaignId]);

  useEffect(() => {
    loadCalls();
  }, [loadCalls]);

  if (!token) return null;

  // Aggregate stats
  const totalCalls = calls.length;
  const completed = calls.filter((c) => c.status === "completed").length;
  const totalDuration = calls.reduce((sum, c) => sum + c.duration_seconds, 0);
  const avgDuration = totalCalls > 0 ? totalDuration / totalCalls : 0;

  return (
    <div className="container mx-auto max-w-5xl py-8 px-4 space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold">Call Logs & Reports</h1>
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
          <button
            onClick={() => router.push("/agents")}
            className="text-sm text-muted-foreground hover:text-foreground"
          >
            Agents
          </button>
        </div>
      </div>

      {/* Campaign selector */}
      <div className="flex items-center gap-4">
        <label className="text-sm font-medium">Campaign:</label>
        <select
          value={selectedCampaignId}
          onChange={(e) => setSelectedCampaignId(e.target.value)}
          className="rounded border bg-background px-3 py-1.5 text-sm"
        >
          {campaigns.length === 0 && <option value="">No campaigns</option>}
          {campaigns.map((c) => (
            <option key={c.campaign_id} value={c.campaign_id}>
              {c.name} ({c.status})
            </option>
          ))}
        </select>
        <button
          onClick={loadCalls}
          className="text-xs px-3 py-1.5 rounded border hover:bg-muted transition-colors"
        >
          Refresh
        </button>
      </div>

      {/* Stats summary */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        <StatCard label="Total Calls" value={String(totalCalls)} />
        <StatCard label="Completed" value={String(completed)} />
        <StatCard
          label="Success Rate"
          value={totalCalls > 0 ? `${Math.round((completed / totalCalls) * 100)}%` : "—"}
        />
        <StatCard
          label="Avg Duration"
          value={avgDuration > 0 ? `${Math.round(avgDuration)}s` : "—"}
        />
      </div>

      {/* Call log table */}
      <div className="rounded-lg border p-4">
        <CallLogTable calls={calls} loading={loading} />
      </div>
    </div>
  );
}

function StatCard({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-lg border p-4">
      <p className="text-xs text-muted-foreground">{label}</p>
      <p className="text-2xl font-bold mt-1">{value}</p>
    </div>
  );
}
