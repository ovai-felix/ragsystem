"use client";

import type { VerticalId } from "@/lib/types";
import { VERTICAL_OPTIONS } from "@/lib/types";

interface VerticalSelectorProps {
  vertical: VerticalId;
  onVerticalChange: (v: VerticalId) => void;
}

export function VerticalSelector({ vertical, onVerticalChange }: VerticalSelectorProps) {
  return (
    <select
      value={vertical}
      onChange={(e) => onVerticalChange(e.target.value as VerticalId)}
      className="text-xs px-2 py-1 rounded-md border bg-background text-foreground cursor-pointer focus:outline-none focus:ring-1 focus:ring-primary"
    >
      {VERTICAL_OPTIONS.map((opt) => (
        <option key={opt.id} value={opt.id}>
          {opt.display_name}
        </option>
      ))}
    </select>
  );
}
