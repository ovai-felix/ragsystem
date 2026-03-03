"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/lib/auth-context";
import { ActivityLog } from "@/components/activity-log";

export default function ActivityPage() {
  const { token } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (!token) router.replace("/login");
  }, [token, router]);

  if (!token) return null;

  return (
    <div className="container mx-auto max-w-4xl py-8 px-4 h-[calc(100vh-4rem)] flex flex-col space-y-4">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold">Activity Log</h1>
          <p className="text-sm text-muted-foreground mt-1">
            Real-time agent step events across all use cases
          </p>
        </div>
        <button
          onClick={() => router.push("/agents")}
          className="text-sm text-muted-foreground hover:text-foreground"
        >
          Back to Agents
        </button>
      </div>

      <div className="flex-1 min-h-0">
        <ActivityLog />
      </div>
    </div>
  );
}
