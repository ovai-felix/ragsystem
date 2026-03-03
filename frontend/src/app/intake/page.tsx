"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/lib/auth-context";
import { IntakeForm } from "@/components/intake-form";
import { VerticalSelector } from "@/components/vertical-selector";
import { usePersistedState } from "@/lib/use-persisted-state";
import type { VerticalId } from "@/lib/types";

export default function IntakePage() {
  const { token } = useAuth();
  const router = useRouter();
  const [vertical, setVertical] = usePersistedState<VerticalId>("rag_vertical", "autotrader");

  useEffect(() => {
    if (!token) router.replace("/login");
  }, [token, router]);

  if (!token) return null;

  return (
    <div className="container mx-auto max-w-2xl py-8 px-4 space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold">Document Intake</h1>
          <p className="text-sm text-muted-foreground mt-1">
            Guided qualification and appointment scheduling
          </p>
        </div>
        <div className="flex items-center gap-3">
          <VerticalSelector vertical={vertical} onVerticalChange={setVertical} />
          <button
            onClick={() => router.push("/agents")}
            className="text-sm text-muted-foreground hover:text-foreground"
          >
            Back to Agents
          </button>
        </div>
      </div>

      <IntakeForm token={token} vertical={vertical} />
    </div>
  );
}
