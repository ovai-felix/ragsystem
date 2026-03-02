"use client";

import { useEffect, useState, useCallback } from "react";
import { getVoices } from "@/lib/api";
import type { VoiceInfo } from "@/lib/types";

interface VoiceSelectorProps {
  token: string;
  selectedVoiceId: string | null;
  onSelect: (voiceId: string) => void;
}

const CACHE_KEY = "rag_voices_cache";
const CACHE_TTL = 5 * 60 * 1000; // 5 minutes

export function VoiceSelector({
  token,
  selectedVoiceId,
  onSelect,
}: VoiceSelectorProps) {
  const [voices, setVoices] = useState<VoiceInfo[]>([]);
  const [loading, setLoading] = useState(false);

  const fetchVoices = useCallback(async () => {
    // Check cache
    try {
      const cached = localStorage.getItem(CACHE_KEY);
      if (cached) {
        const { data, ts } = JSON.parse(cached);
        if (Date.now() - ts < CACHE_TTL) {
          setVoices(data);
          return;
        }
      }
    } catch {
      // ignore cache errors
    }

    setLoading(true);
    try {
      const data = await getVoices(token);
      setVoices(data);
      localStorage.setItem(CACHE_KEY, JSON.stringify({ data, ts: Date.now() }));
    } catch {
      // silently fail — voices dropdown just stays empty
    } finally {
      setLoading(false);
    }
  }, [token]);

  useEffect(() => {
    fetchVoices();
  }, [fetchVoices]);

  // Group by provider
  const grouped = voices.reduce<Record<string, VoiceInfo[]>>((acc, v) => {
    const key = v.provider || "default";
    (acc[key] ??= []).push(v);
    return acc;
  }, {});

  return (
    <div className="space-y-1">
      <label htmlFor="voice-select" className="text-sm font-medium">
        Voice
      </label>
      <select
        id="voice-select"
        value={selectedVoiceId ?? ""}
        onChange={(e) => onSelect(e.target.value)}
        disabled={loading || voices.length === 0}
        className="w-full rounded-md border bg-background px-3 py-2 text-sm"
      >
        {voices.length === 0 && (
          <option value="">{loading ? "Loading..." : "No voices available"}</option>
        )}
        {Object.entries(grouped).map(([provider, items]) => (
          <optgroup key={provider} label={provider}>
            {items.map((v) => (
              <option key={v.voice_id} value={v.voice_id}>
                {v.name}{v.language ? ` (${v.language})` : ""}
              </option>
            ))}
          </optgroup>
        ))}
      </select>
    </div>
  );
}
