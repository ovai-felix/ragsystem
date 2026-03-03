"use client";

import { useEffect, useState, useCallback } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/lib/auth-context";
import { CampaignBuilder } from "@/components/campaign-builder";
import { CampaignStatus } from "@/components/campaign-status";
import type { Campaign } from "@/lib/types";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8002";

export default function CampaignsPage() {
  const { token } = useAuth();
  const router = useRouter();
  const [campaigns, setCampaigns] = useState<Campaign[]>([]);
  const [showBuilder, setShowBuilder] = useState(false);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!token) router.replace("/login");
  }, [token, router]);

  const fetchCampaigns = useCallback(async () => {
    if (!token) return;
    try {
      const res = await fetch(`${API_URL}/agent/campaigns`, {
        headers: { Authorization: `Bearer ${token}` },
      });
      if (res.ok) {
        setCampaigns(await res.json());
      }
    } catch {
      // ignore
    } finally {
      setLoading(false);
    }
  }, [token]);

  useEffect(() => {
    fetchCampaigns();
  }, [fetchCampaigns]);

  if (!token) return null;

  return (
    <div className="container mx-auto max-w-3xl py-8 px-4 space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold">Campaigns</h1>
        <div className="flex gap-2">
          <button
            onClick={() => router.push("/chat")}
            className="text-sm text-muted-foreground hover:text-foreground"
          >
            Back to Chat
          </button>
          <button
            onClick={() => setShowBuilder(!showBuilder)}
            className="text-sm px-3 py-1.5 rounded bg-primary text-primary-foreground hover:bg-primary/90"
          >
            {showBuilder ? "Hide Builder" : "New Campaign"}
          </button>
        </div>
      </div>

      {showBuilder && (
        <div className="rounded-lg border p-4">
          <h2 className="text-lg font-semibold mb-4">Create Campaign</h2>
          <CampaignBuilder
            token={token}
            onCreated={() => {
              setShowBuilder(false);
              fetchCampaigns();
            }}
          />
        </div>
      )}

      {loading ? (
        <p className="text-muted-foreground text-sm">Loading campaigns...</p>
      ) : campaigns.length === 0 ? (
        <div className="text-center py-12 text-muted-foreground">
          <p className="text-lg">No campaigns yet</p>
          <p className="text-sm mt-1">Create your first outbound campaign to get started.</p>
        </div>
      ) : (
        <div className="space-y-4">
          {campaigns.map((campaign) => (
            <CampaignStatus
              key={campaign.campaign_id}
              campaign={campaign}
              token={token}
              onRefresh={fetchCampaigns}
            />
          ))}
        </div>
      )}
    </div>
  );
}
