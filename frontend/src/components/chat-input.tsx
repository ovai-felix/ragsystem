"use client";

import { useState, useRef, useEffect } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { VoiceRecorder } from "@/components/voice/voice-recorder";
import { SendHorizontal } from "lucide-react";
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
    <div className="bg-background/80 backdrop-blur-sm p-4 border-t">
      <form
        onSubmit={handleSubmit}
        className="flex gap-2 items-center rounded-2xl border bg-card shadow-sm max-w-3xl mx-auto px-4 py-2"
      >
        {showTextInput && (
          <>
            <Input
              ref={inputRef}
              value={value}
              onChange={(e) => setValue(e.target.value)}
              placeholder="Ask a question..."
              disabled={disabled}
              className="flex-1 border-0 bg-transparent shadow-none focus-visible:ring-0"
            />
            <Button
              type="submit"
              size="icon"
              disabled={disabled || !value.trim()}
              className="rounded-xl shrink-0"
            >
              <SendHorizontal className="h-4 w-4" />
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
    </div>
  );
}
