"use client";

import { cn } from "@/lib/utils";
import { SourceCard } from "@/components/source-card";
import { DebugPanel } from "@/components/debug-panel";
import { AudioPlayer } from "@/components/voice/audio-player";
import { AgentStepViewer } from "@/components/agent-step-viewer";
import type { ChatMessage as ChatMessageType } from "@/lib/types";

interface ChatMessageProps {
  message: ChatMessageType;
  debugMode: boolean;
}

export function ChatMessage({ message, debugMode }: ChatMessageProps) {
  const isUser = message.role === "user";

  return (
    <div className={cn("flex", isUser ? "justify-end" : "justify-start")}>
      <div
        className={cn(
          "max-w-[85%] rounded-lg px-4 py-3",
          isUser
            ? "bg-primary text-primary-foreground"
            : "bg-muted",
        )}
      >
        <div className="whitespace-pre-wrap text-sm">{message.content}</div>

        {message.isStreaming && (
          <span className="inline-block w-2 h-4 ml-1 bg-current animate-pulse" />
        )}

        {!isUser && message.citations && message.citations.length > 0 && (
          <div className="mt-3 space-y-2">
            {message.citations.map((citation, i) => (
              <SourceCard key={`${citation.chunk_id}-${i}`} citation={citation} />
            ))}
          </div>
        )}

        {!isUser && message.agentSteps && message.agentSteps.length > 0 && (
          <AgentStepViewer
            steps={message.agentSteps}
            isRunning={message.isStreaming ?? false}
          />
        )}

        {!isUser && message.audioUrl && (
          <AudioPlayer audioUrl={message.audioUrl} />
        )}

        {!isUser && debugMode && (
          <DebugPanel
            rewrittenQuery={message.rewritten_query}
            lowConfidence={message.low_confidence}
          />
        )}
      </div>
    </div>
  );
}
