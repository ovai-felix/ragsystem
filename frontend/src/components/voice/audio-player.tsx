"use client";

import { useCallback, useEffect, useRef } from "react";
import { Button } from "@/components/ui/button";
import { Play, Square } from "lucide-react";

interface AudioPlayerProps {
  audioUrl?: string;
  isStreaming?: boolean;
}

export function AudioPlayer({ audioUrl, isStreaming }: AudioPlayerProps) {
  const audioRef = useRef<HTMLAudioElement | null>(null);

  const handlePlay = useCallback(() => {
    if (!audioUrl) return;
    if (audioRef.current) {
      audioRef.current.pause();
      audioRef.current = null;
    }
    const audio = new Audio(audioUrl);
    audioRef.current = audio;
    audio.play();
  }, [audioUrl]);

  const handleStop = useCallback(() => {
    if (audioRef.current) {
      audioRef.current.pause();
      audioRef.current.currentTime = 0;
      audioRef.current = null;
    }
  }, []);

  useEffect(() => {
    return () => {
      audioRef.current?.pause();
    };
  }, []);

  if (!audioUrl && !isStreaming) return null;

  return (
    <div className="inline-flex items-center gap-1 mt-1">
      {isStreaming ? (
        <span className="text-xs text-muted-foreground flex items-center gap-1">
          <span className="inline-block h-2 w-2 rounded-full bg-green-500 animate-pulse" />
          Playing audio...
        </span>
      ) : audioUrl ? (
        <>
          <Button
            variant="ghost"
            size="icon"
            className="h-6 w-6"
            onClick={handlePlay}
            title="Play audio"
          >
            <Play className="h-3 w-3" />
          </Button>
          <Button
            variant="ghost"
            size="icon"
            className="h-6 w-6"
            onClick={handleStop}
            title="Stop audio"
          >
            <Square className="h-3 w-3" />
          </Button>
        </>
      ) : null}
    </div>
  );
}
