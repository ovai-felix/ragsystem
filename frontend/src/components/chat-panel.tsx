"use client";

import { useRef, useEffect, useCallback, useState } from "react";
import { ScrollArea } from "@/components/ui/scroll-area";
import { ChatInput } from "@/components/chat-input";
import { ChatMessage } from "@/components/chat-message";
import { chatStreamFetch, voiceSTT, voiceChat, ApiError } from "@/lib/api";
import { agentQueryStream } from "@/lib/agent-api";
import { parseSSE } from "@/lib/sse";
import { useActivity } from "@/lib/activity-context";
import type { ChatMessage as ChatMessageType, ChatMode, Citation, AgentStepEvent, AgentSSEEvent, AgentConfirmation } from "@/lib/types";

interface ChatPanelProps {
  messages: ChatMessageType[];
  setMessages: React.Dispatch<React.SetStateAction<ChatMessageType[]>>;
  sessionId: string;
  setSessionId: (id: string) => void;
  isStreaming: boolean;
  setIsStreaming: (v: boolean) => void;
  debugMode: boolean;
  token: string;
  onAuthError: () => void;
  chatMode?: ChatMode;
  voiceId?: string | null;
  queryMode?: "standard" | "agent";
  onConfirmationRequired?: (confirmation: AgentConfirmation) => void;
  vertical?: string;
}

export function ChatPanel({
  messages,
  setMessages,
  sessionId,
  setSessionId,
  isStreaming,
  setIsStreaming,
  debugMode,
  token,
  onAuthError,
  chatMode = "text",
  voiceId = null,
  queryMode = "standard",
  onConfirmationRequired,
  vertical = "autotrader",
}: ChatPanelProps) {
  const bottomRef = useRef<HTMLDivElement>(null);
  const [isVoiceProcessing, setIsVoiceProcessing] = useState(false);
  const { addEvent } = useActivity();

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  const handleStandardSend = useCallback(
    async (query: string, assistantId: string) => {
      try {
        const res = await chatStreamFetch(query, sessionId, token);
        if (res.status === 401) {
          onAuthError();
          return;
        }
        if (!res.ok) throw new ApiError(res.status, await res.text());

        for await (const event of parseSSE(res)) {
          if (event.type === "sources") {
            setMessages((prev) =>
              prev.map((m) =>
                m.id === assistantId
                  ? {
                      ...m,
                      citations: event.citations,
                      rewritten_query: event.rewritten_query,
                      low_confidence: event.low_confidence,
                    }
                  : m,
              ),
            );
            if (event.session_id) setSessionId(event.session_id);
          } else if (event.type === "token") {
            setMessages((prev) =>
              prev.map((m) =>
                m.id === assistantId
                  ? { ...m, content: m.content + event.content }
                  : m,
              ),
            );
          } else if (event.type === "done") {
            setMessages((prev) =>
              prev.map((m) =>
                m.id === assistantId ? { ...m, isStreaming: false } : m,
              ),
            );
          }
        }
      } catch (err) {
        if (err instanceof ApiError && err.status === 401) {
          onAuthError();
          return;
        }
        setMessages((prev) =>
          prev.map((m) =>
            m.id === assistantId
              ? { ...m, content: "Error: Failed to get response.", isStreaming: false }
              : m,
          ),
        );
      }
    },
    [sessionId, token, onAuthError, setMessages, setSessionId],
  );

  const handleAgentSend = useCallback(
    async (query: string, assistantId: string) => {
      try {
        await agentQueryStream(
          token,
          { query, session_id: sessionId, vertical },
          (event: AgentSSEEvent) => {
            if (event.type === "step") {
              addEvent(event.data.use_case || "query", event.data);
              setMessages((prev) =>
                prev.map((m) =>
                  m.id === assistantId
                    ? { ...m, agentSteps: [...(m.agentSteps || []), event.data] }
                    : m,
                ),
              );
            } else if (event.type === "token") {
              setMessages((prev) =>
                prev.map((m) =>
                  m.id === assistantId
                    ? { ...m, content: m.content + event.data.content }
                    : m,
                ),
              );
            } else if (event.type === "done") {
              setMessages((prev) =>
                prev.map((m) =>
                  m.id === assistantId
                    ? { ...m, isStreaming: false }
                    : m,
                ),
              );
            } else if (event.type === "error") {
              setMessages((prev) =>
                prev.map((m) =>
                  m.id === assistantId
                    ? { ...m, content: `Error: ${event.data.error}`, isStreaming: false }
                    : m,
                ),
              );
            } else if (event.type === "clarify") {
              setMessages((prev) =>
                prev.map((m) =>
                  m.id === assistantId
                    ? { ...m, content: `Clarification needed: ${event.data.question}`, isStreaming: false }
                    : m,
                ),
              );
            } else if (event.type === "confirmation_required") {
              onConfirmationRequired?.(event.data);
            }
          },
          () => {
            setMessages((prev) =>
              prev.map((m) =>
                m.id === assistantId ? { ...m, isStreaming: false } : m,
              ),
            );
          },
        );
      } catch (err) {
        setMessages((prev) =>
          prev.map((m) =>
            m.id === assistantId
              ? { ...m, content: "Error: Agent query failed.", isStreaming: false }
              : m,
          ),
        );
      }
    },
    [sessionId, token, setMessages, addEvent, vertical],
  );

  const handleSend = useCallback(
    async (query: string) => {
      const userMsg: ChatMessageType = {
        id: crypto.randomUUID(),
        role: "user",
        content: query,
      };
      const assistantId = crypto.randomUUID();
      const assistantMsg: ChatMessageType = {
        id: assistantId,
        role: "assistant",
        content: "",
        isStreaming: true,
        agentSteps: queryMode === "agent" ? [] : undefined,
      };

      setMessages((prev) => [...prev, userMsg, assistantMsg]);
      setIsStreaming(true);

      try {
        if (queryMode === "agent") {
          await handleAgentSend(query, assistantId);
        } else {
          await handleStandardSend(query, assistantId);
        }
      } finally {
        setIsStreaming(false);
      }
    },
    [queryMode, setMessages, setIsStreaming, handleStandardSend, handleAgentSend],
  );

  const handleVoiceSend = useCallback(
    async (blob: Blob) => {
      setIsVoiceProcessing(true);
      setIsStreaming(true);

      try {
        if (chatMode === "both") {
          // "Both" mode: STT → text → feed into existing text pipeline
          const sttResult = await voiceSTT(blob, token);
          setIsVoiceProcessing(false);
          await handleSend(sttResult.text);
          return;
        }

        // Voice mode: POST to /voice/chat → get audio + transcript
        const res = await voiceChat(blob, sessionId, voiceId, token);
        if (res.status === 401) {
          onAuthError();
          return;
        }
        if (!res.ok) throw new ApiError(res.status, await res.text());

        const transcript = res.headers.get("X-Transcript") || "(voice input)";
        const newSessionId = res.headers.get("X-Session-Id");
        if (newSessionId) setSessionId(newSessionId);

        let citations: Citation[] = [];
        try {
          const citationsHeader = res.headers.get("X-Citations");
          if (citationsHeader) citations = JSON.parse(citationsHeader);
        } catch {
          // ignore parse errors
        }

        // Add user message (transcript)
        const userMsg: ChatMessageType = {
          id: crypto.randomUUID(),
          role: "user",
          content: transcript,
        };

        // Create audio URL from response
        const audioBlob = await res.blob();
        const audioUrl = URL.createObjectURL(audioBlob);

        const assistantMsg: ChatMessageType = {
          id: crypto.randomUUID(),
          role: "assistant",
          content: "(Voice response)",
          citations,
          audioUrl,
        };

        setMessages((prev) => [...prev, userMsg, assistantMsg]);
      } catch (err) {
        if (err instanceof ApiError && err.status === 401) {
          onAuthError();
          return;
        }
        const errorMsg: ChatMessageType = {
          id: crypto.randomUUID(),
          role: "assistant",
          content: "Error: Failed to process voice message.",
        };
        setMessages((prev) => [...prev, errorMsg]);
      } finally {
        setIsVoiceProcessing(false);
        setIsStreaming(false);
      }
    },
    [chatMode, sessionId, voiceId, token, onAuthError, handleSend, setMessages, setSessionId, setIsStreaming],
  );

  return (
    <div className="flex flex-1 flex-col h-full">
      <ScrollArea className="flex-1 p-4">
        {messages.length === 0 && (
          <div className="flex h-full items-center justify-center text-muted-foreground">
            <p>Send a message to start chatting</p>
          </div>
        )}
        <div className="space-y-4 max-w-3xl mx-auto">
          {messages.map((msg) => (
            <ChatMessage key={msg.id} message={msg} debugMode={debugMode} />
          ))}
          <div ref={bottomRef} />
        </div>
      </ScrollArea>
      <ChatInput
        onSend={handleSend}
        onVoiceMessage={handleVoiceSend}
        disabled={isStreaming}
        isVoiceProcessing={isVoiceProcessing}
        chatMode={chatMode}
      />
    </div>
  );
}
