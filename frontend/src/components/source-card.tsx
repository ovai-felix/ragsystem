"use client";

import { useState } from "react";
import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from "@/components/ui/collapsible";
import type { Citation } from "@/lib/types";

interface SourceCardProps {
  citation: Citation;
}

export function SourceCard({ citation }: SourceCardProps) {
  const [open, setOpen] = useState(false);
  const filename = citation.source_path.split("/").pop() || citation.source_path;

  return (
    <Collapsible open={open} onOpenChange={setOpen}>
      <CollapsibleTrigger className="flex items-center gap-2 text-xs text-muted-foreground hover:text-foreground transition-colors">
        <span>{open ? "v" : ">"}</span>
        <span className="font-mono">{filename}</span>
      </CollapsibleTrigger>
      <CollapsibleContent>
        <pre className="mt-1 rounded bg-background p-2 text-xs overflow-x-auto whitespace-pre-wrap">
          {citation.snippet}
        </pre>
      </CollapsibleContent>
    </Collapsible>
  );
}
