"use client";

import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { getSources, deleteSource } from "@/lib/api";
import type { SourceListItem } from "@/lib/types";

interface SourcesListProps {
  token: string;
  refreshKey: number;
  vertical?: string;
}

export function SourcesList({ token, refreshKey, vertical }: SourcesListProps) {
  const [sources, setSources] = useState<SourceListItem[]>([]);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    async function load() {
      setLoading(true);
      try {
        const data = await getSources(token, vertical);
        setSources(data);
      } catch {
        // silently fail on load
      } finally {
        setLoading(false);
      }
    }
    load();
  }, [token, refreshKey, vertical]);

  async function handleDelete(sourcePath: string) {
    try {
      await deleteSource(sourcePath, token);
      setSources((prev) => prev.filter((s) => s.source_path !== sourcePath));
      toast.success("Source deleted");
    } catch {
      toast.error("Delete failed");
    }
  }

  return (
    <div>
      <p className="text-sm font-medium mb-2">
        Sources {sources.length > 0 && `(${sources.length})`}
      </p>
      {loading && <p className="text-xs text-muted-foreground">Loading...</p>}
      {!loading && sources.length === 0 && (
        <p className="text-xs text-muted-foreground">No documents ingested</p>
      )}
      <ul className="space-y-1">
        {sources.map((s) => {
          const filename = s.source_path.split("/").pop() || s.source_path;
          return (
            <li
              key={s.source_path}
              className="flex items-center justify-between text-xs gap-1"
            >
              <span className="truncate" title={s.source_path}>
                {filename}
              </span>
              <Button
                variant="ghost"
                size="sm"
                className="h-6 px-2 text-xs text-destructive hover:text-destructive"
                onClick={() => handleDelete(s.source_path)}
              >
                x
              </Button>
            </li>
          );
        })}
      </ul>
    </div>
  );
}
