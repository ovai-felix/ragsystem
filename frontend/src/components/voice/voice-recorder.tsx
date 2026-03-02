"use client";

import { useCallback } from "react";
import { Button } from "@/components/ui/button";
import { Mic, MicOff, Loader2 } from "lucide-react";
import { useAudioRecorder } from "@/hooks/use-audio-recorder";
import { cn } from "@/lib/utils";

interface VoiceRecorderProps {
  onRecordingComplete: (blob: Blob) => void;
  disabled?: boolean;
  isProcessing?: boolean;
  onChunk?: (chunk: Blob) => void;
}

export function VoiceRecorder({
  onRecordingComplete,
  disabled,
  isProcessing,
  onChunk,
}: VoiceRecorderProps) {
  const { startRecording, stopRecording, isRecording, error } =
    useAudioRecorder({ onChunk });

  const handleClick = useCallback(async () => {
    if (isRecording) {
      const blob = await stopRecording();
      if (blob) onRecordingComplete(blob);
    } else {
      await startRecording();
    }
  }, [isRecording, startRecording, stopRecording, onRecordingComplete]);

  if (isProcessing) {
    return (
      <Button variant="ghost" size="icon" disabled>
        <Loader2 className="h-5 w-5 animate-spin" />
      </Button>
    );
  }

  return (
    <div className="flex items-center gap-1">
      <Button
        type="button"
        variant={isRecording ? "destructive" : "ghost"}
        size="icon"
        disabled={disabled}
        onClick={handleClick}
        title={isRecording ? "Stop recording" : "Start recording"}
        className={cn(isRecording && "animate-pulse")}
      >
        {isRecording ? (
          <MicOff className="h-5 w-5" />
        ) : (
          <Mic className="h-5 w-5" />
        )}
      </Button>
      {error && (
        <span className="text-xs text-destructive">{error}</span>
      )}
    </div>
  );
}
