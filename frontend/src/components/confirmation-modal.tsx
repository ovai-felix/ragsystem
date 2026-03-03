"use client";

import { useState } from "react";
import { Button } from "@/components/ui/button";
import type { AgentConfirmation } from "@/lib/types";

interface ConfirmationModalProps {
  confirmation: AgentConfirmation;
  onApprove: () => void;
  onReject: () => void;
}

export function ConfirmationModal({
  confirmation,
  onApprove,
  onReject,
}: ConfirmationModalProps) {
  const [loading, setLoading] = useState(false);

  const handleApprove = async () => {
    setLoading(true);
    onApprove();
  };

  const handleReject = async () => {
    setLoading(true);
    onReject();
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50">
      <div className="bg-background rounded-lg shadow-lg p-6 max-w-md w-full mx-4 space-y-4">
        <h3 className="text-lg font-semibold">Action Requires Approval</h3>

        <div className="space-y-2 text-sm">
          <p className="text-muted-foreground">{confirmation.description}</p>

          <div className="rounded border bg-muted/30 p-3 space-y-1">
            <div>
              <span className="font-medium">Tool:</span>{" "}
              <code className="text-xs bg-muted px-1 py-0.5 rounded">
                {confirmation.tool_name}
              </code>
            </div>
            {Object.entries(confirmation.tool_args).map(([key, value]) => (
              <div key={key}>
                <span className="font-medium">{key}:</span>{" "}
                <span className="text-muted-foreground">{String(value)}</span>
              </div>
            ))}
          </div>
        </div>

        <div className="flex gap-3 justify-end">
          <Button
            variant="outline"
            onClick={handleReject}
            disabled={loading}
          >
            Reject
          </Button>
          <Button
            onClick={handleApprove}
            disabled={loading}
          >
            Approve
          </Button>
        </div>
      </div>
    </div>
  );
}
