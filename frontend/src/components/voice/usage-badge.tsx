"use client";

import { useEffect, useState, useCallback } from "react";
import { useRouter } from "next/navigation";
import { getVoiceUsage } from "@/lib/api";
import { Badge } from "@/components/ui/badge";

interface UsageBadgeProps {
  token: string;
}

export function UsageBadge({ token }: UsageBadgeProps) {
  const router = useRouter();
  const [cost, setCost] = useState<number | null>(null);

  const fetchUsage = useCallback(async () => {
    try {
      const data = await getVoiceUsage(token);
      setCost(data.total_estimated_cost);
    } catch {
      // silently fail
    }
  }, [token]);

  useEffect(() => {
    fetchUsage();
    // Refresh every 60s
    const interval = setInterval(fetchUsage, 60_000);
    return () => clearInterval(interval);
  }, [fetchUsage]);

  return (
    <button
      onClick={() => router.push("/usage")}
      className="flex items-center justify-between w-full text-sm hover:bg-accent rounded-md px-2 py-1.5 transition-colors"
    >
      <span className="text-muted-foreground">Voice Usage</span>
      <Badge variant="secondary" className="text-xs">
        {cost !== null ? `$${cost.toFixed(2)}` : "..."}
      </Badge>
    </button>
  );
}
