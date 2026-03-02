"use client";

import { useState, useRef, useEffect } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { VoiceRecorder } from "@/components/voice/voice-recorder";
import type { ChatMode } from "@/lib/types";

interface ChatInputProps {
  onSend: (message: string) => void;
  onVoiceMessage?: (blob: Blob) => void;
  disabled?: boolean;
  isVoiceProcessing?: boolean;
  chatMode?: ChatMode;
}

export function ChatInput({
  onSend,
  onVoiceMessage,
  disabled,
  isVoiceProcessing,
  chatMode = "text",
}: ChatInputProps) {
  const [value, setValue] = useState("");
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    if (!disabled) inputRef.current?.focus();
  }, [disabled]);

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    const trimmed = value.trim();
    if (!trimmed || disabled) return;
    onSend(trimmed);
    setValue("");
  }

  const showMic = chatMode === "voice" || chatMode === "both";
  const showTextInput = chatMode === "text" || chatMode === "both";

  return (
    <form onSubmit={handleSubmit} className="flex gap-2 p-4 border-t items-center">
      {showTextInput && (
        <>
          <Input
            ref={inputRef}
            value={value}
            onChange={(e) => setValue(e.target.value)}
            placeholder="Ask a question..."
            disabled={disabled}
            className="flex-1"
          />
          <Button type="submit" disabled={disabled || !value.trim()}>
            Send
          </Button>
        </>
      )}
      {showMic && onVoiceMessage && (
        <VoiceRecorder
          onRecordingComplete={onVoiceMessage}
          disabled={disabled}
          isProcessing={isVoiceProcessing}
        />
      )}
    </form>
  );
}
