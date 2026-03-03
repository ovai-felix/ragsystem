"use client";

import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";
import type { Campaign } from "@/lib/types";

interface CampaignStatusProps {
  campaign: Campaign;
  token: string;
  onRefresh: () => void;
}

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8002";

const STATUS_COLORS: Record<string, string> = {
  draft: "bg-gray-100 text-gray-700 dark:bg-gray-800 dark:text-gray-300",
  running: "bg-green-100 text-green-700 dark:bg-green-900 dark:text-green-300",
  paused: "bg-yellow-100 text-yellow-700 dark:bg-yellow-900 dark:text-yellow-300",
  completed: "bg-blue-100 text-blue-700 dark:bg-blue-900 dark:text-blue-300",
  cancelled: "bg-red-100 text-red-700 dark:bg-red-900 dark:text-red-300",
};

export function CampaignStatus({ campaign, token, onRefresh }: CampaignStatusProps) {
  const progress =
    campaign.total_count > 0
      ? Math.round((campaign.completed_count / campaign.total_count) * 100)
      : 0;

  const handleAction = async (action: "start" | "pause" | "cancel") => {
    try {
      await fetch(`${API_URL}/agent/campaigns/${campaign.campaign_id}/${action}`, {
        method: "POST",
        headers: {
          Authorization: `Bearer ${token}`,
          "Content-Type": "application/json",
        },
      });
      onRefresh();
    } catch (err) {
      console.error(`Campaign ${action} failed:`, err);
    }
  };

  return (
    <div className="rounded-lg border p-4 space-y-3">
      <div className="flex items-center justify-between">
        <h3 className="font-medium">{campaign.name}</h3>
        <span
          className={cn(
            "text-xs px-2 py-0.5 rounded-full",
            STATUS_COLORS[campaign.status] || STATUS_COLORS.draft,
          )}
        >
          {campaign.status}
        </span>
      </div>

      {campaign.description && (
        <p className="text-sm text-muted-foreground">{campaign.description}</p>
      )}

      <div className="space-y-1">
        <div className="flex justify-between text-xs text-muted-foreground">
          <span>Progress</span>
          <span>
            {campaign.completed_count}/{campaign.total_count} ({progress}%)
          </span>
        </div>
        <div className="w-full bg-muted rounded-full h-2">
          <div
            className="bg-primary h-2 rounded-full transition-all"
            style={{ width: `${progress}%` }}
          />
        </div>
      </div>

      <div className="flex gap-2">
        {campaign.status === "draft" && (
          <Button size="sm" onClick={() => handleAction("start")}>
            Start
          </Button>
        )}
        {campaign.status === "running" && (
          <Button size="sm" variant="outline" onClick={() => handleAction("pause")}>
            Pause
          </Button>
        )}
        {campaign.status === "paused" && (
          <Button size="sm" onClick={() => handleAction("start")}>
            Resume
          </Button>
        )}
        {["draft", "running", "paused"].includes(campaign.status) && (
          <Button
            size="sm"
            variant="destructive"
            onClick={() => handleAction("cancel")}
          >
            Cancel
          </Button>
        )}
      </div>
    </div>
  );
}
