"use client";

import { useRef, useEffect, useCallback, useState } from "react";
import { ScrollArea } from "@/components/ui/scroll-area";
import { ChatInput } from "@/components/chat-input";
import { ChatMessage } from "@/components/chat-message";
import { chatStreamFetch, voiceSTT, voiceChat, voiceTTS, ApiError } from "@/lib/api";
import { agentQueryStream } from "@/lib/agent-api";
import { parseSSE } from "@/lib/sse";
import { useActivity } from "@/lib/activity-context";
import { MessageSquareText } from "lucide-react";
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

const SUGGESTIONS = [
  "Summarize my uploaded documents",
  "What are the key topics covered?",
  "Find important details and dates",
];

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
  const lastAssistantTextRef = useRef<string>("");
  const { addEvent } = useActivity();

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  const handleStandardSend = useCallback(
    async (query: string, assistantId: string): Promise<string> => {
      let fullText = "";
      try {
        const res = await chatStreamFetch(query, sessionId, token);
        if (res.status === 401) {
          onAuthError();
          return "";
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
            fullText += event.content;
            lastAssistantTextRef.current = fullText;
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
          return "";
        }
        setMessages((prev) =>
          prev.map((m) =>
            m.id === assistantId
              ? { ...m, content: "Error: Failed to get response.", isStreaming: false }
              : m,
          ),
        );
      }
      return fullText;
    },
    [sessionId, token, onAuthError, setMessages, setSessionId],
  );

  const handleAgentSend = useCallback(
    async (query: string, assistantId: string): Promise<string> => {
      let fullText = "";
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
              fullText += event.data.content;
              lastAssistantTextRef.current = fullText;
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
              const clarifyText = `Clarification needed: ${event.data.question}`;
              lastAssistantTextRef.current = clarifyText;
              setMessages((prev) =>
                prev.map((m) =>
                  m.id === assistantId
                    ? { ...m, content: clarifyText, isStreaming: false }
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
      return fullText;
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
      lastAssistantTextRef.current = "";

      try {
        if (queryMode === "agent") {
          await handleAgentSend(query, assistantId);
        } else {
          await handleStandardSend(query, assistantId);
        }

        // Generate TTS audio in "both" or "voice" mode
        const responseText = lastAssistantTextRef.current;
        if ((chatMode === "both" || chatMode === "voice") && responseText) {
          setMessages((prev) =>
            prev.map((m) =>
              m.id === assistantId ? { ...m, isGeneratingAudio: true } : m,
            ),
          );
          try {
            const ttsRes = await voiceTTS(responseText, voiceId ?? null, token);
            if (ttsRes.ok) {
              const audioBlob = await ttsRes.blob();
              if (audioBlob.size > 0) {
                const audioUrl = URL.createObjectURL(audioBlob);
                setMessages((prev) =>
                  prev.map((m) =>
                    m.id === assistantId ? { ...m, audioUrl, isGeneratingAudio: false } : m,
                  ),
                );
                const audio = new Audio(audioUrl);
                audio.play().catch(() => {});
              }
            }
          } catch {
            // TTS failed silently — text response is still available
          } finally {
            setMessages((prev) =>
              prev.map((m) =>
                m.id === assistantId ? { ...m, isGeneratingAudio: false } : m,
              ),
            );
          }
        }
      } finally {
        setIsStreaming(false);
      }
    },
    [queryMode, chatMode, voiceId, token, setMessages, setIsStreaming, handleStandardSend, handleAgentSend],
  );

  const handleVoiceSend = useCallback(
    async (blob: Blob) => {
      setIsVoiceProcessing(true);
      setIsStreaming(true);

      try {
        if (chatMode === "both") {
          const sttResult = await voiceSTT(blob, token);
          setIsVoiceProcessing(false);
          await handleSend(sttResult.text);
          return;
        }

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

        const userMsg: ChatMessageType = {
          id: crypto.randomUUID(),
          role: "user",
          content: transcript,
        };

        const responseText = res.headers.get("X-Response-Text") || "(Voice response)";

        const audioBlob = await res.blob();
        const audioUrl = audioBlob.size > 0
          ? URL.createObjectURL(audioBlob)
          : undefined;

        const assistantMsg: ChatMessageType = {
          id: crypto.randomUUID(),
          role: "assistant",
          content: responseText,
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
          <div className="flex h-full flex-col items-center justify-center text-center py-20">
            <div className="bg-primary/10 rounded-2xl p-4 mb-4">
              <MessageSquareText className="h-8 w-8 text-primary" />
            </div>
            <h2 className="text-xl font-semibold mb-1">How can I help?</h2>
            <p className="text-sm text-muted-foreground mb-6 max-w-sm">
              Ask a question about your documents, or try one of these suggestions.
            </p>
            <div className="flex flex-wrap gap-2 justify-center">
              {SUGGESTIONS.map((s) => (
                <button
                  key={s}
                  onClick={() => handleSend(s)}
                  className="rounded-full border border-border px-4 py-2 text-sm text-foreground hover:bg-muted transition-colors"
                >
                  {s}
                </button>
              ))}
            </div>
          </div>
        )}
        <div className="space-y-6 max-w-3xl mx-auto pb-4">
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
