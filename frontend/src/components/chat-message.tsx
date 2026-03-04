"use client";

import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { cn } from "@/lib/utils";
import { SourceCard } from "@/components/source-card";
import { DebugPanel } from "@/components/debug-panel";
import { AudioPlayer } from "@/components/voice/audio-player";
import { AgentStepViewer } from "@/components/agent-step-viewer";
import { User, Bot } from "lucide-react";
import type { ChatMessage as ChatMessageType } from "@/lib/types";

interface ChatMessageProps {
  message: ChatMessageType;
  debugMode: boolean;
}

export function ChatMessage({ message, debugMode }: ChatMessageProps) {
  const isUser = message.role === "user";

  return (
    <div
      className={cn(
        "flex gap-3 animate-[slideUp_0.3s_ease-out]",
        isUser ? "flex-row-reverse" : "flex-row",
      )}
    >
      {/* Avatar */}
      <div
        className={cn(
          "w-8 h-8 rounded-full shrink-0 flex items-center justify-center",
          isUser
            ? "bg-primary text-primary-foreground"
            : "bg-muted border border-border",
        )}
      >
        {isUser ? <User className="h-4 w-4" /> : <Bot className="h-4 w-4" />}
      </div>

      {/* Bubble */}
      <div
        className={cn(
          "max-w-[85%] px-4 py-3",
          isUser
            ? "bg-primary text-primary-foreground rounded-2xl rounded-tr-sm"
            : "bg-card border border-border shadow-sm rounded-2xl rounded-tl-sm",
        )}
      >
        {isUser ? (
          <div className="whitespace-pre-wrap text-sm">{message.content}</div>
        ) : (
          <div className="prose-chat">
            <ReactMarkdown remarkPlugins={[remarkGfm]}>
              {message.content}
            </ReactMarkdown>
          </div>
        )}

        {message.isStreaming && (
          <span
            className="inline-block w-1.5 h-4 ml-1 rounded-sm bg-current animate-[blink_1s_steps(2)_infinite]"
          />
        )}

        {!isUser && message.citations && message.citations.length > 0 && (
          <div className="mt-3 pt-3 border-t border-border/50 space-y-1">
            <p className="text-xs font-medium text-muted-foreground mb-1">Sources</p>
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

        {!isUser && (message.audioUrl || message.isGeneratingAudio) && (
          <AudioPlayer audioUrl={message.audioUrl} isGeneratingAudio={message.isGeneratingAudio} />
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
