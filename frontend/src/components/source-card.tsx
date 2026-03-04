"use client";

import { useState } from "react";
import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from "@/components/ui/collapsible";
import { FileText, ChevronRight } from "lucide-react";
import type { Citation } from "@/lib/types";

interface SourceCardProps {
  citation: Citation;
}

export function SourceCard({ citation }: SourceCardProps) {
  const [open, setOpen] = useState(false);
  const filename = citation.source_path.split("/").pop() || citation.source_path;

  return (
    <Collapsible open={open} onOpenChange={setOpen}>
      <CollapsibleTrigger className="flex items-center gap-2 text-xs text-muted-foreground hover:bg-muted/60 hover:text-foreground transition-colors rounded-md px-2 py-1.5 w-full">
        <FileText className="h-3.5 w-3.5 shrink-0" />
        <span className="font-medium text-foreground">{filename}</span>
        <ChevronRight
          className={`h-3.5 w-3.5 ml-auto shrink-0 transition-transform duration-200 ${
            open ? "rotate-90" : ""
          }`}
        />
      </CollapsibleTrigger>
      <CollapsibleContent>
        <pre className="mt-1 ml-6 rounded-lg border border-border/50 bg-muted/30 p-2 text-xs overflow-x-auto whitespace-pre-wrap">
          {citation.snippet}
        </pre>
      </CollapsibleContent>
    </Collapsible>
  );
}
