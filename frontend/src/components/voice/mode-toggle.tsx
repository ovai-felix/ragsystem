"use client";

import { Type, Mic, MessageSquare } from "lucide-react";
import { Button } from "@/components/ui/button";
import type { ChatMode } from "@/lib/types";
import { cn } from "@/lib/utils";

interface ModeToggleProps {
  mode: ChatMode;
  onModeChange: (mode: ChatMode) => void;
}

const modes: { value: ChatMode; label: string; icon: typeof Type }[] = [
  { value: "text", label: "Text", icon: Type },
  { value: "voice", label: "Voice", icon: Mic },
  { value: "both", label: "Both", icon: MessageSquare },
];

export function ModeToggle({ mode, onModeChange }: ModeToggleProps) {
  return (
    <div className="flex items-center gap-1 rounded-lg border p-1">
      {modes.map(({ value, label, icon: Icon }) => (
        <Button
          key={value}
          variant="ghost"
          size="sm"
          className={cn(
            "h-7 gap-1 px-2 text-xs",
            mode === value && "bg-accent text-accent-foreground",
          )}
          onClick={() => onModeChange(value)}
        >
          <Icon className="h-3.5 w-3.5" />
          {label}
        </Button>
      ))}
    </div>
  );
}
