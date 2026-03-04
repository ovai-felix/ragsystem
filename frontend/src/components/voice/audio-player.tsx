"use client";

import { useCallback, useEffect, useRef } from "react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Play, Square, Volume2 } from "lucide-react";

interface AudioPlayerProps {
  audioUrl?: string;
  isStreaming?: boolean;
  isGeneratingAudio?: boolean;
}

export function AudioPlayer({ audioUrl, isStreaming, isGeneratingAudio }: AudioPlayerProps) {
  const audioRef = useRef<HTMLAudioElement | null>(null);

  const handlePlay = useCallback(() => {
    if (!audioUrl) return;
    if (audioRef.current) {
      audioRef.current.pause();
      audioRef.current = null;
    }
    const audio = new Audio(audioUrl);
    audioRef.current = audio;
    audio.onerror = () => {
      toast.error("Failed to load audio");
    };
    audio.play().catch(() => {
      toast.error("Audio playback failed");
    });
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

  if (!audioUrl && !isStreaming && !isGeneratingAudio) return null;

  return (
    <div className="inline-flex items-center gap-1.5 mt-2">
      {isGeneratingAudio ? (
        <span className="text-xs text-muted-foreground flex items-center gap-1.5 px-2 py-1 rounded-md bg-muted/50">
          <Volume2 className="h-3 w-3 animate-pulse" />
          Generating audio...
        </span>
      ) : isStreaming ? (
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
