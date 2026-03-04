"use client";

import { Badge } from "@/components/ui/badge";
import { Bug, AlertTriangle } from "lucide-react";

interface DebugPanelProps {
  rewrittenQuery?: string | null;
  lowConfidence?: boolean;
}

export function DebugPanel({ rewrittenQuery, lowConfidence }: DebugPanelProps) {
  if (!rewrittenQuery && !lowConfidence) return null;

  return (
    <div className="mt-3 rounded-lg border-dashed border border-border bg-muted/30 p-2 text-xs space-y-1">
      <div className="flex items-center gap-1.5 text-muted-foreground font-medium">
        <Bug className="h-3.5 w-3.5" />
        <span>Debug</span>
      </div>
      {lowConfidence && (
        <div className="flex items-center gap-1.5">
          <AlertTriangle className="h-3.5 w-3.5 text-destructive" />
          <Badge variant="destructive" className="text-xs">
            Low Confidence
          </Badge>
        </div>
      )}
      {rewrittenQuery && (
        <p className="text-muted-foreground">
          <span className="font-medium">Rewritten query:</span> {rewrittenQuery}
        </p>
      )}
    </div>
  );
}
