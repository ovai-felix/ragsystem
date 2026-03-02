"use client";

import { useEffect, useState, useCallback } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/lib/auth-context";
import { getVoiceUsage } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { ArrowLeft } from "lucide-react";
import type { VoiceUsageSummary, VoiceUsageRecord } from "@/lib/types";

export default function UsagePage() {
  const { token, logout } = useAuth();
  const router = useRouter();
  const [usage, setUsage] = useState<VoiceUsageSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!token) {
      router.replace("/login");
      return;
    }
  }, [token, router]);

  const fetchUsage = useCallback(async () => {
    if (!token) return;
    setLoading(true);
    setError(null);
    try {
      const data = await getVoiceUsage(token);
      setUsage(data);
    } catch (err) {
      setError("Failed to load usage data");
    } finally {
      setLoading(false);
    }
  }, [token]);

  useEffect(() => {
    fetchUsage();
  }, [fetchUsage]);

  if (!token) return null;

  // Compute provider breakdown from records
  const providerBreakdown: Record<string, { requests: number; cost: number; characters: number }> = {};
  if (usage?.records) {
    for (const r of usage.records) {
      const key = r.provider || "unknown";
      if (!providerBreakdown[key]) {
        providerBreakdown[key] = { requests: 0, cost: 0, characters: 0 };
      }
      providerBreakdown[key].requests++;
      providerBreakdown[key].cost += r.estimated_cost;
      providerBreakdown[key].characters += r.characters;
    }
  }

  return (
    <div className="min-h-screen bg-background">
      <header className="border-b px-4 py-3 flex items-center gap-3">
        <Button
          variant="ghost"
          size="icon"
          onClick={() => router.push("/chat")}
        >
          <ArrowLeft className="h-4 w-4" />
        </Button>
        <h1 className="text-lg font-semibold">Voice Usage</h1>
      </header>

      <main className="max-w-4xl mx-auto p-6 space-y-6">
        {loading && (
          <div className="text-center text-muted-foreground py-12">Loading usage data...</div>
        )}

        {error && (
          <div className="text-center text-destructive py-12">{error}</div>
        )}

        {usage && !loading && (
          <>
            {/* Summary cards */}
            <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
              <Card>
                <CardHeader className="pb-2">
                  <CardTitle className="text-sm font-medium text-muted-foreground">
                    Total Requests
                  </CardTitle>
                </CardHeader>
                <CardContent>
                  <div className="text-2xl font-bold">{usage.total_requests}</div>
                </CardContent>
              </Card>

              <Card>
                <CardHeader className="pb-2">
                  <CardTitle className="text-sm font-medium text-muted-foreground">
                    Audio Time
                  </CardTitle>
                </CardHeader>
                <CardContent>
                  <div className="text-2xl font-bold">
                    {usage.total_audio_seconds >= 60
                      ? `${(usage.total_audio_seconds / 60).toFixed(1)} min`
                      : `${usage.total_audio_seconds.toFixed(1)}s`}
                  </div>
                </CardContent>
              </Card>

              <Card>
                <CardHeader className="pb-2">
                  <CardTitle className="text-sm font-medium text-muted-foreground">
                    Characters
                  </CardTitle>
                </CardHeader>
                <CardContent>
                  <div className="text-2xl font-bold">
                    {usage.total_characters >= 1000
                      ? `${(usage.total_characters / 1000).toFixed(1)}K`
                      : usage.total_characters}
                  </div>
                </CardContent>
              </Card>

              <Card>
                <CardHeader className="pb-2">
                  <CardTitle className="text-sm font-medium text-muted-foreground">
                    Estimated Cost
                  </CardTitle>
                </CardHeader>
                <CardContent>
                  <div className="text-2xl font-bold">
                    ${usage.total_estimated_cost.toFixed(2)}
                  </div>
                </CardContent>
              </Card>
            </div>

            {/* Provider breakdown */}
            {Object.keys(providerBreakdown).length > 0 && (
              <Card>
                <CardHeader>
                  <CardTitle className="text-sm font-medium">Provider Breakdown</CardTitle>
                </CardHeader>
                <CardContent>
                  <div className="space-y-3">
                    {Object.entries(providerBreakdown).map(([provider, data]) => {
                      const pct = usage.total_requests
                        ? Math.round((data.requests / usage.total_requests) * 100)
                        : 0;
                      return (
                        <div key={provider} className="flex items-center justify-between">
                          <div className="flex items-center gap-2">
                            <span className="font-medium capitalize">{provider}</span>
                            <span className="text-xs text-muted-foreground">
                              {pct}% ({data.requests} requests)
                            </span>
                          </div>
                          <span className="text-sm font-medium">
                            ${data.cost.toFixed(2)}
                          </span>
                        </div>
                      );
                    })}
                  </div>
                </CardContent>
              </Card>
            )}

            {/* Recent activity */}
            <Card>
              <CardHeader>
                <CardTitle className="text-sm font-medium">Recent Activity</CardTitle>
              </CardHeader>
              <CardContent>
                {usage.records.length === 0 ? (
                  <p className="text-muted-foreground text-sm">No voice usage recorded yet.</p>
                ) : (
                  <div className="overflow-x-auto">
                    <table className="w-full text-sm">
                      <thead>
                        <tr className="border-b text-left text-muted-foreground">
                          <th className="pb-2 pr-4">Time</th>
                          <th className="pb-2 pr-4">Endpoint</th>
                          <th className="pb-2 pr-4">Provider</th>
                          <th className="pb-2 pr-4 text-right">Chars</th>
                          <th className="pb-2 pr-4 text-right">Audio</th>
                          <th className="pb-2 text-right">Cost</th>
                        </tr>
                      </thead>
                      <tbody>
                        {usage.records.map((r, i) => (
                          <tr key={i} className="border-b last:border-0">
                            <td className="py-2 pr-4 text-muted-foreground">
                              {formatTimestamp(r.timestamp)}
                            </td>
                            <td className="py-2 pr-4">{r.endpoint}</td>
                            <td className="py-2 pr-4 capitalize">{r.provider}</td>
                            <td className="py-2 pr-4 text-right">{r.characters}</td>
                            <td className="py-2 pr-4 text-right">
                              {r.audio_seconds > 0 ? `${r.audio_seconds.toFixed(1)}s` : "-"}
                            </td>
                            <td className="py-2 text-right">
                              {r.estimated_cost > 0 ? `$${r.estimated_cost.toFixed(4)}` : "-"}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
              </CardContent>
            </Card>
          </>
        )}
      </main>
    </div>
  );
}

function formatTimestamp(ts: string): string {
  try {
    const date = new Date(ts);
    return date.toLocaleString(undefined, {
      month: "short",
      day: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    });
  } catch {
    return ts;
  }
}
