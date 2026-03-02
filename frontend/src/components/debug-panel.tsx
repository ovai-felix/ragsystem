"use client";

import { Badge } from "@/components/ui/badge";

interface DebugPanelProps {
  rewrittenQuery?: string | null;
  lowConfidence?: boolean;
}

export function DebugPanel({ rewrittenQuery, lowConfidence }: DebugPanelProps) {
  if (!rewrittenQuery && !lowConfidence) return null;

  return (
    <div className="mt-3 rounded border bg-background p-2 text-xs space-y-1">
      {lowConfidence && (
        <Badge variant="destructive" className="text-[10px]">
          Low Confidence
        </Badge>
      )}
      {rewrittenQuery && (
        <p className="text-muted-foreground">
          <span className="font-medium">Rewritten query:</span> {rewrittenQuery}
        </p>
      )}
    </div>
  );
}
